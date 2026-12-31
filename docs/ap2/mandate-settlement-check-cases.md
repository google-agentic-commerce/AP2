# Does the settlement settle what the mandate approved? A two-part check, as a case set

AP2's mandates are the right shape for agent payments: an Intent Mandate records what the user is willing to have happen, a Cart Mandate fixes the specific purchase — amount, currency, payee, and the cart it refers to — and a Payment Mandate authorises settlement against that cart. What the mandates give a verifier is an approval of record. What they do not by themselves settle is the question every verifier of a finished payment still has to answer:

Not only "is this settlement record intact?" but "does this record settle what the mandate approved?"

Those are two different questions, and a record can pass the first while failing the second. The check below has two parts, and a settlement is accepted only if it passes both. It is stated against AP2's objects, and the eight cases after it are self-checking: each carries the digests an implementation should recompute.

## The rule

**The mandate fixes the terms; a display figure never enters them.** What a storefront page showed, what an agent's summary said, what a confirmation screen displayed — none of that is a term. The terms are the fields the signed Cart Mandate fixes: the amount, the currency, the payee, and the cart reference. A verifier takes the approved terms from the mandate it holds — never from the settlement record, and never from anything that was merely displayed.

**Part one — the binding check.** The settlement record carries a digest of the mandate it claims to settle, and a digest of itself computed over the agent, the principal, the settled line, and that mandate digest. The verifier recomputes the mandate digest from the mandate it holds, then recomputes the record digest. If either disagrees with what the record carries, the record is refused: it was altered, or it was made against other terms.

**Part two — the comparison.** The verifier then compares the settled line against the mandate's terms, field by field: amount, currency, payee, cart reference. A field missing from the settled line counts as a difference. Any difference is a refusal.

Part two is not a formality. A digest is computed over the settled line as presented, so a settled line with a changed amount hashes just as cleanly as an honest one: the record is internally consistent, its digests recompute and match, and part one passes it. Only the comparison against the mandate catches the change. A verifier that runs part one alone will accept payments no mandate approved.

## The pieces

- **Mandate terms** — the fields the Cart Mandate fixes: `amount_minor` (an integer, in the currency's smallest unit), `currency`, `payee`, `cart_ref`.
- **Settled line** — the same four fields, as the settlement record states them.
- **Mandate digest** — SHA-256, hex-encoded, of the canonical mandate string:

  `mandate:v1|amount_minor=<n>|currency=<A>|payee=<P>|cart_ref=<R>`

- **Record digest** — SHA-256, hex-encoded, of the canonical record string:

  `settlement:v1|agent=<a>|principal=<p>|amount_minor=<n>|currency=<A>|payee=<P>|cart_ref=<R>|mandate_digest=<hex>`

  A field missing from the settled line is written as empty (for example `cart_ref=`).

## Verification, in order

1. Take the mandate terms from the mandate itself — never from the settlement record. Recompute the mandate digest. If the record carries no mandate digest, or a different one, refuse: the record is not bound to this mandate.
2. Recompute the record digest over the agent, the principal, the settled line as presented, and the recomputed mandate digest. If it differs from the digest the record carries, refuse.
3. Compare the settled line with the mandate terms: amount, currency, payee, cart reference. If any field differs, or is missing, refuse: what settled is not what the mandate approved.
4. If all three steps pass, accept.

## The cases

Shared setup unless a case says otherwise — Agent: `agent-7`; Principal: `buyer-3`; Mandate terms: amount_minor `48200`, currency `USD`, payee `seller-9`, cart_ref `order-1042`. Canonical mandate string: `mandate:v1|amount_minor=48200|currency=USD|payee=seller-9|cart_ref=order-1042`. Mandate digest: `f0ac3a75d9f814dab3801ecc513819ab2539461af24add66ff2e43818de0df6f`.

**Case 1 — clean accept.** Settled line identical to the mandate terms; mandate digest carried: the shared digest; record digest carried: `54ad5efa74bdc2bc92fe204b06125bf1dabb0d22866cff79538a41851a8ece4d`. Expected: **ACCEPT** — both digests recompute and every field equals the mandate.

**Case 2 — the amount changed.** Settled amount_minor `68200`, all else as approved; record digest carried: `a1a6733b17d5401c760440a1df3a191caae15c7738040bf0d3332494167aaf95` (honestly computed over the line as presented). Expected: **REFUSE — settled amount differs from the mandate amount.** Part one passes; part two refuses. This is the case a digest-only check gets wrong — and the case a display figure invites, when the amount shown and the amount mandated were never the same number.

**Case 3 — the currency changed.** Settled currency `EUR`, all else as approved; record digest carried: `cf25c4d1ad05bcc8d45c5c3d4877210e69b8464425954caf0c177bf1fb571172`. Expected: **REFUSE — settled currency differs from the mandate currency.** Same shape as case 2: the digest recomputes, and only the comparison catches it.

**Case 4 — the digest does not recompute.** Settled line identical to the mandate terms; record digest carried: `a1a6733b17d5401c760440a1df3a191caae15c7738040bf0d3332494167aaf95` (case 2's digest). Expected: **REFUSE — record digest mismatch.** The contents are exactly what the mandate approved, but the digest belongs to a different line. Part two is never reached.

**Case 5 — no mandate bound to the record.** Settled line identical to the mandate terms; mandate digest carried: none — the field is absent; record digest carried: `54ad5efa74bdc2bc92fe204b06125bf1dabb0d22866cff79538a41851a8ece4d` (case 1's). Expected: **REFUSE — the record carries no mandate digest, so it cannot be bound to any mandate.** A verifier must not take the record's own word for what was approved.

**Case 6 — the payee changed.** Settled payee `seller-4`, amount and currency as approved; record digest carried: `dd719fbc0f94f733616cd5e930512c58b6b0a6be4f7e95ed075cba57165303bb`. Expected: **REFUSE — settled payee differs from the mandate payee.** The comparison covers every field the mandate fixes, not only the amount.

**Case 7 — bound to a superseded mandate.** Settled line identical to the current mandate's terms; mandate digest carried: `a71b038c31c7728af35b414482f2505cae9254ee3b2e41ba7799e683762ed56f` — the digest of an earlier mandate version, identical except cart_ref `order-1041`; record digest carried: `821d47b896d9fabed2f136b3f775cf50ee4647e3fe09cc11fdfb2cb8560d6041` (correctly computed from the digest it carries). Expected: **REFUSE — the record is bound to a different mandate than the one approved.** Internally consistent, and still not a settlement of the current mandate. This case matters in AP2's world precisely because mandates are versioned and re-issued: a settlement made against the earlier version does not settle the later one.

**Case 8 — a field the mandate fixes is missing.** Settled line with cart_ref absent (written empty in the canonical string), all else as approved; record digest carried: `ee19101246a65e1b838345a2e07f17e82891643c289ec278370a64c251c50332`. Expected: **REFUSE — the settled line is missing the cart reference the mandate fixes.** A missing field is a difference, not a detail to overlook.

## Reading the failures

If cases 2, 3, 6, or 8 come back accepted, the verifier is running the binding check without the comparison — the most common way this rule is half-built. If case 4 comes back accepted, the record digest is not being recomputed, or not compared. If case 5 or 7 comes back accepted, the verifier is trusting a binding supplied by the record itself instead of recomputing it from the mandate it holds.

The same rule runs in the other protocol universe we work in — we operate a paid MCP server under x402 and published this check there in that protocol's terms — and the cases were re-derived here rather than copied, because the point is the rule, not the syntax: wherever a signed approval exists, a settlement record has to be checked against it, in full, every field, every time.
