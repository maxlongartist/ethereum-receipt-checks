"""Read-only Ethereum receipt checks; no Derive operation inclusion claim."""

import re
import time
import math
from .account import AccountError

CHAINS = {"testnet": 11155111, "mainnet": 1}


def quantity(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})", value
    ):
        raise AccountError("Invalid Ethereum quantity")
    return int(value, 16)


def hash32(value):
    if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]{64}", value):
        raise AccountError("Invalid Ethereum hash")
    return value.lower()


def verify_receipt(rpc, transaction_hash, environment, now=None):
    """rpc is an explicitly selected read-only provider callable, not a signer."""
    now = time.time() if now is None else now
    if (
        isinstance(now, bool)
        or not isinstance(now, (int, float))
        or not math.isfinite(now)
    ):
        raise AccountError("Invalid Ethereum observation time")
    if not isinstance(environment, str) or environment not in CHAINS:
        raise AccountError("Unsupported Ethereum environment")
    tx = hash32(transaction_hash)
    if quantity(rpc("eth_chainId", [])) != CHAINS[environment]:
        raise AccountError("Ethereum chain identity mismatch")
    receipt = rpc("eth_getTransactionReceipt", [tx])
    if not isinstance(receipt, dict):
        raise AccountError("Ethereum receipt unavailable")
    if (
        hash32(receipt.get("transactionHash")) != tx
        or quantity(receipt.get("status")) != 1
    ):
        raise AccountError("Ethereum transaction identity differs or execution failed")
    number = quantity(receipt.get("blockNumber"))
    block_hash = hash32(receipt.get("blockHash"))
    final = rpc("eth_getBlockByNumber", ["finalized", False])
    if not isinstance(final, dict) or quantity(final.get("number")) < number:
        raise AccountError("Ethereum receipt is not finalized")
    final_hash = hash32(final.get("hash"))
    if quantity(final["number"]) == number and final_hash != block_hash:
        raise AccountError("Ethereum finalized head contradicts the receipt block")
    if not 0 <= now - quantity(final.get("timestamp")) <= 3600:
        raise AccountError("Ethereum finalized head is stale or future-dated")
    block = rpc("eth_getBlockByNumber", [hex(number), False])
    if (
        not isinstance(block, dict)
        or quantity(block.get("number")) != number
        or hash32(block.get("hash")) != block_hash
    ):
        raise AccountError("Ethereum receipt is outside the canonical block")
    transactions = block.get("transactions")
    index = quantity(receipt.get("transactionIndex"))
    if (
        not isinstance(transactions, list)
        or index >= len(transactions)
        or hash32(transactions[index]) != tx
    ):
        raise AccountError(
            "Ethereum canonical block does not contain the receipt transaction"
        )
    return {
        "environment": environment,
        "chain_id": CHAINS[environment],
        "transaction_hash": tx,
        "block_number": number,
        "block_hash": block_hash,
        "finalized_head_number": quantity(final["number"]),
        "finalized_head_hash": final_hash,
        "receipt_verified_by_rpc": True,
        "operation_inclusion_verified": False,
        "signed_intent_verified": False,
        "settlement_verified": False,
        "funded_execution_eligible": False,
        "observed_at": now,
        "trust": "Selected RPC provider; not independently verified Ethereum consensus",
    }
