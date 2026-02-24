package tokenmap

import (
	"testing"
	"time"
)

func TestTokenMap_StoreAndRestore(t *testing.T) {
	tm := New(5 * time.Minute)

	token := tm.Store("sensitive-value")
	if token == "" {
		t.Fatal("expected non-empty token")
	}

	restored, ok := tm.Restore(token)
	if !ok {
		t.Fatal("expected to find token")
	}
	if restored != "sensitive-value" {
		t.Errorf("expected 'sensitive-value', got %q", restored)
	}
}

func TestTokenMap_DuplicateStore(t *testing.T) {
	tm := New(5 * time.Minute)

	token1 := tm.Store("same-value")
	token2 := tm.Store("same-value")

	if token1 != token2 {
		t.Errorf("expected same token for duplicate store, got %q and %q", token1, token2)
	}
	if tm.Size() != 1 {
		t.Errorf("expected size 1, got %d", tm.Size())
	}
}

func TestTokenMap_RestoreAll(t *testing.T) {
	tm := New(5 * time.Minute)

	token1 := tm.Store("John")
	token2 := tm.Store("Doe")

	text := "Name: " + token1 + " " + token2
	restored := tm.RestoreAll(text)

	if restored != "Name: John Doe" {
		t.Errorf("expected 'Name: John Doe', got %q", restored)
	}
}

func TestTokenMap_NotFound(t *testing.T) {
	tm := New(5 * time.Minute)

	_, ok := tm.Restore("nonexistent")
	if ok {
		t.Error("expected not found for nonexistent token")
	}
}

func TestTokenMap_Destroy(t *testing.T) {
	tm := New(5 * time.Minute)
	tm.Store("value")

	tm.Destroy()

	if tm.Size() != 0 {
		t.Errorf("expected empty map after destroy, got size %d", tm.Size())
	}
}

func TestTokenMap_Expiry(t *testing.T) {
	tm := New(1 * time.Millisecond)
	time.Sleep(5 * time.Millisecond)

	if !tm.IsExpired() {
		t.Error("expected token map to be expired")
	}
}
