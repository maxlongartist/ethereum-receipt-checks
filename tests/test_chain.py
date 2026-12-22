import unittest
from bot.chain import verify_receipt, quantity
from bot.account import AccountError

TX = "0x" + "ab" * 32
BLOCK = "0x" + "cd" * 32
NOW = 1790921000


def values():
    return [
        "0xaa36a7",
        {
            "transactionHash": TX,
            "status": "0x1",
            "blockNumber": "0x64",
            "blockHash": BLOCK,
            "transactionIndex": "0x0",
        },
        {"number": "0x80", "hash": BLOCK, "timestamp": hex(NOW - 600)},
        {"number": "0x64", "hash": BLOCK, "transactions": [TX]},
    ]


def check(rows):
    return verify_receipt(lambda *_: rows.pop(0), TX, "testnet", NOW)


class FinalityTests(unittest.TestCase):
    def test_finalized_receipt_does_not_prove_operation_inclusion(self):
        result = check(values())
        self.assertTrue(result["receipt_verified_by_rpc"])
        self.assertFalse(result["settlement_verified"])
        self.assertFalse(result["funded_execution_eligible"])

    def test_chain_receipt_success_identity_and_finality_fail_closed(self):
        for slot, change in (
            (0, "0x1"),
            (1, None),
            (1, {"status": "0x0"}),
            (1, {"transactionHash": "0x" + "ef" * 32}),
            (2, {"number": "0x63"}),
            (2, {"timestamp": hex(NOW + 1)}),
            (2, {"timestamp": hex(NOW - 3601)}),
            (3, {"hash": "0x" + "ef" * 32}),
            (3, {"transactions": []}),
            (3, {"transactions": ["0x" + "ef" * 32]}),
        ):
            rows = values()
            if isinstance(change, dict):
                rows[slot].update(change)
            else:
                rows[slot] = change
            with self.assertRaises(AccountError):
                check(rows)

    def test_hex_quantities_are_canonical(self):
        for value in (True, "0x00", "0x", "1", "0x01", -1):
            with self.assertRaises(AccountError):
                quantity(value)
        self.assertEqual(quantity("0x0"), 0)

    def test_finalized_head_at_receipt_height_must_agree(self):
        rows = values()
        rows[2].update(number="0x64", hash="0x" + "ef" * 32)
        with self.assertRaises(AccountError):
            check(rows)
        rows = values()
        rows[2]["number"] = "0x64"
        self.assertTrue(check(rows)["receipt_verified_by_rpc"])

    def test_receipt_and_finalized_block_field_validation(self):
        for slot, change in (
            (1, {"transactionIndex": "0x1"}),
            (1, {"transactionIndex": "0x00"}),
            (1, {"status": "0x2"}),
            (1, {"blockNumber": None}),
            (1, {"blockHash": "0x" + "ef" * 31}),
            (2, {"number": None}),
            (2, {"hash": "0x" + "ef" * 31}),
            (2, {"timestamp": "0x00"}),
        ):
            rows = values()
            rows[slot].update(change)
            with self.assertRaises(AccountError):
                check(rows)

    def test_finalized_timestamp_window_boundaries(self):
        for age, accepted in ((0, True), (3600, True), (3601, False)):
            rows = values()
            rows[2]["timestamp"] = hex(NOW - age)
            if accepted:
                self.assertTrue(check(rows)["receipt_verified_by_rpc"])
            else:
                with self.assertRaises(AccountError):
                    check(rows)

    def test_invalid_transaction_hash_and_environment_fail_before_rpc(self):
        for tx, env in (("0x" + "ab" * 31, "testnet"), (TX, "devnet")):
            with self.assertRaises(AccountError):
                verify_receipt(lambda *_: self.fail("RPC used"), tx, env, NOW)
        for env in (None, [], {}, 1):
            with self.subTest(env=env), self.assertRaises(AccountError):
                verify_receipt(lambda *_: self.fail("RPC used"), TX, env, NOW)

    def test_observation_time_and_requests_are_bounded(self):
        for now in (True, float("nan"), float("inf"), "1"):
            with self.assertRaises(AccountError):
                verify_receipt(lambda *_: self.fail("RPC used"), TX, "testnet", now)
        rows = values()
        calls = []

        def rpc(method, params):
            calls.append((method, params))
            return rows.pop(0)

        verify_receipt(rpc, TX, "testnet", NOW)
        self.assertEqual(
            calls,
            [
                ("eth_chainId", []),
                ("eth_getTransactionReceipt", [TX]),
                ("eth_getBlockByNumber", ["finalized", False]),
                ("eth_getBlockByNumber", ["0x64", False]),
            ],
        )


if __name__ == "__main__":
    unittest.main()
