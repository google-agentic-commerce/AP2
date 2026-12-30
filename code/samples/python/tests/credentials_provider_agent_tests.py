# Copyright 2025 Google LLC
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

"""Regression tests for the credential provider's token-to-mandate binding.

A payment mandate must be bound only to the payment credential token that the
shopping agent presents with it, never to another request's token.
"""

import asyncio
import json
import sys
import time

from pathlib import Path

import pytest

from ap2.sdk.generated.payment_mandate import PaymentMandate
from ap2.sdk.generated.types.amount import Amount
from ap2.sdk.generated.types.merchant import Merchant
from ap2.sdk.generated.types.payment_instrument import PaymentInstrument
from ap2.sdk.mandate import MandateClient
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from jwcrypto.jwk import JWK

_SAMPLES_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SAMPLES_SRC) not in sys.path:
  sys.path.insert(0, str(_SAMPLES_SRC))

from roles.credentials_provider_agent import account_manager  # noqa: E402

_PAYMENT_MANDATE_SD_JWT_KEY = "ap2.mandates.PaymentMandateSdJwt"
_BUGS_CARD = "American Express ending in 4444"
_BUGS_SECOND_CARD = "American Express ending in 8888"
_BUGS_X402 = "Bugs's x402 Base USDC Wallet"
_DAFFY_BANK = "Main checking account"


@pytest.fixture(autouse=True)
def _clean_token_store():
  account_manager._token.clear()
  yield
  account_manager._token.clear()


def _signing_key():
  key = ec.generate_private_key(ec.SECP256R1())
  jwk = JWK.from_pyca(key)
  jwk_dict = json.loads(jwk.export())
  jwk_dict["kid"] = "user-key-1"
  return key, JWK.from_json(json.dumps(jwk_dict))


def _signed_payment_mandate(key: JWK, transaction_id: str) -> str:
  now = int(time.time())
  mandate = PaymentMandate(
      transaction_id=transaction_id,
      payee=Merchant(
          id="merchant_1",
          name="Generic Merchant",
          website="https://demo-merchant.example",
      ),
      payment_amount=Amount(amount=100, currency="USD"),
      payment_instrument=PaymentInstrument(
          type="card", id="stub", description="Card •••4242"
      ),
      iat=now,
      exp=now + 3600,
  )
  return MandateClient().create(payloads=[mandate], issuer_key=key)


class _FakeUpdater:

  def __init__(self):
    self.completed = False

  async def complete(self):
    self.completed = True


def _load_tools(tmp_path, monkeypatch):
  """Imports the credential provider tools with a test verification key."""
  tools = pytest.importorskip("roles.credentials_provider_agent.tools")
  ec_key, jwk = _signing_key()
  pub_path = tmp_path / "agent_provider_signing_key.pub"
  pub_path.write_bytes(
      ec_key.public_key().public_bytes(
          serialization.Encoding.PEM,
          serialization.PublicFormat.SubjectPublicKeyInfo,
      )
  )
  monkeypatch.setattr(tools, "_AGENT_PROVIDER_PUB_KEY_PATH", str(pub_path))
  return tools, jwk


def _run_signed_mandate_handler(
    tools, sdjwt: str, token=None, include_token: bool = True
):
  data_parts = [{_PAYMENT_MANDATE_SD_JWT_KEY: sdjwt}]
  if include_token:
    data_parts.append({"payment_credential_token": token})
  updater = _FakeUpdater()
  asyncio.run(tools.handle_signed_payment_mandate(data_parts, updater, None))
  return updater


def test_interleaved_mandates_bind_to_presented_token(tmp_path, monkeypatch):
  tools, key = _load_tools(tmp_path, monkeypatch)
  # User A's token is issued first, then User B's token. User B's token is the
  # most recent unbound token when User A's signed mandate arrives.
  token_a = account_manager.create_token("bugsbunny@gmail.com", _BUGS_CARD)
  token_b = account_manager.create_token("daffyduck@gmail.com", _DAFFY_BANK)

  updater = _run_signed_mandate_handler(
      tools, _signed_payment_mandate(key, "tx_a"), token_a
  )
  assert updater.completed

  assert (
      account_manager.get_credentials_by_transaction_id("tx_a")["alias"]
      == _BUGS_CARD
  )
  assert account_manager.get_credentials_by_transaction_id("tx_b") is None
  assert account_manager._token[token_b]["payment_mandate_id"] is None

  updater = _run_signed_mandate_handler(
      tools, _signed_payment_mandate(key, "tx_b"), token_b
  )
  assert updater.completed
  assert (
      account_manager.get_credentials_by_transaction_id("tx_b")["alias"]
      == _DAFFY_BANK
  )


def test_signed_mandate_requires_credential_token(tmp_path, monkeypatch):
  tools, key = _load_tools(tmp_path, monkeypatch)
  token = account_manager.create_token("bugsbunny@gmail.com", _BUGS_CARD)
  sdjwt = _signed_payment_mandate(key, "tx_a")

  with pytest.raises(ValueError, match="payment credential token"):
    _run_signed_mandate_handler(tools, sdjwt, include_token=False)

  assert account_manager.get_credentials_by_transaction_id("tx_a") is None
  assert account_manager._token[token]["payment_mandate_id"] is None


def test_signed_mandate_rejects_unknown_token(tmp_path, monkeypatch):
  tools, key = _load_tools(tmp_path, monkeypatch)
  token = account_manager.create_token("bugsbunny@gmail.com", _BUGS_CARD)
  sdjwt = _signed_payment_mandate(key, "tx_a")

  with pytest.raises(ValueError, match="not found"):
    _run_signed_mandate_handler(tools, sdjwt, "not_an_issued_token")

  assert account_manager.get_credentials_by_transaction_id("tx_a") is None
  assert account_manager._token[token]["payment_mandate_id"] is None


def test_signed_mandate_binds_x402_payment_payload_token(tmp_path, monkeypatch):
  tools, key = _load_tools(tmp_path, monkeypatch)
  token = account_manager.create_token("bugsbunny@gmail.com", _BUGS_X402)
  assert isinstance(token, dict)
  account_manager.create_token("daffyduck@gmail.com", _DAFFY_BANK)

  # The x402 payload travels through the A2A DataPart as JSON.
  sent_token = json.loads(json.dumps(token))
  updater = _run_signed_mandate_handler(
      tools, _signed_payment_mandate(key, "tx_x402"), sent_token
  )
  assert updater.completed

  credential = account_manager.get_credentials_by_transaction_id("tx_x402")
  assert credential["brand"] == "x402"
  assert credential["alias"] == _BUGS_X402


def test_update_token_rejects_rebinding_to_another_mandate():
  token_a = account_manager.create_token("bugsbunny@gmail.com", _BUGS_CARD)
  token_b = account_manager.create_token(
      "bugsbunny@gmail.com", _BUGS_SECOND_CARD
  )

  account_manager.update_token(token_a, "tx_a")
  # Re-sending the same mandate for the same token is a no-op.
  account_manager.update_token(token_a, "tx_a")

  with pytest.raises(ValueError, match="different payment mandate"):
    account_manager.update_token(token_a, "tx_b")
  with pytest.raises(ValueError, match="already bound to another token"):
    account_manager.update_token(token_b, "tx_a")

  assert (
      account_manager.get_credentials_by_transaction_id("tx_a")["alias"]
      == _BUGS_CARD
  )
  assert account_manager.get_credentials_by_transaction_id("tx_b") is None


def test_shopping_agent_presents_token_with_signed_mandate(monkeypatch):
  shopping_tools = pytest.importorskip("roles.shopping_agent.tools")
  sent_messages = []

  class _FakeCredentialsProviderClient:

    async def send_a2a_message(self, message):
      sent_messages.append(message)

  monkeypatch.setattr(
      shopping_tools,
      "credentials_provider_client",
      _FakeCredentialsProviderClient(),
  )

  class _ToolContext:
    state = {
        "payment_mandate_sdjwt": "signed-payment-mandate",
        "payment_credential_token": {
            "value": "fake_payment_credential_token_0",
            "url": "http://localhost:8002/a2a/credentials_provider",
        },
        "shopping_context_id": "context-1",
        "risk_data": "",
    }

  asyncio.run(
      shopping_tools.send_signed_mandates_to_credentials_provider(
          _ToolContext()
      )
  )

  assert len(sent_messages) == 1
  data_parts = {}
  for part in sent_messages[0].parts:
    data = getattr(part.root, "data", None)
    if data:
      data_parts.update(data)
  assert (
      data_parts["payment_credential_token"]
      == "fake_payment_credential_token_0"
  )
  assert data_parts[_PAYMENT_MANDATE_SD_JWT_KEY] == "signed-payment-mandate"
