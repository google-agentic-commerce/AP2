"""Pydantic validators for JSON Schema rules the code generator drops.

The open mandate schemas require their ``constraints`` arrays to *contain*
a particular constraint

- ``payment.reference`` for an open Payment Mandate
  (``open_payment_mandate.json``), and
- ``checkout.line_items`` for an open Checkout Mandate
  (``open_checkout_mandate.json``).

The code generator does not lower JSON Schema ``contains`` into the
generated models, so the rule is enforced here instead.  ``generate.py``
wires these functions into the generated ``OpenPaymentMandate`` and
``OpenCheckoutMandate`` models through the generator's ``--validators``
option, which keeps the rule from being lost on regeneration.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationInfo


def _constraint_types(constraints: list[Any]) -> set[str | None]:
    """Return the ``type`` tag of each parsed constraint."""
    return {getattr(constraint, 'type', None) for constraint in constraints}


def require_payment_reference(
    constraints: list[Any], info: ValidationInfo
) -> list[Any]:
    """Require at least one ``payment.reference`` constraint.

    This enforces the ``contains`` keyword of ``open_payment_mandate.json``:
    an open Payment Mandate must bind to its Checkout through a
    ``payment.reference`` constraint.  Without it a verifier that supplies
    the expected checkout hash gets no evaluator for it, because the
    constraint evaluators are created per constraint found.

    Args:
      constraints: Validated ``constraints`` field of ``OpenPaymentMandate``.
      info: Pydantic validation info (unused).

    Returns:
      The validated constraints unchanged.

    Raises:
      ValueError: If no ``payment.reference`` constraint is present.
    """
    del info
    if 'payment.reference' not in _constraint_types(constraints):
        raise ValueError(
            'OpenPaymentMandate constraints must contain a '
            "'payment.reference' constraint"
        )
    return constraints


def require_line_items(
    constraints: list[Any], info: ValidationInfo
) -> list[Any]:
    """Require at least one ``checkout.line_items`` constraint.

    This enforces the ``contains`` keyword of ``open_checkout_mandate.json``:
    an open Checkout Mandate must state the line items the checkout is
    allowed to hold.

    Args:
      constraints: Validated ``constraints`` field of ``OpenCheckoutMandate``.
      info: Pydantic validation info (unused).

    Returns:
      The validated constraints unchanged.

    Raises:
      ValueError: If no ``checkout.line_items`` constraint is present.
    """
    del info
    if 'checkout.line_items' not in _constraint_types(constraints):
        raise ValueError(
            'OpenCheckoutMandate constraints must contain a '
            "'checkout.line_items' constraint"
        )
    return constraints
