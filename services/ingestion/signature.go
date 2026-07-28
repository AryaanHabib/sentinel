package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"strings"
)

const sha256SignaturePrefix = "sha256="

// verifySignature reports whether signatureHeader is a valid HMAC-SHA256
// signature (as sent by GitHub in the X-Hub-Signature-256 header) of payload,
// computed using secret. It uses a constant-time comparison to avoid timing
// side channels.
func verifySignature(secret string, payload []byte, signatureHeader string) bool {
	if secret == "" || signatureHeader == "" {
		return false
	}
	if !strings.HasPrefix(signatureHeader, sha256SignaturePrefix) {
		return false
	}

	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write(payload)
	expected := hex.EncodeToString(mac.Sum(nil))

	got := signatureHeader[len(sha256SignaturePrefix):]
	return hmac.Equal([]byte(expected), []byte(got))
}
