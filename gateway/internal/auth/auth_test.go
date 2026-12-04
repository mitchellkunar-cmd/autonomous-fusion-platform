package auth

import (
	"context"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"testing"
)

func testMiddleware(ks *KeyStore) *Middleware {
	return NewMiddleware(slog.New(slog.NewJSONHandler(io.Discard, nil)), ks)
}

// captureUser is a handler that extracts the User from context for test assertions.
func captureUser(user **User) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		*user = UserFromContext(r.Context())
		w.WriteHeader(http.StatusOK)
	})
}

// ---------------------------------------------------------------------------
// Authenticate with KeyStore
// ---------------------------------------------------------------------------

func TestAuthenticate_ValidAPIKey(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, _, _ := ks.GenerateKey("test-user", false)
	mw := testMiddleware(ks)

	var user *User
	handler := mw.Authenticate(captureUser(&user))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer "+plaintext)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}
	if user == nil {
		t.Fatal("expected user in context")
	}
	if user.ID != "test-user" {
		t.Errorf("expected user ID 'test-user', got %q", user.ID)
	}
}

func TestAuthenticate_InvalidAPIKey(t *testing.T) {
	ks := testKeyStore(t)
	ks.GenerateKey("test", false)
	mw := testMiddleware(ks)

	handler := mw.Authenticate(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("should not reach handler")
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer afp_invalidinvalidinvalidinvalid")
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusUnauthorized {
		t.Errorf("expected 401, got %d", w.Code)
	}
}

func TestAuthenticate_RevokedAPIKey(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, key, _ := ks.GenerateKey("test", false)
	ks.RevokeKey(key.ID)
	mw := testMiddleware(ks)

	handler := mw.Authenticate(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("should not reach handler")
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer "+plaintext)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusUnauthorized {
		t.Errorf("expected 401, got %d", w.Code)
	}
}

func TestAuthenticate_MissingAuthHeader(t *testing.T) {
	ks := testKeyStore(t)
	mw := testMiddleware(ks)

	handler := mw.Authenticate(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("should not reach handler")
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusUnauthorized {
		t.Errorf("expected 401, got %d", w.Code)
	}
}

func TestAuthenticate_NonBearerFormat(t *testing.T) {
	ks := testKeyStore(t)
	mw := testMiddleware(ks)

	handler := mw.Authenticate(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("should not reach handler")
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Basic dXNlcjpwYXNz")
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusUnauthorized {
		t.Errorf("expected 401, got %d", w.Code)
	}
}

func TestAuthenticate_AdminKeyGetsAdminRole(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, _, _ := ks.GenerateKey("admin-user", true)
	mw := testMiddleware(ks)

	var user *User
	handler := mw.Authenticate(captureUser(&user))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer "+plaintext)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}
	if user.Role != "admin" {
		t.Errorf("expected role 'admin', got %q", user.Role)
	}
}

func TestAuthenticate_RegularKeyGetsDeveloperRole(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, _, _ := ks.GenerateKey("dev-user", false)
	mw := testMiddleware(ks)

	var user *User
	handler := mw.Authenticate(captureUser(&user))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer "+plaintext)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}
	if user.Role != "developer" {
		t.Errorf("expected role 'developer', got %q", user.Role)
	}
}

func TestAuthenticate_SetsKeyIDOnUser(t *testing.T) {
	ks := testKeyStore(t)
	plaintext, apiKey, _ := ks.GenerateKey("test", false)
	mw := testMiddleware(ks)

	var user *User
	handler := mw.Authenticate(captureUser(&user))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer "+plaintext)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if user.KeyID != apiKey.ID {
		t.Errorf("expected KeyID %q, got %q", apiKey.ID, user.KeyID)
	}
}

func TestAuthenticate_NilKeyStore_LegacyFallback(t *testing.T) {
	mw := NewMiddleware(slog.New(slog.NewJSONHandler(io.Discard, nil)), nil)

	var user *User
	handler := mw.Authenticate(captureUser(&user))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("Authorization", "Bearer any-token")
	req.Header.Set("X-User-ID", "legacy-user")
	req.Header.Set("X-User-Role", "admin")
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}
	if user.ID != "legacy-user" {
		t.Errorf("expected ID 'legacy-user', got %q", user.ID)
	}
	if user.Role != "admin" {
		t.Errorf("expected role 'admin', got %q", user.Role)
	}
}

// ---------------------------------------------------------------------------
// RequireAdmin
// ---------------------------------------------------------------------------

func TestRequireAdmin_AdminAllowed(t *testing.T) {
	mw := testMiddleware(nil)
	handler := mw.RequireAdmin(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	ctx := context.WithValue(req.Context(), UserContextKey, &User{ID: "admin", Role: "admin"})
	req = req.WithContext(ctx)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Errorf("expected 200, got %d", w.Code)
	}
}

func TestRequireAdmin_NonAdminDenied(t *testing.T) {
	mw := testMiddleware(nil)
	handler := mw.RequireAdmin(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("should not reach handler")
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	ctx := context.WithValue(req.Context(), UserContextKey, &User{ID: "dev", Role: "developer"})
	req = req.WithContext(ctx)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusForbidden {
		t.Errorf("expected 403, got %d", w.Code)
	}
}

func TestRequireAdmin_NoUser(t *testing.T) {
	mw := testMiddleware(nil)
	handler := mw.RequireAdmin(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("should not reach handler")
	}))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	w := httptest.NewRecorder()
	handler.ServeHTTP(w, req)

	if w.Code != http.StatusForbidden {
		t.Errorf("expected 403, got %d", w.Code)
	}
}
