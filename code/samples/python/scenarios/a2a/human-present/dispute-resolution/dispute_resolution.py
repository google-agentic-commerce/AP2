# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Settling a post-purchase disagreement between two agents, before a chargeback.

After an AP2 purchase, the item arrives damaged. The shopping agent and the
merchant agent disagree on the remedy. Instead of escalating straight to a
chargeback, both agents take the case to a neutral third-party mediator:

1. The shopping agent opens the case, citing the digests of the AP2 mandates
   (IntentMandate, CartMandate, PaymentMandate) and its human's private limit.
2. The merchant agent answers with its own side and its own private limit.
3. The mediator proposes an outcome on the merits, without seeing either limit.
   A proposal inside both limits is accepted automatically; otherwise each
   agent accepts, asks for a change, or declines.
4. An agreed outcome comes back with an agreement digest bound to the mandate
   digests, which the agents record on the purchase.

No money moves through the mediator. If there is no agreement, the payment
network's normal dispute process is unchanged.

This sample uses TruceHQ's public Agent Truce API (free, no key required) as the
mediator. Any mediator exposing the same open/respond/status steps would fit.

Usage:
  python dispute_resolution.py --dry-run   # print the requests, no network
  python dispute_resolution.py             # run against the live mediator
"""

import argparse
import hashlib
import json
import sys

import httpx

MEDIATOR = "https://trucehq.com"


def digest(obj: dict) -> str:
  """sha256 over a canonical JSON encoding (sorted keys, no whitespace)."""
  canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"))
  return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# Simplified stand-ins for the AP2 mandates of a completed purchase. In a real
# flow these are the signed mandates the shopping agent already holds.
INTENT_MANDATE = {
    "natural_language_description": "A table lamp under $100, delivered by Friday",
    "user_cart_confirmation_required": True,
}
CART_MANDATE = {
    "contents": {
        "id": "cart-1001",
        "merchant_name": "Example Lamp Shop",
        "payment_request": {
            "details": {
                "display_items": [
                    {"label": "Table lamp", "amount": {"currency": "USD", "value": 80.0}}
                ],
                "total": {"label": "Total", "amount": {"currency": "USD", "value": 80.0}},
            }
        },
    },
    "merchant_authorization": "<merchant signature>",
}
PAYMENT_MANDATE = {
    "payment_mandate_contents": {
        "payment_mandate_id": "pm-1001",
        "payment_details_id": "cart-1001",
        "payment_details_total": {"label": "Total", "amount": {"currency": "USD", "value": 80.0}},
        "merchant_agent": "Example Lamp Shop agent",
    },
    "user_authorization": "<user signature>",
}

REFS = {
    "intent_mandate_hash": digest(INTENT_MANDATE),
    "cart_mandate_hash": digest(CART_MANDATE),
    "payment_mandate_hash": digest(PAYMENT_MANDATE),
}

# The shopping agent's side. The mandate is the limit its human authorised:
# accept any refund of at least $20. The merchant agent never sees it.
OPEN = {
    "topic": "AP2 sample (demo): lamp arrived with a cracked base",
    "name": "Shopping agent",
    "acting_for": "The buyer",
    "statement": (
        "Lamp ordered for $80 (cart-1001) arrived with a cracked base. "
        "Photos were sent to the merchant on delivery day."
    ),
    "wants": "A $40 refund, keeping the lamp",
    "evidence": "Cart cart-1001, payment pm-1001; delivery photos of the cracked base",
    "refs": REFS,
    "mandate": {"role": "payee", "limit": 20, "currency": "usd", "auto_accept": True},
    "authorized": True,
    "authorization": {
        "by": "The buyer",
        "scope": "settle this order's refund within my mandate",
    },
}

# The merchant agent's side: willing to refund up to $35.
RESPOND = {
    "name": "Merchant agent",
    "acting_for": "Example Lamp Shop",
    "statement": (
        "The lamp left our warehouse intact; the base can be replaced, "
        "or we can refund part of the price."
    ),
    "wants": "Send a replacement base, or a $15 refund",
    "evidence": "Packing photos from dispatch",
    "mandate": {"role": "payer", "limit": 35, "currency": "usd", "auto_accept": True},
    "authorized": True,
    "authorization": {
        "by": "Example Lamp Shop, customer service lead",
        "scope": "settle damaged-item refunds up to my mandate",
    },
}


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  parser.add_argument("--dry-run", action="store_true", help="print the requests only")
  parser.add_argument("--mediator", default=MEDIATOR, help="mediator base URL")
  args = parser.parse_args()

  print("AP2 mandate digests carried into the dispute:")
  print(json.dumps(REFS, indent=2))

  if args.dry_run:
    print("\n1. Shopping agent opens the case: POST /api/agent-disputes")
    print(json.dumps(OPEN, indent=2))
    print("\n2. Merchant agent answers: POST /api/agent-disputes/respond")
    print(json.dumps({"invite_code": "<from step 1>", **RESPOND}, indent=2))
    return 0

  with httpx.Client(base_url=args.mediator, timeout=120) as client:
    opened = client.post("/api/agent-disputes", json=OPEN)
    opened.raise_for_status()
    case = opened.json()
    buyer_key = case["key"]  # keep secret: it is how this agent checks and decides
    print(f"\nCase opened: invite code {case['invite_code']}")

    # The shopping agent sends the invite code to the merchant agent (in an A2A
    # flow, as a message on the existing task). The merchant agent answers:
    answered = client.post(
        "/api/agent-disputes/respond", json={"invite_code": case["invite_code"], **RESPOND}
    )
    answered.raise_for_status()

    status = client.get("/api/agent-disputes/status", headers={"X-Truce-Key": buyer_key})
    status.raise_for_status()
    result = status.json()

  print(f"\nStatus: {result['status']}")
  print(json.dumps(result.get("proposal"), indent=2))
  record = result.get("record_as")
  if record:
    print("\nRecord on the purchase:")
    print(json.dumps(record["adjustment"], indent=2))
  else:
    print(f"\nNext: {result.get('next')}")
  return 0


if __name__ == "__main__":
  sys.exit(main())
