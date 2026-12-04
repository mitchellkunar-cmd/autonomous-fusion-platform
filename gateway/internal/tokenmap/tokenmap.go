package tokenmap

import (
	"crypto/rand"
	"encoding/hex"
	"regexp"
	"sync"
	"time"
)

// maskedPattern matches [MASKED:category:TK_hex] placeholders.
var maskedPattern = regexp.MustCompile(`\[MASKED:\w+:(TK_[0-9a-f]+)\]`)

// Mapping represents a single token-to-original-value mapping produced by sanitization.
type Mapping struct {
	Token    string `json:"token"`
	Original string `json:"original"`
	Category string `json:"category"`
}

// TokenMap provides session-scoped, in-memory mapping between tokens and original values.
// Token maps are never persisted to disk. If the process crashes, maps are lost (fail-secure).
type TokenMap struct {
	mu        sync.RWMutex
	forward   map[string]string // token -> original value
	reverse   map[string]string // original value -> token
	createdAt time.Time
	expiresAt time.Time
}

// New creates a new TokenMap with the given TTL.
func New(ttl time.Duration) *TokenMap {
	now := time.Now()
	return &TokenMap{
		forward:   make(map[string]string),
		reverse:   make(map[string]string),
		createdAt: now,
		expiresAt: now.Add(ttl),
	}
}

// Store maps an original value to a token. If the value was already stored, returns the existing token.
func (tm *TokenMap) Store(original string) string {
	tm.mu.Lock()
	defer tm.mu.Unlock()

	if token, exists := tm.reverse[original]; exists {
		return token
	}

	token := generateToken()
	tm.forward[token] = original
	tm.reverse[original] = token
	return token
}

// Restore retrieves the original value for a token. Returns empty string if not found.
func (tm *TokenMap) Restore(token string) (string, bool) {
	tm.mu.RLock()
	defer tm.mu.RUnlock()
	val, ok := tm.forward[token]
	return val, ok
}

// RestoreAll replaces all [MASKED:category:token] placeholders in the text with their original values.
// It first tries to match the full placeholder pattern, then falls back to raw token replacement.
func (tm *TokenMap) RestoreAll(text string) string {
	tm.mu.RLock()
	defer tm.mu.RUnlock()

	// First pass: replace full [MASKED:category:TK_xxx] placeholders
	result := maskedPattern.ReplaceAllStringFunc(text, func(match string) string {
		subs := maskedPattern.FindStringSubmatch(match)
		if len(subs) < 2 {
			return match
		}
		token := subs[1]
		if original, ok := tm.forward[token]; ok {
			return original
		}
		return match
	})

	// Second pass: replace any remaining bare tokens (defensive)
	for token, original := range tm.forward {
		for {
			i := findIndex(result, token)
			if i < 0 {
				break
			}
			result = result[:i] + original + result[i+len(token):]
		}
	}
	return result
}

// Size returns the number of stored mappings.
func (tm *TokenMap) Size() int {
	tm.mu.RLock()
	defer tm.mu.RUnlock()
	return len(tm.forward)
}

// IsExpired checks if the token map has expired.
func (tm *TokenMap) IsExpired() bool {
	return time.Now().After(tm.expiresAt)
}

// Destroy clears all mappings.
func (tm *TokenMap) Destroy() {
	tm.mu.Lock()
	defer tm.mu.Unlock()
	tm.forward = make(map[string]string)
	tm.reverse = make(map[string]string)
}

func generateToken() string {
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	return "TK_" + hex.EncodeToString(b)
}

func findIndex(s, substr string) int {
	for i := 0; i <= len(s)-len(substr); i++ {
		if s[i:i+len(substr)] == substr {
			return i
		}
	}
	return -1
}
