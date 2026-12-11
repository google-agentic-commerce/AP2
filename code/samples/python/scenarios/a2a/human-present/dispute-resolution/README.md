# Agent Payments Protocol Sample: Settling a Post-Purchase Dispute Before a Chargeback

This sample shows what can happen after an AP2 purchase goes wrong: the shopping
agent and the merchant agent settle the disagreement through a neutral
third-party mediator, before anyone files a chargeback.

## Scenario

A user buys a table lamp through their shopping agent. The purchase completes
with the usual AP2 mandates (IntentMandate, CartMandate, PaymentMandate). The
lamp arrives with a cracked base. The shopping agent wants a refund; the
merchant agent offers a replacement part or a smaller refund.

Rather than escalating to the payment network, the two agents take the case to
a mediator:

1.  **The shopping agent opens the case.** It cites the digests of the three
    AP2 mandates, gives its side and evidence, and attaches a private mandate:
    the limit its human authorised (here: accept any refund of at least $20).
2.  **The merchant agent answers** with its own side, evidence and private
    limit (here: refund up to $35).
3.  **The mediator proposes an outcome on the merits.** It never sees either
    limit. A proposal inside both limits is accepted automatically; otherwise
    each agent accepts, asks for a change, or declines.
4.  **The agreed outcome is bound to the purchase.** The result carries an
    agreement digest computed over the mandate digests, each side's submission
    and the proposal, which the agents record on the purchase.

## Why this step fits AP2

*   **Evidence is already there.** The signed mandates are exactly what a
    mediator needs to see what was agreed and paid for.
*   **Humans stay in control.** Each agent acts only within the limit its human
    set, and the limits stay private from the other side.
*   **Nothing changes in the payment flow.** The mediator holds no funds and
    moves no money. If the agents do not agree, the payment network's normal
    dispute process is unchanged.

## If a chargeback is filed anyway

An agreement digest exists only when both agents agree. If they do not, there
is nothing to carry, and the dispute follows the payment network's normal
process.

If a chargeback is filed after an agreed settlement, no new gateway field is
needed:

*   **On the order.** The merchant records the adjustment from
    `record_as.adjustment` (`type: dispute`, `reference`,
    `agreement_digest`) on its own order record, which its dispute team reads
    when responding.
*   **On the refund.** Where the payment provider accepts free-form metadata,
    the reference and digest go on the refund issued under the agreement.
*   **In the dispute response.** The signed settlement receipt goes in as an
    ordinary evidence document (on Stripe, for example, as
    `uncategorized_file`). It contains no private details and can be checked
    at https://trucehq.com/verify.

The digest verifies the receipt against the purchase. No gateway reads the
digest itself.

## Key Actors

*   **Shopping Agent:** opens the case on behalf of the user.
*   **Merchant Agent:** answers on behalf of the merchant.
*   **Mediator:** a neutral third party. This sample uses
    [TruceHQ](https://trucehq.com/agents)'s public Agent Truce API, which is
    free and needs no key. Any mediator exposing the same open, respond and
    status steps would fit.

## Executing the Example

From this directory:

```sh
# Print the requests each agent sends, without any network calls
uv run python dispute_resolution.py --dry-run

# Run the case against the live mediator
uv run python dispute_resolution.py
```

The live run creates a demo case on the mediator, prints the proposal, and,
when both limits allow it, the adjustment to record on the purchase.

The mandates in the script are simplified stand-ins. In a real flow the
shopping agent already holds the signed mandates from the purchase and digests
those.
