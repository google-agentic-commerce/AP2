<!-- cspell:ignore UNYX nyxsynth -->

# Two-Verifier Mandate Verification & Revocation Reference (Relates to #118)

To support low-latency off-chain verification alongside dynamic mandate revocation, our reference model separates verification into two independent `Verifier` instances:

- **Off-chain merchant verifier (`merchantVer`)**: Evaluates signed vouchers locally via `VerifyVoucher` without requiring synchronous chain state during request handling.
- **Canonical chain verifier (`chainVer`)**: Enforces authoritative mandate status, replay protection, and revocation before settlement via `SettleMicroBatch` and `ApplyRevocation`.

## Paired Execution Flow

1. **Run A (Active mandate settlement)**:
   - An agent signs voucher `v1` (nonce `1`).
   - `merchantVer.VerifyVoucher(v1)` succeeds off-chain.
   - `chainVer.SettleMicroBatch([]*Voucher{v1})` settles `50_000` (`GrossUNYX`); a duplicate `SettleMicroBatch([]*Voucher{v1})` fails with `ErrNonceReplayed`.
2. **Run B (Revoked before settlement — zero balance movement)**:
   - An agent signs voucher `v2` (nonce `2`), and `merchantVer.VerifyVoucher(v2)` succeeds optimistically off-chain.
   - Before settlement, the master key signs a revocation and submits `chainVer.ApplyRevocation(rev)`.
   - `chainVer.SettleMicroBatch([]*Voucher{v2})` rejects the batch with `ErrMandateRevoked`, resulting in zero balance movement.

## Runnable Reference Test

- Go 1.27 (MIT): [`TestTwoVerifierSettlementVsRevocation`](https://github.com/NyxSynth/nyxsynth-pqc-x402-bench/commit/0068771) in `x402/mandate_test.go` (`NyxSynth/nyxsynth-pqc-x402-bench`, commit `0068771`).
