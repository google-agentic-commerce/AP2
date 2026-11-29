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

"""Tests for the merchant payment processor's signed payment receipt.

The AP2 specification requires the merchant payment processor to return
a signed Payment Receipt. These tests pin that the A2A processor signs
the receipt as an ES256 JWT, that the verifying key is published, that
the key persists across calls, and that a key supplied through the
environment is used instead of a generated one.
"""

import base64
import json

from ap2.sdk.generated.payment_receipt import PaymentReceipt
from ap2.sdk.jwt_helper import verify_jwt
from cryptography.hazmat.primitives.asymmetric import ec
from jwcrypto.jwk import JWK
from jwcrypto.jws import InvalidJWSObject, InvalidJWSSignature
import pytest

from roles.merchant_payment_processor_agent import tools


def _receipt() -> PaymentReceipt:
  return PaymentReceipt(
      status="Success",
      iss="processor.example",
      iat=1700000000,
      reference="mandate-hash",
      payment_id="pay-1",
      psp_confirmation_id="pay-1",
      network_confirmation_id="pay-1",
  )


def _jwt_header(token: str) -> dict:
  segment = token.split(".")[0]
  padding = "=" * (-len(segment) % 4)
  return json.loads(base64.urlsafe_b64decode(segment + padding))


@pytest.fixture
def processor_tools(tmp_path, monkeypatch):
  """Processor tools with key storage redirected to temp paths."""
  monkeypatch.setattr(
      tools,
      "MERCHANT_PAYMENT_PROCESSOR_KEY_PATH",
      tmp_path / "merchant_payment_processor_signing_key.pem",
  )
  monkeypatch.setattr(
      tools,
      "MERCHANT_PAYMENT_PROCESSOR_PUB_PATH",
      tmp_path / "merchant_payment_processor_signing_key.pub",
  )
  monkeypatch.delenv(
      "MERCHANT_PAYMENT_PROCESSOR_SIGNING_KEY_PEM", raising=False
  )
  return tools


def test_signed_receipt_verifies_with_published_key(
    processor_tools, tmp_path
):
  """The receipt JWT verifies under the published processor key."""
  token = processor_tools._sign_payment_receipt(_receipt())

  pub_path = tmp_path / "merchant_payment_processor_signing_key.pub"
  assert pub_path.exists()
  public_key = JWK.from_json(pub_path.read_text(encoding="utf-8"))
  payload = verify_jwt(token, public_key)
  assert payload == _receipt().model_dump()
  assert _jwt_header(token)["kid"] == "merchant-payment-processor-key-1"
  assert public_key.kid == "merchant-payment-processor-key-1"


def test_signed_receipt_detects_tampering(processor_tools, tmp_path):
  """A receipt whose payload is altered does not verify."""
  token = processor_tools._sign_payment_receipt(_receipt())
  header, _, signature = token.split(".")
  tampered_payload = _receipt().model_dump()
  tampered_payload["payment_id"] = "pay-2"
  tampered_segment = (
      base64.urlsafe_b64encode(
          json.dumps(tampered_payload).encode("utf-8")
      )
      .rstrip(b"=")
      .decode("ascii")
  )
  tampered = f"{header}.{tampered_segment}.{signature}"

  public_key = JWK.from_json(
      (tmp_path / "merchant_payment_processor_signing_key.pub").read_text(
          encoding="utf-8"
      )
  )
  with pytest.raises((InvalidJWSSignature, InvalidJWSObject, ValueError)):
    verify_jwt(tampered, public_key)


def test_processor_key_persists_across_calls(processor_tools, tmp_path):
  """Two receipts are signed by the same persisted key, under one kid."""
  first = processor_tools._sign_payment_receipt(_receipt())
  second = processor_tools._sign_payment_receipt(_receipt())

  assert (
      tmp_path / "merchant_payment_processor_signing_key.pem"
  ).exists()
  public_key = JWK.from_json(
      (tmp_path / "merchant_payment_processor_signing_key.pub").read_text(
          encoding="utf-8"
      )
  )
  assert verify_jwt(first, public_key)["payment_id"] == "pay-1"
  assert verify_jwt(second, public_key)["payment_id"] == "pay-1"
  assert _jwt_header(first)["kid"] == _jwt_header(second)["kid"]


def test_env_supplied_key_is_used_and_not_persisted(
    processor_tools, tmp_path, monkeypatch
):
  """A key supplied as a JWK in the environment signs, and is not stored."""
  supplied = JWK.from_pyca(ec.generate_private_key(ec.SECP256R1()))
  jwk_dict = json.loads(supplied.export())
  jwk_dict["kid"] = "supplied-key-1"
  supplied = JWK.from_json(json.dumps(jwk_dict))
  monkeypatch.setenv(
      "MERCHANT_PAYMENT_PROCESSOR_SIGNING_KEY_PEM", supplied.export()
  )

  token = processor_tools._sign_payment_receipt(_receipt())

  assert _jwt_header(token)["kid"] == "supplied-key-1"
  public_supplied = JWK.from_json(supplied.export_public())
  assert verify_jwt(token, public_supplied)["payment_id"] == "pay-1"
  assert not (
      tmp_path / "merchant_payment_processor_signing_key.pem"
  ).exists()
