// Copyright 2025 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     https://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

package merchant_agent

import (
	"testing"

	"github.com/google-agentic-commerce/ap2/samples/go/pkg/ap2/types"
	"github.com/google-agentic-commerce/ap2/samples/go/pkg/common"
)

func newTestStorage() *Storage {
	return &Storage{
		cartMandates: make(map[string]*types.CartMandate),
		riskData:     make(map[string]map[string]interface{}),
	}
}

func TestCreateCartMandateFormatsAmounts(t *testing.T) {
	// 0.1 + 0.2 is 0.30000000000000004 in floating point.
	cart, err := newTestStorage().CreateCartMandate([]Product{
		{Name: "First", Price: 0.1},
		{Name: "Second", Price: 0.2},
	})
	if err != nil {
		t.Fatalf("CreateCartMandate failed: %v", err)
	}

	details := cart.Contents.PaymentRequest.Details
	if got := details.DisplayItems[0].Amount.Value; got != "0.10" {
		t.Errorf("Expected item value '0.10', got '%s'", got)
	}
	if got := details.Total.Amount.Value; got != "0.30" {
		t.Errorf("Expected total '0.30', got '%s'", got)
	}
}

func TestUpdateCartAddsShippingAndTaxToTotal(t *testing.T) {
	storage := GetStorage()
	cart, err := storage.CreateCartMandate([]Product{{Name: "Shirt", Price: 19.99}})
	if err != nil {
		t.Fatalf("CreateCartMandate failed: %v", err)
	}
	updater := common.NewTaskUpdater("ctx-update-cart")
	storage.StoreRiskData(updater.GetContextID(), map[string]interface{}{"device_id": "test"})

	err = UpdateCart([]map[string]interface{}{
		{"cart_id": cart.Contents.ID},
		{"shipping_address": map[string]interface{}{"city": "Sample City"}},
	}, updater)
	if err != nil {
		t.Fatalf("UpdateCart failed: %v", err)
	}

	if got := cart.Contents.PaymentRequest.Details.Total.Amount.Value; got != "23.49" {
		t.Errorf("Expected total '23.49', got '%s'", got)
	}
}

func TestSumItemsRejectsInvalidAmount(t *testing.T) {
	items := []types.PaymentItem{
		{Label: "Bad", Amount: types.PaymentCurrencyAmount{Currency: "USD", Value: "abc"}},
	}
	if got, err := sumItems(items); err == nil {
		t.Errorf("Expected an error, got total '%s'", got)
	}
}
