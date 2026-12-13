# Ethereum receipt checks

A read-only verification module extracted from a Derive options research project. It answers a narrow question. Does the selected RPC provider report a successful transaction in the expected block at or below its finalized head?

[The verifier](bot/chain.py) accepts an RPC callable, transaction hash, environment and optional observation time. It has no built-in endpoint, wallet, signer or network transport.

## Four requests

1. Read the chain ID and compare it with the requested network.
2. Read the transaction receipt. Check its identity, status and block reference.
3. Read the finalized head. Reject a head behind the receipt, a contradictory hash at equal height or a timestamp outside the configured one-hour window.
4. Fetch the numbered block. Check its hash and the transaction at the reported index.

## Test offline

Run `python3 -m unittest -v` from the repository root with Python 3.10+. The [fixtures](tests/test_chain.py) generate synthetic hashes and feed responses into the verifier. They cover failed transactions, inconsistent block data, unsupported quantity encodings and stale observations.

## Trust boundary

A single provider can return internally consistent but false data. This module does not independently validate consensus or a cryptographic inclusion proof. A successful Ethereum transaction alone cannot establish that a particular Derive operation settled. The result keeps those claims separate.
