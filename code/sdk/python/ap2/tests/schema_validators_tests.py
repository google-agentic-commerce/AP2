"""Tests for the schema validators enforcing the ``contains`` keyword.

The open mandate schemas require ``constraints`` to contain a
``payment.reference`` (open Payment Mandate) or a ``checkout.line_items``
(open Checkout Mandate) constraint.  The code generator does not lower
``contains`` into the models, so ``ap2.sdk.schema_validators`` restores the
rule at runtime.
"""

import pytest

from ap2.sdk.checkout_mandate_chain import CheckoutMandateChain
from ap2.sdk.generated.open_checkout_mandate import (
    AllowedMerchants,
    OpenCheckoutMandate,
)
from ap2.sdk.generated.open_payment_mandate import (
    AmountRange,
    OpenPaymentMandate,
    PaymentReference,
)
from ap2.sdk.generated.types.merchant import Merchant
from ap2.sdk.payment_mandate_chain import PaymentMandateChain
from ap2.tests.conftest import (
    make_cnf,
    sample_line_items,
    sample_payment_mandate,
    sample_payment_reference,
)
from pydantic import ValidationError


def _cnf():
    return {'jwk': {'kty': 'EC'}}


# ── OpenPaymentMandate: constraints must contain payment.reference ───────


def test_open_payment_mandate_rejects_empty_constraints():
    """``constraints: []`` is rejected, as the schema says."""
    with pytest.raises(ValidationError, match='payment.reference'):
        OpenPaymentMandate(constraints=[], cnf=_cnf())


def test_open_payment_mandate_rejects_constraints_without_reference():
    """Constraints without a payment.reference are rejected."""
    with pytest.raises(ValidationError, match='payment.reference'):
        OpenPaymentMandate(
            constraints=[AmountRange(max=5000, currency='USD')],
            cnf=_cnf(),
        )


def test_open_payment_mandate_accepts_reference():
    """A payment.reference among the constraints passes."""
    mandate = OpenPaymentMandate(
        constraints=[
            AmountRange(max=5000, currency='USD'),
            sample_payment_reference(),
        ],
        cnf=_cnf(),
    )
    assert any(isinstance(c, PaymentReference) for c in mandate.constraints)


def test_open_payment_mandate_model_validate_rejects_empty_constraints():
    """``model_validate`` of a payload without the reference is rejected."""
    payload = {
        'vct': 'mandate.payment.open.1',
        'constraints': [],
        'cnf': _cnf(),
    }
    with pytest.raises(ValidationError, match='payment.reference'):
        OpenPaymentMandate.model_validate(payload)


# ── OpenCheckoutMandate: constraints must contain line_items ─────────────


def test_open_checkout_mandate_rejects_empty_constraints():
    """``constraints: []`` is rejected, as the schema says."""
    with pytest.raises(ValidationError, match='checkout.line_items'):
        OpenCheckoutMandate(constraints=[], cnf=_cnf())


def test_open_checkout_mandate_rejects_constraints_without_line_items():
    """Constraints without checkout.line_items are rejected."""
    with pytest.raises(ValidationError, match='checkout.line_items'):
        OpenCheckoutMandate(
            constraints=[
                AllowedMerchants(allowed=[Merchant(id='m-1', name='Shop')])
            ],
            cnf=_cnf(),
        )


def test_open_checkout_mandate_accepts_line_items():
    """A checkout.line_items among the constraints passes."""
    mandate = OpenCheckoutMandate(
        constraints=[sample_line_items()],
        cnf=_cnf(),
    )
    assert len(mandate.constraints) == 1


# ── The rule holds on the chain parse path ───────────────────────────────


def test_payment_chain_parse_rejects_missing_reference(
    user_key, user_public_key, agent_key, holder
):
    """A verified chain whose open mandate has no reference does not parse."""
    unchecked = OpenPaymentMandate.model_construct(
        vct='mandate.payment.open.1',
        constraints=[],
        cnf=make_cnf(agent_key),
    )
    open_tok = holder.create(payloads=[unchecked], issuer_key=user_key)
    tok_chain = holder.present(
        holder_key=agent_key,
        mandate_token=open_tok,
        payloads=[sample_payment_mandate()],
        aud='merchant',
        nonce='merchant-nonce',
    )
    payloads = holder.verify(
        token=tok_chain,
        key_or_provider=lambda _token: user_public_key,
    )
    with pytest.raises(ValidationError, match='payment.reference'):
        PaymentMandateChain.parse(payloads)


def test_checkout_chain_parse_rejects_missing_line_items():
    """An open checkout mandate without line_items does not parse."""
    payloads = [
        {'vct': 'mandate.checkout.open.1', 'constraints': [], 'cnf': _cnf()},
        {'checkout_jwt': 'jwt', 'checkout_hash': 'hash'},
    ]
    with pytest.raises(ValidationError, match='checkout.line_items'):
        CheckoutMandateChain.parse(payloads)
