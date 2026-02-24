package auth

import (
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func testHandler() (*KeyHandler, *KeyStore) {
	ks := NewKeyStore(slog.New(slog.NewJSONHandler(io.Discard, nil)))
	return NewKeyHandler(ks), ks
}

// ---------------------------------------------------------------------------
// POST /v1/admin/keys — Create
// ---------------------------------------------------------------------------

func TestHandleCreate_Success(t *testing.T) {
	h, _ := testHandler()

	req := httptest.NewRequest(http.MethodPost, "/v1/admin/keys", strings.NewReader(`{"name":"test-key","admin":false}`))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	h.HandleCreate()(w, req)

	if w.Code != http.StatusCreated {
		t.Fatalf("expected 201, got %d: %s", w.Code, w.Body.String())
	}

	var resp createKeyResponse
	json.Unmarshal(w.Body.Bytes(), &resp)

	if !strings.HasPrefix(resp.Key, "afp_") {
		t.Errorf("expected key with afp_ prefix, got %q", resp.Key)
	}
	if resp.Name != "test-key" {
		t.Errorf("expected name 'test-key', got %q", resp.Name)
	}
	if resp.Admin {
		t.Error("expected admin=false")
	}
	if resp.ID == "" {
		t.Error("expected non-empty ID")
	}
}

func TestHandleCreate_AdminKey(t *testing.T) {
	h, ks := testHandler()

	req := httptest.NewRequest(http.MethodPost, "/v1/admin/keys", strings.NewReader(`{"name":"admin-key","admin":true}`))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	h.HandleCreate()(w, req)

	if w.Code != http.StatusCreated {
		t.Fatalf("expected 201, got %d", w.Code)
	}

	var resp createKeyResponse
	json.Unmarshal(w.Body.Bytes(), &resp)

	if !resp.Admin {
		t.Error("expected admin=true")
	}

	// Verify the key validates as admin
	apiKey := ks.ValidateKey(resp.Key)
	if apiKey == nil {
		t.Fatal("created key should be valid")
	}
	if !apiKey.Admin {
		t.Error("created key should be admin")
	}
}

func TestHandleCreate_MissingName(t *testing.T) {
	h, _ := testHandler()

	req := httptest.NewRequest(http.MethodPost, "/v1/admin/keys", strings.NewReader(`{"admin":false}`))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	h.HandleCreate()(w, req)

	if w.Code != http.StatusBadRequest {
		t.Errorf("expected 400, got %d", w.Code)
	}
}

func TestHandleCreate_InvalidJSON(t *testing.T) {
	h, _ := testHandler()

	req := httptest.NewRequest(http.MethodPost, "/v1/admin/keys", strings.NewReader(`{broken`))
	req.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	h.HandleCreate()(w, req)

	if w.Code != http.StatusBadRequest {
		t.Errorf("expected 400, got %d", w.Code)
	}
}

// ---------------------------------------------------------------------------
// GET /v1/admin/keys — List
// ---------------------------------------------------------------------------

func TestHandleList_ReturnsKeys(t *testing.T) {
	h, ks := testHandler()
	ks.GenerateKey("key1", false)
	ks.GenerateKey("key2", true)
	ks.GenerateKey("key3", false)

	req := httptest.NewRequest(http.MethodGet, "/v1/admin/keys", nil)
	w := httptest.NewRecorder()
	h.HandleList()(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}

	var resp struct {
		Data []MaskedKeyView `json:"data"`
	}
	json.Unmarshal(w.Body.Bytes(), &resp)

	if len(resp.Data) != 3 {
		t.Errorf("expected 3 keys, got %d", len(resp.Data))
	}
}

func TestHandleList_NoPlaintextInResponse(t *testing.T) {
	h, ks := testHandler()
	plaintext, _, _ := ks.GenerateKey("test", false)

	req := httptest.NewRequest(http.MethodGet, "/v1/admin/keys", nil)
	w := httptest.NewRecorder()
	h.HandleList()(w, req)

	body := w.Body.String()
	if strings.Contains(body, plaintext) {
		t.Error("response should not contain plaintext key")
	}
	if strings.Contains(body, "hashed_key") {
		t.Error("response should not contain hashed_key field")
	}
}

func TestHandleList_Empty(t *testing.T) {
	h, _ := testHandler()

	req := httptest.NewRequest(http.MethodGet, "/v1/admin/keys", nil)
	w := httptest.NewRecorder()
	h.HandleList()(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}

	var resp struct {
		Data []MaskedKeyView `json:"data"`
	}
	json.Unmarshal(w.Body.Bytes(), &resp)

	if len(resp.Data) != 0 {
		t.Errorf("expected empty data, got %d", len(resp.Data))
	}
}

// ---------------------------------------------------------------------------
// DELETE /v1/admin/keys/{id} — Revoke
// ---------------------------------------------------------------------------

func TestHandleRevoke_Success(t *testing.T) {
	h, ks := testHandler()
	_, key, _ := ks.GenerateKey("test", false)

	req := httptest.NewRequest(http.MethodDelete, "/v1/admin/keys/"+key.ID, nil)
	req.SetPathValue("id", key.ID)
	w := httptest.NewRecorder()
	h.HandleRevoke()(w, req)

	if w.Code != http.StatusOK {
		t.Errorf("expected 200, got %d: %s", w.Code, w.Body.String())
	}

	var resp map[string]string
	json.Unmarshal(w.Body.Bytes(), &resp)
	if resp["status"] != "revoked" {
		t.Errorf("expected status 'revoked', got %q", resp["status"])
	}
}

func TestHandleRevoke_NotFound(t *testing.T) {
	h, _ := testHandler()

	req := httptest.NewRequest(http.MethodDelete, "/v1/admin/keys/nonexistent", nil)
	req.SetPathValue("id", "nonexistent")
	w := httptest.NewRecorder()
	h.HandleRevoke()(w, req)

	if w.Code != http.StatusNotFound {
		t.Errorf("expected 404, got %d", w.Code)
	}
}

func TestHandleRevoke_MissingID(t *testing.T) {
	h, _ := testHandler()

	req := httptest.NewRequest(http.MethodDelete, "/v1/admin/keys/", nil)
	// Don't set path value — simulate missing ID
	w := httptest.NewRecorder()
	h.HandleRevoke()(w, req)

	if w.Code != http.StatusBadRequest {
		t.Errorf("expected 400, got %d", w.Code)
	}
}
