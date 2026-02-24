package auth

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"log/slog"
	"sync"
	"time"

	"github.com/google/uuid"
)

const (
	keyPrefix    = "afp_"
	keyRandomLen = 16 // 16 bytes = 32 hex chars
)

// APIKey represents a stored API key (hash only, never plaintext).
type APIKey struct {
	ID             string    `json:"id"`
	Name           string    `json:"name"`
	HashedKey      string    `json:"-"` // SHA-256 hex, never serialized
	Prefix         string    `json:"prefix"`
	Admin          bool      `json:"admin"`
	CreatedAt      time.Time `json:"created_at"`
	LastUsed       time.Time `json:"last_used,omitempty"`
	RequestCount   int64     `json:"request_count"`
	TokensConsumed int64     `json:"tokens_consumed"`
	Revoked        bool      `json:"revoked"`
}

// MaskedKeyView is the API key info safe for listing (no hash, no plaintext).
type MaskedKeyView struct {
	ID             string    `json:"id"`
	Name           string    `json:"name"`
	Prefix         string    `json:"prefix"`
	Admin          bool      `json:"admin"`
	CreatedAt      time.Time `json:"created_at"`
	LastUsed       time.Time `json:"last_used,omitempty"`
	RequestCount   int64     `json:"request_count"`
	TokensConsumed int64     `json:"tokens_consumed"`
}

// KeyStore is an in-memory, thread-safe store for API keys.
type KeyStore struct {
	mu     sync.RWMutex
	keys   map[string]*APIKey // id -> APIKey
	hashes map[string]string  // sha256(plaintext) -> key ID
	logger *slog.Logger
}

// NewKeyStore creates an empty key store.
func NewKeyStore(logger *slog.Logger) *KeyStore {
	return &KeyStore{
		keys:   make(map[string]*APIKey),
		hashes: make(map[string]string),
		logger: logger,
	}
}

// GenerateKey creates a new key, stores its hash, and returns the plaintext once.
func (ks *KeyStore) GenerateKey(name string, admin bool) (string, *APIKey, error) {
	plaintext, err := generatePlaintext()
	if err != nil {
		return "", nil, err
	}

	hashed := hashKey(plaintext)
	id := uuid.New().String()

	key := &APIKey{
		ID:        id,
		Name:      name,
		HashedKey: hashed,
		Prefix:    plaintext[:8],
		Admin:     admin,
		CreatedAt: time.Now(),
	}

	ks.mu.Lock()
	ks.keys[id] = key
	ks.hashes[hashed] = id
	ks.mu.Unlock()

	ks.logger.Info("API key created", "id", id, "name", name, "admin", admin)
	return plaintext, key, nil
}

// ValidateKey checks a plaintext key against stored hashes.
// Returns the APIKey if valid and not revoked, nil otherwise.
func (ks *KeyStore) ValidateKey(plaintext string) *APIKey {
	hashed := hashKey(plaintext)

	ks.mu.RLock()
	id, exists := ks.hashes[hashed]
	if !exists {
		ks.mu.RUnlock()
		return nil
	}
	key := ks.keys[id]
	ks.mu.RUnlock()

	if key == nil || key.Revoked {
		return nil
	}
	return key
}

// ListKeys returns all non-revoked keys as masked views.
func (ks *KeyStore) ListKeys() []MaskedKeyView {
	ks.mu.RLock()
	defer ks.mu.RUnlock()

	var views []MaskedKeyView
	for _, key := range ks.keys {
		if key.Revoked {
			continue
		}
		views = append(views, MaskedKeyView{
			ID:             key.ID,
			Name:           key.Name,
			Prefix:         key.Prefix,
			Admin:          key.Admin,
			CreatedAt:      key.CreatedAt,
			LastUsed:       key.LastUsed,
			RequestCount:   key.RequestCount,
			TokensConsumed: key.TokensConsumed,
		})
	}
	if views == nil {
		views = []MaskedKeyView{}
	}
	return views
}

// RevokeKey marks a key as revoked by ID. Returns false if not found or already revoked.
func (ks *KeyStore) RevokeKey(id string) bool {
	ks.mu.Lock()
	defer ks.mu.Unlock()

	key, exists := ks.keys[id]
	if !exists || key.Revoked {
		return false
	}
	key.Revoked = true
	ks.logger.Info("API key revoked", "id", id, "name", key.Name)
	return true
}

// IncrementUsage atomically increments request_count and tokens_consumed, updates last_used.
func (ks *KeyStore) IncrementUsage(id string, tokens int64) {
	ks.mu.Lock()
	defer ks.mu.Unlock()

	key, exists := ks.keys[id]
	if !exists {
		return
	}
	key.RequestCount++
	key.TokensConsumed += tokens
	key.LastUsed = time.Now()
}

// Count returns the number of active (non-revoked) keys.
func (ks *KeyStore) Count() int {
	ks.mu.RLock()
	defer ks.mu.RUnlock()

	count := 0
	for _, key := range ks.keys {
		if !key.Revoked {
			count++
		}
	}
	return count
}

// Bootstrap generates an initial admin key if the store is empty.
// Returns the plaintext key, or empty string if the store already has keys.
func (ks *KeyStore) Bootstrap() string {
	if ks.Count() > 0 {
		return ""
	}
	plaintext, _, err := ks.GenerateKey("bootstrap-admin", true)
	if err != nil {
		ks.logger.Error("failed to bootstrap admin key", "error", err)
		return ""
	}
	return plaintext
}

func generatePlaintext() (string, error) {
	b := make([]byte, keyRandomLen)
	if _, err := rand.Read(b); err != nil {
		return "", fmt.Errorf("generate random bytes: %w", err)
	}
	return keyPrefix + hex.EncodeToString(b), nil
}

func hashKey(plaintext string) string {
	h := sha256.Sum256([]byte(plaintext))
	return hex.EncodeToString(h[:])
}
