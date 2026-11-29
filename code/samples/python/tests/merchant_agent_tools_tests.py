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

"""Tests for the merchant agent's payment receipt relay.

When the payment processor returns a payment receipt, the merchant
agent relays it to the buyer. These tests pin that the relay carries
the processor's signed Payment Receipt JWT through alongside the
structured receipt, so the buyer receives the signed receipt the
specification requires, not only the unsigned object.
"""

import asyncio

from a2a.types import Artifact, DataPart, Part, Task, TaskState, TaskStatus
from common.constants import (
  PAYMENT_MANDATE_SD_JWT_KEY,
  PAYMENT_RECEIPT_DATA_KEY,
  PAYMENT_RECEIPT_JWT_DATA_KEY,
)

from roles.merchant_agent import tools


class _StubUpdater:
  """Minimal TaskUpdater stand-in capturing artifacts and status."""

  def __init__(self):
    self.context_id = "test-context"
    self.artifacts = []
    self.completed = False
    self.status = None

  async def add_artifact(self, parts):
    self.artifacts.extend(parts)

  async def complete(self):
    self.completed = True

  async def update_status(self, state=None, message=None):
    self.status = (state, message)


class _StubProcessorClient:
  """PaymentRemoteA2aClient stand-in returning a canned task."""

  def __init__(self, task):
    self._task = task

  async def send_a2a_message(self, message):
    return self._task


def test_initiate_payment_forwards_signed_receipt_jwt(monkeypatch):
  """The relayed receipt artifact carries the processor's signed JWT."""
  receipt = {
      "status": "Success",
      "iss": "processor.example",
      "iat": 1700000000,
      "reference": "mandate-hash",
      "payment_id": "pay-1",
      "psp_confirmation_id": "pay-1",
      "network_confirmation_id": "pay-1",
  }
  processor_task = Task(
      id="processor-task",
      context_id="test-context",
      status=TaskStatus(state=TaskState.completed),
      artifacts=[
          Artifact(
              artifact_id="receipt-1",
              parts=[
                  Part(
                      root=DataPart(
                          data={
                              PAYMENT_RECEIPT_DATA_KEY: receipt,
                              PAYMENT_RECEIPT_JWT_DATA_KEY: (
                                  "header.payload.signature"
                              ),
                          }
                      )
                  )
              ],
          )
      ],
  )
  monkeypatch.setattr(
      tools,
      "PaymentRemoteA2aClient",
      lambda **kwargs: _StubProcessorClient(processor_task),
  )
  updater = _StubUpdater()
  data_parts = [
      {PAYMENT_MANDATE_SD_JWT_KEY: "mandate-sd-jwt"},
      {"risk_data": "risk"},
  ]
  asyncio.run(tools.initiate_payment(data_parts, updater, None))

  forwarded = [
      part.root.data
      for part in updater.artifacts
      if getattr(part.root, "data", None)
  ]
  assert len(forwarded) == 1
  assert forwarded[0][PAYMENT_RECEIPT_DATA_KEY]["payment_id"] == "pay-1"
  assert (
      forwarded[0][PAYMENT_RECEIPT_JWT_DATA_KEY]
      == "header.payload.signature"
  )
