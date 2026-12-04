package auth

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log/slog"
	"os"
	"time"

	"github.com/google/uuid"
	"github.com/redis/go-redis/v9"
)

const (
	keyPrefix    = "afp_"
	keyRandomLen = 16 // 16 bytes = 32 hex chars

	// Redis key prefixes for the key store.
	redisKeyByID   = "apikeys:id:"   // apikeys:id:<uuid> -> JSON(APIKey)
	redisKeyHashes = "apikeys:hashes" // hash map: sha256(plaintext) -> key ID
)

// APIKey represents a stored API key (hash only, never plaintext).
type APIKey struct {
	ID             string    `json:"id"`
	Name           string    `json:"name"`
	HashedKey      string    `json:"hashed_key"`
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

// KeyStore persists API keys in Redis so all gateway replicas share the same key set.
type KeyStore struct {
	rdb    *redis.Client
	logger *slog.Logger
}

// NewKeyStore creates a key store backed by Redis.
func NewKeyStore(rdb *redis.Client, logger *slog.Logger) *KeyStore {
	return &KeyStore{
		rdb:    rdb,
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

	if err := ks.saveKey(key, hashed); err != nil {
		return "", nil, fmt.Errorf("save key to redis: %w", err)
	}

	ks.logger.Info("API key created", "id", id, "name", name, "admin", admin)
	return plaintext, key, nil
}

// ValidateKey checks a plaintext key against stored hashes.
// Returns the APIKey if valid and not revoked, nil otherwise.
func (ks *KeyStore) ValidateKey(plaintext string) *APIKey {
	hashed := hashKey(plaintext)
	ctx := context.Background()

	id, err := ks.rdb.HGet(ctx, redisKeyHashes, hashed).Result()
	if err != nil {
		return nil
	}

	key, err := ks.loadKey(id)
	if err != nil || key == nil {
		return nil
	}

	if key.Revoked {
		return nil
	}
	return key
}

// ListKeys returns all non-revoked keys as masked views.
func (ks *KeyStore) ListKeys() []MaskedKeyView {
	ctx := context.Background()
	hashMap, err := ks.rdb.HGetAll(ctx, redisKeyHashes).Result()
	if err != nil {
		ks.logger.Error("failed to list key hashes from redis", "error", err)
		return []MaskedKeyView{}
	}

	// Collect unique IDs
	seen := make(map[string]bool)
	var views []MaskedKeyView
	for _, id := range hashMap {
		if seen[id] {
			continue
		}
		seen[id] = true

		key, err := ks.loadKey(id)
		if err != nil || key == nil || key.Revoked {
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
	key, err := ks.loadKey(id)
	if err != nil || key == nil || key.Revoked {
		return false
	}

	key.Revoked = true
	if err := ks.saveKeyOnly(key); err != nil {
		ks.logger.Error("failed to save revoked key", "error", err, "id", id)
		return false
	}

	ks.logger.Info("API key revoked", "id", id, "name", key.Name)
	return true
}

// IncrementUsage atomically increments request_count and tokens_consumed, updates last_used.
func (ks *KeyStore) IncrementUsage(id string, tokens int64) {
	key, err := ks.loadKey(id)
	if err != nil || key == nil {
		return
	}
	key.RequestCount++
	key.TokensConsumed += tokens
	key.LastUsed = time.Now()

	if err := ks.saveKeyOnly(key); err != nil {
		ks.logger.Error("failed to save usage update", "error", err, "id", id)
	}
}

// Count returns the number of active (non-revoked) keys.
func (ks *KeyStore) Count() int {
	ctx := context.Background()
	hashMap, err := ks.rdb.HGetAll(ctx, redisKeyHashes).Result()
	if err != nil {
		return 0
	}

	seen := make(map[string]bool)
	count := 0
	for _, id := range hashMap {
		if seen[id] {
			continue
		}
		seen[id] = true

		key, err := ks.loadKey(id)
		if err != nil || key == nil {
			continue
		}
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

	// Allow a static bootstrap key via environment variable for Docker/dev setups
	if staticKey := os.Getenv("BOOTSTRAP_API_KEY"); staticKey != "" {
		return ks.bootstrapStatic(staticKey)
	}

	plaintext, _, err := ks.GenerateKey("bootstrap-admin", true)
	if err != nil {
		ks.logger.Error("failed to bootstrap admin key", "error", err)
		return ""
	}
	return plaintext
}

// bootstrapStatic registers a caller-provided plaintext key as the admin key.
func (ks *KeyStore) bootstrapStatic(plaintext string) string {
	hashed := hashKey(plaintext)
	id := uuid.New().String()

	key := &APIKey{
		ID:        id,
		Name:      "bootstrap-admin",
		HashedKey: hashed,
		Prefix:    plaintext[:min(8, len(plaintext))],
		Admin:     true,
		CreatedAt: time.Now(),
	}

	if err := ks.saveKey(key, hashed); err != nil {
		ks.logger.Error("failed to save static bootstrap key", "error", err)
		return ""
	}

	ks.logger.Info("static bootstrap API key registered", "id", id)
	return plaintext
}

// --- Redis helpers ---

func (ks *KeyStore) saveKey(key *APIKey, hashed string) error {
	ctx := context.Background()
	data, err := json.Marshal(key)
	if err != nil {
		return err
	}

	pipe := ks.rdb.Pipeline()
	pipe.Set(ctx, redisKeyByID+key.ID, data, 0)
	pipe.HSet(ctx, redisKeyHashes, hashed, key.ID)
	_, err = pipe.Exec(ctx)
	return err
}

func (ks *KeyStore) saveKeyOnly(key *APIKey) error {
	ctx := context.Background()
	data, err := json.Marshal(key)
	if err != nil {
		return err
	}
	return ks.rdb.Set(ctx, redisKeyByID+key.ID, data, 0).Err()
}

func (ks *KeyStore) loadKey(id string) (*APIKey, error) {
	ctx := context.Background()
	data, err := ks.rdb.Get(ctx, redisKeyByID+id).Bytes()
	if err == redis.Nil {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}

	var key APIKey
	if err := json.Unmarshal(data, &key); err != nil {
		return nil, err
	}
	return &key, nil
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
