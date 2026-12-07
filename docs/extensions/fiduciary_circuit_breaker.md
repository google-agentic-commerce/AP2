# Fiduciary Circuit Breaker (FCB) Extension

!!! info

    This extension provides structured risk types for [AP2 v0.1 Section 7.4 (Risk Signals)](https://github.com/google-agentic-commerce/AP2/blob/v0.1.0/docs/specification.md#74-risk-signals).

    `v0.1-alpha`

## Overview

The **Fiduciary Circuit Breaker (FCB)** is a runtime governance pattern that complements AP2's mandate-based authorization. While mandates prove that an agent has authority to act, FCB monitors *how* the agent exercises that authority in real-time.

### Why FCB?

AP2 mandates validate authority at signing time:

- ✅ "Agent has a valid IntentMandate with $50,000 budget"
- ✅ "This transaction is within the mandate constraints"

But mandates don't address runtime behaviors:

- ❌ "Agent already spent $30,000 today across 10 transactions"
- ❌ "Agent is making purchases 3x faster than normal"
- ❌ "Agent is buying from an unfamiliar vendor in a high-risk region"

FCB fills this gap by providing **cross-transaction behavioral monitoring** that can trip and require human intervention when something looks wrong.

## Conceptual Model

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                    AGENT GOVERNANCE STACK                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   Layer 3: RUNTIME GOVERNANCE (FCB)                                         │
│   ─────────────────────────────────                                         │
│   Question: "Should this action proceed RIGHT NOW?"                         │
│   Evaluates: Cumulative risk, velocity, anomalies, thresholds               │
│   Output: ALLOW / TRIP (escalate to human)                                  │
│                                                                             │
│   Layer 2: PAYMENT AUTHORIZATION (AP2 Mandates)                             │
│   ─────────────────────────────────────────────                             │
│   Question: "Does agent have cryptographic proof of authority?"             │
│   Evaluates: User-signed mandates, intent constraints                       │
│   Output: Valid credential / Reject                                         │
│                                                                             │
│   Layer 1: AGENT IDENTITY & DISCOVERY                                       │
│   ────────────────────────────────────                                      │
│   Question: "Is this agent authentic?"                                      │
│   Evaluates: Agent cards, trust registries                                  │
│   Output: Verified identity / Untrusted                                     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## FCB States

The FCB operates as a state machine:

| State | Behavior | Entry Condition |
| ----- | -------- | --------------- |
| **CLOSED** | Normal operation. Agent acts autonomously. | Initial state; human approves from OPEN; or conditions met from HALF_OPEN |
| **OPEN** | All actions blocked. Requires human review. | Any trip condition fails (or is `INDETERMINATE`) from CLOSED; or conditions violated from HALF_OPEN |
| **HALF_OPEN** | Limited operations with enhanced monitoring. | Human approves with conditions from OPEN |
| **TERMINATED** | Permanently halted. No recovery. | Human rejects from OPEN; or timeout |

### State Transitions

```text
CLOSED ──[trip condition fails]──► OPEN
   ▲                                  │
   │                    ┌─────────────┼─────────────┐
   │                    │             │             │
   │              [approve]   [approve w/conditions]  [reject]
   │                    │             │             │
   │                    │             ▼             ▼
   └────────────────────┘        HALF_OPEN    TERMINATED
                                     │
                           ┌─────────┴─────────┐
                           │                   │
                    [conditions met]    [conditions violated]
                           │                   │
                           ▼                   ▼
                        CLOSED               OPEN
```

## Trip Conditions

Trip conditions are predicate functions that evaluate agent behavior:

| Type | Description | Example |
| ---- | ----------- | ------- |
| `VALUE_THRESHOLD` | Single transaction exceeds limit | Order > $100,000 |
| `CUMULATIVE_THRESHOLD` | Running total exceeds threshold | Daily spend > $500,000 |
| `VELOCITY` | Too many actions too quickly | > 10 transactions/minute |
| `AUTHORITY_SCOPE` | Action outside delegated domain | Modifying payment account |
| `ANOMALY` | ML model detects unusual pattern | Behavior inconsistent with baseline |
| `TIME_BASED` | Action during restricted period | Trade outside market hours |
| `DEVIATION` | Significant departure from baseline | Price 30% below historical average |
| `VENDOR_TRUST` | Untrusted counterparty | New vendor in high-risk region |
| `CREDENTIAL_CHECK` | Static identity/credential verification | Agent wallet holds KYB attestation |
| `COUNTERPARTY_COMPLIANCE` | Payee fails a compliance screen | Receiving address is on a sanctions list |
| `REPLAY` | Already-authorized request submitted again | Same signed payment mandate presented twice |

`VENDOR_TRUST` and `COUNTERPARTY_COMPLIANCE` both look at the counterparty, but they answer different questions. `VENDOR_TRUST` is the payer's own trust judgement and may change as the relationship builds. `COUNTERPARTY_COMPLIANCE` is a regulatory determination about the receiving party, such as a sanctions or frozen-account screen. A payment can be fully within mandate (right amount, velocity, and scope) and still settle to a sanctioned party, so this check is needed even when every behavioral condition passes.

`REPLAY` covers a request that would pass every other condition each time it is submitted, because it breaks uniqueness rather than a threshold. This relates to the "temporal gaps" concern in Section 7.4, where a mandate is created well before it is executed.

### Condition Results

Each `TripConditionResult` has one of four statuses:

| Status | Meaning |
| ------ | ------- |
| `PASS` | Checked, no risk detected |
| `WARNING` | Approaching a threshold; enhanced monitoring recommended |
| `FAIL` | Condition failed; the FCB trips |
| `INDETERMINATE` | Checked but could not be determined (e.g., screening provider unavailable) |

`INDETERMINATE` is deliberately separate from `PASS`. "Checked and clean" and "could not check" must not look the same to a merchant, network, or issuer. Evaluators SHOULD fail closed and treat `INDETERMINATE` like `FAIL`, and MUST NOT fill in a `PASS` or invent an `actual_value` or `risk_score`.

Three optional fields tell downstream parties how to act on a result:

| Field | Purpose |
| ----- | ------- |
| `retry_policy` | `RETRYABLE` (transient, e.g., provider outage), `RETRYABLE_AFTER_CHANGE` (may pass after the mandate, limits, or funding change, or a human approves), or `NON_RETRYABLE` (e.g., sanctions match; agents MUST NOT retry the same request) |
| `observed_at` | When the underlying evidence was observed, such as the sanctions list version time |
| `expires_at` | When the result stops being valid and must be re-evaluated, since lists and balances change |

## Identity vs. Behavioral Risk

AP2 v0.1 Section 7.4 identifies two complementary dimensions of risk in agent transactions:

### Behavioral Risk (Runtime)

Most trip conditions (`VALUE_THRESHOLD`, `VELOCITY`, `ANOMALY`, etc.) evaluate **what the agent does** — its runtime behavior against predefined thresholds. These are dynamic checks that may change with every transaction.

### Identity Risk (Static)

The `CREDENTIAL_CHECK` trip condition evaluates **what the agent is** — its identity, credentials, and trust signals. This addresses the spec's call-out that "the Shopping Agent's ID becomes synonymous with a bot's identity, which requires new methods of verification and trust."

Examples of credential checks:

- Agent wallet holds governance tokens from a recognized DAO
- Agent has a KYB (Know Your Business) attestation via [EAS](https://attest.org/) on Base
- Agent presents a W3C Verifiable Credential from a trusted issuer
- Agent identity is registered in a trust registry

Credential check results use the standard `TripConditionResult` structure. The `message` field carries human-readable verification details, while implementation-specific data (attestation UIDs, chain references, credential schemas) should flow through `RiskPayload.custom_signals` to keep the core types ecosystem-agnostic.

!!! note

    Future versions may separate identity evaluation into its own dimension within `RiskPayload` (e.g., `identity_evaluation`) to provide richer type support for credential data shapes that differ from behavioral thresholds.

## Usage in AP2 Messages

### Including RiskPayload in Messages

The `RiskPayload` can be attached to any AP2 message via the `risk_data` DataPart:

```json
{
  "messageId": "msg_123",
  "parts": [
    {
      "kind": "data",
      "data": {
        "ap2.mandates.PaymentMandate": { ... },
        "ap2.risk.RiskPayload": {
          "fcb_evaluation": {
            "fcb_state": "CLOSED",
            "trips_evaluated": 8,
            "trips_triggered": 0,
            "trip_results": [
              {
                "condition_type": "VALUE_THRESHOLD",
                "status": "PASS",
                "threshold": 100000,
                "actual_value": 45000
              },
              {
                "condition_type": "CUMULATIVE_THRESHOLD",
                "status": "PASS",
                "threshold": 500000,
                "actual_value": 125000
              }
            ],
            "risk_score": 0.15,
            "evaluated_at": "2026-02-03T14:30:00Z"
          },
          "agent_modality": "HUMAN_NOT_PRESENT",
          "agent_id": "agent_xyz",
          "agent_type": "B2B_BUYER",
          "session_id": "session_abc123",
          "cumulative_session_value": 125000,
          "transaction_count_today": 3
        }
      }
    }
  ]
}
```

### FCB Trip with Human Escalation

When FCB trips, the `human_escalation` field captures the escalation flow:

```json
{
  "ap2.risk.RiskPayload": {
    "fcb_evaluation": {
      "fcb_state": "HALF_OPEN",
      "previous_state": "OPEN",
      "trips_evaluated": 8,
      "trips_triggered": 2,
      "trip_results": [
        {
          "condition_type": "CUMULATIVE_THRESHOLD",
          "status": "FAIL",
          "threshold": 500000,
          "actual_value": 525000,
          "message": "Daily cumulative spend exceeds $500,000 limit"
        },
        {
          "condition_type": "VENDOR_TRUST",
          "status": "WARNING",
          "message": "New vendor not in approved registry"
        }
      ],
      "risk_score": 0.72,
      "human_escalation": {
        "escalation_id": "esc_789",
        "triggered_at": "2026-02-03T14:30:00Z",
        "approver_id": "user_john_smith",
        "decision": "APPROVE_WITH_CONDITIONS",
        "decided_at": "2026-02-03T14:45:00Z",
        "conditions": [
          "Add vendor to approved registry",
          "Enhanced monitoring for 7 days"
        ],
        "notes": "Approved given strong counterparty history"
      },
      "evaluated_at": "2026-02-03T14:30:00Z"
    },
    "agent_modality": "HUMAN_NOT_PRESENT"
  }
}
```

## Python Types

```python
from ap2.models.risk import (
    RiskPayload,
    FCBEvaluation,
    FCBState,
    TripConditionResult,
    TripConditionType,
    TripConditionStatus,
    AgentModality,
)

# Create an FCB evaluation
evaluation = FCBEvaluation(
    fcb_state=FCBState.CLOSED,
    trips_evaluated=3,
    trips_triggered=0,
    trip_results=[
        TripConditionResult(
            condition_type=TripConditionType.VALUE_THRESHOLD,
            status=TripConditionStatus.PASS,
            threshold=100000,
            actual_value=45000,
        )
    ],
    risk_score=0.15,
)

# Create risk payload
risk_payload = RiskPayload(
    fcb_evaluation=evaluation,
    agent_modality=AgentModality.HUMAN_NOT_PRESENT,
    agent_id="agent_xyz",
    session_id="session_abc123",
)
```

## Go Types

```go
import "github.com/google-agentic-commerce/ap2/samples/go/pkg/ap2/types"

// Create an FCB evaluation
evaluation := types.NewFCBEvaluation(types.FCBStateClosed)
threshold := 100000.0
actualValue := 45000.0
riskScore := 0.15
evaluation.AddTripResult(types.TripConditionResult{
    ConditionType: types.TripConditionValueThreshold,
    Status:        types.TripConditionStatusPass,
    Threshold:     &threshold,
    ActualValue:   &actualValue,
})
evaluation.RiskScore = &riskScore

// Create risk payload
riskPayload := types.NewRiskPayload(types.AgentModalityHumanNotPresent)
riskPayload.FCBEvaluation = evaluation
agentID := "agent_xyz"
riskPayload.AgentID = &agentID
```

## Benefits for Payment Ecosystem

### For Merchants

- Real-time visibility into agent behavior before accepting transaction
- Ability to require higher security for risky transactions

### For Payment Networks

- Standardized risk signals for authorization decisions
- Clear audit trail of FCB state and human approvals

### For Issuers

- Additional data points for fraud detection
- Visibility into agent vs. human-initiated transactions

### For Users

- Confidence that agents operate within guardrails
- Human oversight for exceptional cases

## Risk Payload in Mandates

As of v0.1-alpha, `RiskPayload` can be included directly on `IntentMandate`, `CartMandate`, and `PaymentMandateContents` via the optional `risk_payload` field. This allows risk signals to travel with the mandate chain, giving networks and issuers structured visibility into the agent's governance state at mandate-signing time.

The `risk_payload` field is fully optional — mandates without it remain valid, ensuring backward compatibility.

## Open Questions

These were raised in [#163](https://github.com/google-agentic-commerce/AP2/issues/163). They go beyond type definitions, so they are left for the specification work now at FIDO:

- **Shared evidence envelope.** A provider-neutral wrapper for signed screening evidence (verdict, typed subject, salted digest of the checked identifier, issuer) so payee screening and bank-account evidence can share one shape. Until then, carry such evidence in `RiskPayload.custom_signals`.
- **Payer-approved destination.** A payee check compares the screened account with the account about to be credited, so it cannot detect bank details swapped before screening. Detecting that needs a reference to the account the payer approved, and a party that can attest the booked destination.
- **Verified vs. attested signals.** Separating signals a gateway or chain can prove from signals an operator only attests, so the two are not merged into one score.

## Acknowledgements

Thanks to the community members whose feedback in [#163](https://github.com/google-agentic-commerce/AP2/issues/163) and [#187](https://github.com/google-agentic-commerce/AP2/pull/187) shaped this extension: @douglasborthwick-crypto (`CREDENTIAL_CHECK`), @ayushozha (risk payload on mandates), @OceanAlt666 (`COUNTERPARTY_COMPLIANCE`, `REPLAY`, `INDETERMINATE`, retry semantics, evidence timing), @victor-emmanuel-c (shared evidence envelope), and @arjun2075 (payer-approved destination).

## References

- [AP2 v0.1 Specification Section 7.4: Risk Signals](https://github.com/google-agentic-commerce/AP2/blob/v0.1.0/docs/specification.md#74-risk-signals)
- [Circuit Breaker Pattern - Michael Nygard, Release It! (2007)](https://pragprog.com/titles/mnee2/release-it-second-edition/)
