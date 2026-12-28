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

package types

import (
	"encoding/json"
	"testing"
)

func TestPaymentCurrencyAmountMarshalsValueAsString(t *testing.T) {
	got, err := json.Marshal(PaymentCurrencyAmount{Currency: "USD", Value: "19.90"})
	if err != nil {
		t.Fatalf("Marshal failed: %v", err)
	}

	want := `{"currency":"USD","value":"19.90"}`
	if string(got) != want {
		t.Errorf("Expected %s, got %s", want, got)
	}
}

func TestPaymentCurrencyAmountUnmarshal(t *testing.T) {
	tests := []struct {
		name  string
		value string
		want  string
	}{
		{"string", `"19.90"`, "19.90"},
		{"negative string", `"-5.00"`, "-5.00"},
		{"legacy number", `19.99`, "19.99"},
		{"legacy integer", `2`, "2"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var got PaymentCurrencyAmount
			data := `{"currency":"USD","value":` + tt.value + `}`
			if err := json.Unmarshal([]byte(data), &got); err != nil {
				t.Fatalf("Unmarshal failed: %v", err)
			}
			if got.Currency != "USD" || got.Value != tt.want {
				t.Errorf("Expected USD %s, got %s %s", tt.want, got.Currency, got.Value)
			}
		})
	}
}

func TestPaymentCurrencyAmountRejectsInvalidValue(t *testing.T) {
	for _, data := range []string{
		`{"currency":"USD","value":"abc"}`,
		`{"currency":"USD","value":"1,000.00"}`,
		`{"currency":"USD","value":""}`,
		`{"currency":"USD","value":true}`,
		`{"currency":"USD","value":null}`,
		`{"currency":"USD"}`,
	} {
		var got PaymentCurrencyAmount
		if err := json.Unmarshal([]byte(data), &got); err == nil {
			t.Errorf("Expected an error for %s, got %+v", data, got)
		}
	}
}
