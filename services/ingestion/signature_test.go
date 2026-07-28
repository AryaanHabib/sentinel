package main

import "testing"

func TestVerifySignature(t *testing.T) {
	const secret = "mysecret"
	payload := []byte(`{"hello":"world"}`)
	// Computed independently via: openssl dgst -sha256 -hmac "mysecret"
	const validSig = "sha256=c15378d6581bcd0759288df30dd0eaffadc4fa4258ffe3b8cbdf13555e7f329f"

	tests := []struct {
		name      string
		secret    string
		payload   []byte
		signature string
		want      bool
	}{
		{"valid signature", secret, payload, validSig, true},
		{"wrong secret", "othersecret", payload, validSig, false},
		{"tampered payload", secret, []byte(`{"hello":"world!"}`), validSig, false},
		{"missing sha256 prefix", secret, payload, validSig[len("sha256="):], false},
		{"empty signature header", secret, payload, "", false},
		{"empty secret", "", payload, validSig, false},
		{"garbage signature", secret, payload, "sha256=not-valid-hex", false},
		{"truncated signature", secret, payload, "sha256=c15378d6", false},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := verifySignature(tt.secret, tt.payload, tt.signature)
			if got != tt.want {
				t.Errorf("verifySignature() = %v, want %v", got, tt.want)
			}
		})
	}
}
