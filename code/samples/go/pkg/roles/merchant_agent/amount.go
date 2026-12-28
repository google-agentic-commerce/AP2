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
	"fmt"
	"math/big"
	"strconv"

	"github.com/google-agentic-commerce/ap2/samples/go/pkg/ap2/types"
)

// formatPrice renders a USD price as a decimal string with two decimal places.
func formatPrice(price float64) string {
	return strconv.FormatFloat(price, 'f', 2, 64)
}

// sumItems adds up the item amounts exactly and returns a decimal string with
// two decimal places.
func sumItems(items []types.PaymentItem) (string, error) {
	total := new(big.Rat)
	for _, item := range items {
		value, ok := new(big.Rat).SetString(item.Amount.Value)
		if !ok {
			return "", fmt.Errorf("invalid amount %q for item %q", item.Amount.Value, item.Label)
		}
		total.Add(total, value)
	}
	return total.FloatString(2), nil
}
