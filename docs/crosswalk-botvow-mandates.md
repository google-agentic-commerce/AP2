# Crosswalk: BotVow mandate vectors ↔ AP2 mandate semantics (crosswalk-rows/1 vocabulary)

> Status: information note contributed via agentic-commerce-protocol discussion #402 (see also #405 for the receipt-reference rule).
> Provenance: all 37 BotVow conformance vectors re-run on a clean clone (37/37 matched, `conformance/run.py` + `conformance/run.mjs` cross-check, offline; main added `mandate-declined-out-of-bounds` on 2026-12-24 — folded, per the review note).
> License: this note is CC-BY-4.0 (matching the BotVow kit); this repository is Apache-2.0.

@Santiago1971 mapping delivered as promised — published here before it is claimed anywhere. Baseline: all 37 vectors re-run today on a clean clone (`conformance/run.py` → **37/37 matched**, cross-checked with `run.mjs` → 37/37), read against `docs/purchase-mandates.md` and crosswalk-rows/1.

**One honest boundary first:** BotVow receipts are self-contained co-signed chains (own format, salted SHA-256 refs, no payment tokens), so this is a **vocabulary/semantics mapping into crosswalk-rows/1**, not an execution-level join on the AMEP fixtures — BotVow cannot consume SD-JWT bundles as-is. An execution-level join would need an AP2 adapter on the BotVow side; not promised, not claimed.

**A. Record/chain layer (27 `verify` vectors):**

| BotVow family | finding | attribution | disposition |
|---|---|---|---|
| v01/v02/v03 `valid-*`, `backdated-ts-chain-order` (chain order is seq+prev_hash, not ts) | `valid` | — | pass |
| `revoke-after-seal`, `later-ts-before-revoke` (pass + revocation reported) | `valid` | — | pass (revocation noted in `native_verdict`) |
| `tampered-content` (x3) | `tampered_disclosure` | `post_signing` | fail |
| `tampered-prev-hash` (x2), `truncated-copy-head-mismatch` | `chain_verification_failed` | `post_signing` | fail |
| `invalid-signature`, `invalid-hybrid-signature` (missing ML-DSA-87 half), `missing-cosignature` (x2) | `missing_signature` | `signer` | fail |
| `forbidden-own-rules`, `forbidden-rules`, `forbidden-policy-override` | **new: `forbidden_content`** | `signer` | fail |
| `spec-downgraded` (x2), `mixed-spec` (x2) | **new: `spec_version_mismatch`** | `signer` | fail |
| `revoked-key-later-entry`, `backdated-entry-after-revoke` | `backdated_entry` (as proposed in my earlier comment) + **new: `revoked_key_used`** | `issuer` | fail |
| `non-revoke-after-seal` | `scope_violation` (seal closes the chain) | `signer` | fail |

**B. Mandate layer (9 `check-mandate` vectors):**

| BotVow vector | finding | attribution | disposition | nearest AMEP row |
|---|---|---|---|---|
| `mandate-valid` | `valid` | — | pass | preserved rows |
| `mandate-over-limit` | `budget_exceeded` | submitter (see attribution note) | fail | `sdk-over-range` (violated, blame agent) |
| `mandate-disallowed-merchant` / `mandate-disallowed-mcc` | `scope_violation` | submitter | fail | payee-not-in-allowed_payees (violated, I2) |
| `mandate-outside-window`, `mandate-wrong-currency`, `mandate-wildcard-allowlist` | `scope_violation` | submitter | fail | — |
| `mandate-cancelled` | `mandate_cancelled` (as proposed) | `issuer` (mandate lifecycle state) | fail | — |
| `mandate-float-amount` | `forbidden_content` (schema-format violation) | `signer` | fail | — |
| `mandate-declined-out-of-bounds` (valid mandate + `status: "declined"` over-limit attempt) | `budget_exceeded` (declined status is still a violation — BotVow profile rule, fold of review note #37th) | submitter | fail | — |

**Two things this mapping surfaces for the table:**

1. **A genuine divergence worth a row.** BotVow's profile states a result outside merchant/category/amount/currency/window "is still a violation when the status is `declined` or `failed`" — the mandate is violated even when the payment never settled. AMEP's column on the `Error` receipt row says `preserved` ("nothing executed", on the processor's signed word). Same facts, different question: BotVow judges mandate obedience of *attempts*, AMEP judges money that *moved*. That is a scope divergence in crosswalk-rows/1's sense, not a bug on either side — but a grader joining the two columns on the same scenario would see it, and the row schema's finding/attribution/disposition split is what keeps it readable instead of noise.

2. **Attribution note (echoes my earlier enum comment):** every mandate-layer `fail` above is attributable to whoever *submitted* the purchase result, not to the mandate's signer — the signer set the limits correctly. On replay rows we discussed `signer` vs `presenter`; BotVow's two-chain design (owner + buyer agent as separate parties) makes the same distinction concrete: the owner signed the mandate, the agent violated it. Whichever word rows/1 lands on (`presenter`/`submitter`/`executor`), the mandate vectors give it a clean worked example.

Mapping and this comment: CC-BY-4.0, same as the kit. Vector file names are the recomputable evidence pointers (`conformance/manifest.json` @ main, run.py offline).
