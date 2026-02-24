package tokenmap

import (
	"context"
	"testing"
	"time"

	"github.com/alicebob/miniredis/v2"
	"github.com/redis/go-redis/v9"
)

func setupTestStore(t *testing.T, ttl time.Duration) (*SessionStore, *miniredis.Miniredis) {
	t.Helper()
	mr := miniredis.RunT(t)
	client := redis.NewClient(&redis.Options{Addr: mr.Addr()})
	store := NewSessionStore(client, ttl)
	return store, mr
}

func TestStoreAndRetrieveMappings(t *testing.T) {
	store, _ := setupTestStore(t, 30*time.Minute)
	ctx := context.Background()

	session := NewSession(0)
	mappings := []Mapping{
		{Token: "TK_abc123", Original: "123-45-6789", Category: "ssn"},
		{Token: "TK_def456", Original: "john@acme.com", Category: "email"},
		{Token: "TK_ghi789", Original: "300000012345678", Category: "oracle_object_id"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}

	got, err := store.GetMappings(ctx, session.ID)
	if err != nil {
		t.Fatalf("GetMappings failed: %v", err)
	}
	if len(got) != 3 {
		t.Fatalf("expected 3 mappings, got %d", len(got))
	}

	// Verify each mapping round-trips correctly
	for i, m := range mappings {
		if got[i].Token != m.Token || got[i].Original != m.Original || got[i].Category != m.Category {
			t.Errorf("mapping %d mismatch: want %+v, got %+v", i, m, got[i])
		}
	}
}

func TestRemapAccuracy(t *testing.T) {
	store, _ := setupTestStore(t, 30*time.Minute)
	ctx := context.Background()

	session := NewSession(0)
	mappings := []Mapping{
		{Token: "TK_ssn001", Original: "999-88-7766", Category: "ssn"},
		{Token: "TK_email01", Original: "emp@globex.com", Category: "email"},
		{Token: "TK_oid001", Original: "300000055667788", Category: "oracle_object_id"},
		{Token: "TK_rest01", Original: "/hcmRestApi/resources/v1/payrollResults", Category: "fusion_rest_api"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}

	// Simulate a response that contains tokens from the sanitized prompt
	response := `The employee [MASKED:ssn:TK_ssn001] at [MASKED:email:TK_email01] has
payroll record [MASKED:oracle_object_id:TK_oid001]. Check results at
[MASKED:fusion_rest_api:TK_rest01] for details.`

	remapped, err := store.Remap(ctx, session.ID, response)
	if err != nil {
		t.Fatalf("Remap failed: %v", err)
	}

	// Tokens should be replaced with originals
	for _, m := range mappings {
		if contains(remapped, m.Token) {
			t.Errorf("token %q should have been replaced in remapped text", m.Token)
		}
		if !contains(remapped, m.Original) {
			t.Errorf("original value %q should appear in remapped text", m.Original)
		}
	}
}

func TestRemapMultipleOccurrences(t *testing.T) {
	store, _ := setupTestStore(t, 30*time.Minute)
	ctx := context.Background()

	session := NewSession(0)
	mappings := []Mapping{
		{Token: "TK_id001", Original: "300000012345678", Category: "oracle_object_id"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}

	// Token appears twice in the response
	response := "Record TK_id001 was updated. See TK_id001 for details."
	remapped, err := store.Remap(ctx, session.ID, response)
	if err != nil {
		t.Fatalf("Remap failed: %v", err)
	}

	expected := "Record 300000012345678 was updated. See 300000012345678 for details."
	if remapped != expected {
		t.Errorf("expected %q, got %q", expected, remapped)
	}
}

func TestSessionExpiry(t *testing.T) {
	store, mr := setupTestStore(t, 2*time.Second)
	ctx := context.Background()

	session := NewSession(2 * time.Second)
	mappings := []Mapping{
		{Token: "TK_exp001", Original: "sensitive-data", Category: "ssn"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}

	// Verify data exists before expiry
	got, err := store.GetMappings(ctx, session.ID)
	if err != nil {
		t.Fatalf("GetMappings before expiry failed: %v", err)
	}
	if len(got) != 1 {
		t.Fatalf("expected 1 mapping before expiry, got %d", len(got))
	}

	// Fast-forward miniredis past the TTL
	mr.FastForward(3 * time.Second)

	got, err = store.GetMappings(ctx, session.ID)
	if err != nil {
		t.Fatalf("GetMappings after expiry failed: %v", err)
	}
	if got != nil {
		t.Errorf("expected nil mappings after expiry, got %d mappings", len(got))
	}
}

func TestSessionExpiryRemapReturnsOriginal(t *testing.T) {
	store, mr := setupTestStore(t, 1*time.Second)
	ctx := context.Background()

	session := NewSession(1 * time.Second)
	mappings := []Mapping{
		{Token: "TK_gone", Original: "secret", Category: "ssn"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}

	mr.FastForward(2 * time.Second)

	response := "The value is TK_gone in the output."
	remapped, err := store.Remap(ctx, session.ID, response)
	if err != nil {
		t.Fatalf("Remap after expiry failed: %v", err)
	}
	if remapped != response {
		t.Errorf("expected original text after expiry, got %q", remapped)
	}
}

func TestDeleteSession(t *testing.T) {
	store, _ := setupTestStore(t, 30*time.Minute)
	ctx := context.Background()

	session := NewSession(0)
	mappings := []Mapping{
		{Token: "TK_del001", Original: "to-be-deleted", Category: "ssn"},
		{Token: "TK_del002", Original: "also-deleted", Category: "email"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}

	// Verify data exists
	got, err := store.GetMappings(ctx, session.ID)
	if err != nil || len(got) != 2 {
		t.Fatalf("expected 2 mappings before delete, got %d (err: %v)", len(got), err)
	}

	// Delete the session
	if err := store.DeleteSession(ctx, session.ID); err != nil {
		t.Fatalf("DeleteSession failed: %v", err)
	}

	// Verify data is gone
	got, err = store.GetMappings(ctx, session.ID)
	if err != nil {
		t.Fatalf("GetMappings after delete failed: %v", err)
	}
	if got != nil {
		t.Errorf("expected nil mappings after delete, got %d", len(got))
	}
}

func TestDeleteSessionRemapReturnsOriginal(t *testing.T) {
	store, _ := setupTestStore(t, 30*time.Minute)
	ctx := context.Background()

	session := NewSession(0)
	mappings := []Mapping{
		{Token: "TK_gone2", Original: "was-here", Category: "ssn"},
	}

	if err := store.StoreMapping(ctx, session.ID, mappings); err != nil {
		t.Fatalf("StoreMapping failed: %v", err)
	}
	if err := store.DeleteSession(ctx, session.ID); err != nil {
		t.Fatalf("DeleteSession failed: %v", err)
	}

	response := "Value: TK_gone2"
	remapped, err := store.Remap(ctx, session.ID, response)
	if err != nil {
		t.Fatalf("Remap after delete failed: %v", err)
	}
	if remapped != response {
		t.Errorf("expected original text after delete, got %q", remapped)
	}
}

func TestRemapNoMatchingSession(t *testing.T) {
	store, _ := setupTestStore(t, 30*time.Minute)
	ctx := context.Background()

	response := "This response has TK_fake tokens but no session exists."
	remapped, err := store.Remap(ctx, "nonexistent-session-id", response)
	if err != nil {
		t.Fatalf("Remap with no session failed: %v", err)
	}
	if remapped != response {
		t.Errorf("expected original text for nonexistent session, got %q", remapped)
	}
}

func TestNewSessionDefaults(t *testing.T) {
	s := NewSession(0)
	if s.ID == "" {
		t.Error("expected non-empty session ID")
	}
	if s.TTL != defaultTTL {
		t.Errorf("expected default TTL %v, got %v", defaultTTL, s.TTL)
	}
	if s.CreatedAt.IsZero() {
		t.Error("expected non-zero CreatedAt")
	}
}

func TestNewSessionCustomTTL(t *testing.T) {
	s := NewSession(5 * time.Minute)
	if s.TTL != 5*time.Minute {
		t.Errorf("expected TTL 5m, got %v", s.TTL)
	}
}

func contains(s, substr string) bool {
	return len(s) >= len(substr) && findIndex(s, substr) >= 0
}
