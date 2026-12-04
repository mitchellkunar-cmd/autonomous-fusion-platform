package auth

import (
	"io"
	"log/slog"
	"strings"
	"sync"
	"testing"

	"github.com/alicebob/miniredis/v2"
	"github.com/redis/go-redis/v9"
)

func testKeyStore(t *testing.T) *KeyStore {
	t.Helper()
	mr := miniredis.RunT(t)
	rdb := redis.NewClient(&redis.Options{Addr: mr.Addr()})
	return NewKeyStore(rdb, slog.New(slog.NewJSONHandler(io.Discard, nil)))
}

// ---------------------------------------------------------------------------
// Key generation
// ---------------------------------------------------------------------------

func TestGenerateKey_ReturnsPlaintextWithPrefix(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, _, err := ks.GenerateKey("test", false)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if !strings.HasPrefix(plaintext, "afp_") {
		t.Errorf("expected prefix afp_, got %q", plaintext)
	}
	// 4 prefix + 32 hex = 36 chars
	if len(plaintext) != 36 {
		t.Errorf("expected length 36, got %d", len(plaintext))
	}
}

func TestGenerateKey_StoresHashNotPlaintext(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, key, err := ks.GenerateKey("test", false)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if key.HashedKey == plaintext {
		t.Error("hashed key should not equal plaintext")
	}
	if key.HashedKey == "" {
		t.Error("hashed key should not be empty")
	}
}

func TestGenerateKey_PrefixField(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, key, err := ks.GenerateKey("test", false)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if key.Prefix != plaintext[:8] {
		t.Errorf("prefix should be first 8 chars of plaintext, got %q vs %q", key.Prefix, plaintext[:8])
	}
}

func TestGenerateKey_UniqueIDs(t *testing.T) {
	ks := testKeyStore(t)
	seen := make(map[string]bool)
	for i := 0; i < 100; i++ {
		_, key, err := ks.GenerateKey("test", false)
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if seen[key.ID] {
			t.Fatalf("duplicate ID: %s", key.ID)
		}
		seen[key.ID] = true
	}
}

func TestGenerateKey_AdminFlag(t *testing.T) {
	ks := testKeyStore(t)
	_, key, _ := ks.GenerateKey("admin-key", true)
	if !key.Admin {
		t.Error("expected admin=true")
	}
	_, key2, _ := ks.GenerateKey("regular-key", false)
	if key2.Admin {
		t.Error("expected admin=false")
	}
}

// ---------------------------------------------------------------------------
// Validation
// ---------------------------------------------------------------------------

func TestValidateKey_ValidKey(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, original, _ := ks.GenerateKey("test", false)
	result := ks.ValidateKey(plaintext)
	if result == nil {
		t.Fatal("expected valid key, got nil")
	}
	if result.ID != original.ID {
		t.Errorf("expected ID %s, got %s", original.ID, result.ID)
	}
}

func TestValidateKey_InvalidKey(t *testing.T) {
	ks := testKeyStore(t)
	ks.GenerateKey("test", false)
	result := ks.ValidateKey("afp_0000000000000000000000000000")
	if result != nil {
		t.Error("expected nil for invalid key")
	}
}

func TestValidateKey_RevokedKey(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, key, _ := ks.GenerateKey("test", false)
	ks.RevokeKey(key.ID)
	result := ks.ValidateKey(plaintext)
	if result != nil {
		t.Error("expected nil for revoked key")
	}
}

func TestValidateKey_EmptyString(t *testing.T) {
	ks := testKeyStore(t)
	result := ks.ValidateKey("")
	if result != nil {
		t.Error("expected nil for empty string")
	}
}

// ---------------------------------------------------------------------------
// Listing
// ---------------------------------------------------------------------------

func TestListKeys_ReturnsAllNonRevoked(t *testing.T) {
	ks := testKeyStore(t)
	ks.GenerateKey("key1", false)
	_, key2, _ := ks.GenerateKey("key2", false)
	ks.GenerateKey("key3", false)
	ks.RevokeKey(key2.ID)

	views := ks.ListKeys()
	if len(views) != 2 {
		t.Errorf("expected 2 keys, got %d", len(views))
	}
}

func TestListKeys_MaskedView(t *testing.T) {
	ks := testKeyStore(t)
	ks.GenerateKey("test", true)
	views := ks.ListKeys()
	if len(views) != 1 {
		t.Fatalf("expected 1 key, got %d", len(views))
	}
	v := views[0]
	if v.Name != "test" {
		t.Errorf("expected name 'test', got %q", v.Name)
	}
	if !v.Admin {
		t.Error("expected admin=true in view")
	}
	if v.Prefix == "" {
		t.Error("expected non-empty prefix")
	}
}

func TestListKeys_Empty(t *testing.T) {
	ks := testKeyStore(t)
	views := ks.ListKeys()
	if len(views) != 0 {
		t.Errorf("expected empty list, got %d", len(views))
	}
}

// ---------------------------------------------------------------------------
// Revocation
// ---------------------------------------------------------------------------

func TestRevokeKey_Success(t *testing.T) {
	ks := testKeyStore(t)
	_, key, _ := ks.GenerateKey("test", false)
	if !ks.RevokeKey(key.ID) {
		t.Error("expected revoke to succeed")
	}
}

func TestRevokeKey_NotFound(t *testing.T) {
	ks := testKeyStore(t)
	if ks.RevokeKey("nonexistent-id") {
		t.Error("expected revoke to fail for nonexistent id")
	}
}

func TestRevokeKey_AlreadyRevoked(t *testing.T) {
	ks := testKeyStore(t)
	_, key, _ := ks.GenerateKey("test", false)
	ks.RevokeKey(key.ID)
	if ks.RevokeKey(key.ID) {
		t.Error("expected second revoke to return false")
	}
}

// ---------------------------------------------------------------------------
// Usage tracking
// ---------------------------------------------------------------------------

func TestIncrementUsage_UpdatesCounters(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, key, _ := ks.GenerateKey("test", false)
	ks.IncrementUsage(key.ID, 100)
	ks.IncrementUsage(key.ID, 50)

	k := ks.ValidateKey(plaintext)
	if k == nil {
		t.Fatal("expected valid key after increment")
	}
	if k.RequestCount != 2 {
		t.Errorf("expected request_count 2, got %d", k.RequestCount)
	}
	if k.TokensConsumed != 150 {
		t.Errorf("expected tokens_consumed 150, got %d", k.TokensConsumed)
	}
}

func TestIncrementUsage_UpdatesLastUsed(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, key, _ := ks.GenerateKey("test", false)

	if !key.LastUsed.IsZero() {
		t.Error("expected zero LastUsed before increment")
	}

	ks.IncrementUsage(key.ID, 10)

	k := ks.ValidateKey(plaintext)
	if k == nil {
		t.Fatal("expected valid key after increment")
	}
	if k.LastUsed.IsZero() {
		t.Error("expected non-zero LastUsed after increment")
	}
}

// ---------------------------------------------------------------------------
// Bootstrap
// ---------------------------------------------------------------------------

func TestBootstrap_GeneratesAdminKeyWhenEmpty(t *testing.T) {
	ks := testKeyStore(t)
	key := ks.Bootstrap()
	if key == "" {
		t.Error("expected non-empty bootstrap key")
	}
	if !strings.HasPrefix(key, "afp_") {
		t.Errorf("expected afp_ prefix, got %q", key)
	}
	if ks.Count() != 1 {
		t.Errorf("expected 1 key after bootstrap, got %d", ks.Count())
	}
	// Verify it's an admin key
	apiKey := ks.ValidateKey(key)
	if apiKey == nil {
		t.Fatal("bootstrap key should be valid")
	}
	if !apiKey.Admin {
		t.Error("bootstrap key should be admin")
	}
}

func TestBootstrap_NoOpWhenKeysExist(t *testing.T) {
	ks := testKeyStore(t)
	ks.GenerateKey("existing", false)
	key := ks.Bootstrap()
	if key != "" {
		t.Error("expected empty string when keys already exist")
	}
	if ks.Count() != 1 {
		t.Errorf("expected 1 key, got %d", ks.Count())
	}
}

// ---------------------------------------------------------------------------
// Concurrency
// ---------------------------------------------------------------------------

func TestKeyStore_ConcurrentAccess(t *testing.T) {
	ks := testKeyStore(t)
	var wg sync.WaitGroup

	// Generate keys concurrently
	plaintexts := make([]string, 50)
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			pt, _, _ := ks.GenerateKey("concurrent", false)
			plaintexts[idx] = pt
		}(i)
	}
	wg.Wait()

	// Validate, list, and revoke concurrently
	for i := 0; i < 50; i++ {
		wg.Add(3)
		go func(pt string) {
			defer wg.Done()
			ks.ValidateKey(pt)
		}(plaintexts[i])
		go func() {
			defer wg.Done()
			ks.ListKeys()
		}()
		go func(pt string) {
			defer wg.Done()
			key := ks.ValidateKey(pt)
			if key != nil {
				ks.IncrementUsage(key.ID, 10)
			}
		}(plaintexts[i])
	}
	wg.Wait()
}
