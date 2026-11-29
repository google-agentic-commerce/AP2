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

"""Tests for the merchant agent's published key and configured identity.

These tests pin two behaviors of roles.merchant_agent.tools:

* the merchant's public signing key is published as a JWK, so the
  checkout JWT can be verified independently of the signed object;
* the merchant identity (id, name, key id) comes from configuration.
"""

import asyncio
import base64
import importlib
import json
import os

from ap2.sdk.jwt_helper import verify_jwt
from jwcrypto.jwk import JWK
import pytest

from roles.merchant_agent import storage, tools


def _b64url_decode(segment: str) -> dict:
  padding = "=" * (-len(segment) % 4)
  return json.loads(base64.urlsafe_b64decode(segment + padding))


def _jwt_header(token: str) -> dict:
  return _b64url_decode(token.split(".")[0])


class _StubUpdater:
  """Minimal TaskUpdater stand-in capturing artifacts."""

  def __init__(self):
    self.context_id = "test-context"
    self.artifacts = []
    self.completed = False

  async def add_artifact(self, parts):
    self.artifacts.extend(parts)

  async def complete(self):
    self.completed = True


def _checkout_jwt(updater: _StubUpdater) -> str:
  for part in updater.artifacts:
    data = getattr(part.root, "data", None)
    if data and "ap2.checkout" in data:
      return data["ap2.checkout"]["checkout_jwt"]
  raise AssertionError("no checkout artifact was produced")


@pytest.fixture
def merchant_tools(tmp_path, monkeypatch):
  """Merchant tools with key publication redirected to a temp path."""
  monkeypatch.setattr(
      tools, "MERCHANT_PUB_PATH", tmp_path / "merchant_signing_key.pub"
  )
  monkeypatch.setattr(tools, "_MERCHANT_KEY_PATH", "")
  return tools


def test_checkout_jwt_verifies_with_published_key(merchant_tools, tmp_path):
  """The published JWK verifies the checkout JWT the merchant returns."""
  storage.set_cart_data(
      "cart-1",
      {"amount": 55.0, "item_label": "Roses", "currency": "USD"},
  )
  updater = _StubUpdater()
  asyncio.run(
      merchant_tools.create_checkout([{"cart_id": "cart-1"}], updater, None)
  )

  token = _checkout_jwt(updater)
  pub_path = tmp_path / "merchant_signing_key.pub"
  assert pub_path.exists()
  public_key = JWK.from_json(pub_path.read_text(encoding="utf-8"))
  payload = verify_jwt(token, public_key)
  assert payload["merchant"]["id"] == "merchant_1"
  assert payload["merchant"]["name"] == "Generic Merchant"
  assert _jwt_header(token)["kid"] == "merchant-key-1"
  assert public_key.kid == "merchant-key-1"


def test_merchant_identity_comes_from_configuration(tmp_path, monkeypatch):
  """MERCHANT_ID, MERCHANT_NAME and MERCHANT_KEY_ID configure the merchant."""
  monkeypatch.setenv("MERCHANT_ID", "acme-1")
  monkeypatch.setenv("MERCHANT_NAME", "Acme Flowers")
  monkeypatch.setenv("MERCHANT_KEY_ID", "acme-key-7")
  reloaded = importlib.reload(tools)
  try:
    monkeypatch.setattr(
        reloaded, "MERCHANT_PUB_PATH", tmp_path / "merchant_signing_key.pub"
    )
    monkeypatch.setattr(reloaded, "_MERCHANT_KEY_PATH", "")
    storage.set_cart_data(
        "cart-2",
        {"amount": 10.0, "item_label": "Tulips", "currency": "USD"},
    )
    updater = _StubUpdater()
    asyncio.run(
        reloaded.create_checkout([{"cart_id": "cart-2"}], updater, None)
    )
    token = _checkout_jwt(updater)
    public_key = JWK.from_json(
        (tmp_path / "merchant_signing_key.pub").read_text(encoding="utf-8")
    )
    payload = verify_jwt(token, public_key)
    assert payload["merchant"]["id"] == "acme-1"
    assert payload["merchant"]["name"] == "Acme Flowers"
    assert _jwt_header(token)["kid"] == "acme-key-7"
    assert public_key.kid == "acme-key-7"
  finally:
    for var in ("MERCHANT_ID", "MERCHANT_NAME", "MERCHANT_KEY_ID"):
      os.environ.pop(var, None)
    importlib.reload(tools)
