package auth

import (
	"context"
	"log/slog"
	"net/http"
	"strings"
)

type contextKey string

const (
	UserContextKey contextKey = "user"
)

// User represents an authenticated user.
type User struct {
	ID    string `json:"id"`
	Email string `json:"email"`
	Role  string `json:"role"`
	KeyID string `json:"key_id,omitempty"`
}

// Middleware provides authentication and RBAC middleware.
type Middleware struct {
	logger   *slog.Logger
	keyStore *KeyStore // nil = legacy MVP mode
}

// NewMiddleware creates a new auth Middleware. keyStore may be nil for legacy mode.
func NewMiddleware(logger *slog.Logger, keyStore *KeyStore) *Middleware {
	return &Middleware{logger: logger, keyStore: keyStore}
}

// Authenticate validates the request and injects a User into the context.
func (m *Middleware) Authenticate(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		authHeader := r.Header.Get("Authorization")
		if authHeader == "" {
			writeJSON(w, http.StatusUnauthorized, map[string]string{"error": "missing authorization header"})
			return
		}

		token := strings.TrimPrefix(authHeader, "Bearer ")
		if token == authHeader {
			writeJSON(w, http.StatusUnauthorized, map[string]string{"error": "invalid authorization format, expected Bearer token"})
			return
		}

		// API key validation mode
		if m.keyStore != nil {
			apiKey := m.keyStore.ValidateKey(token)
			if apiKey == nil {
				writeJSON(w, http.StatusUnauthorized, map[string]string{"error": "invalid or revoked API key"})
				return
			}

			role := "developer"
			if apiKey.Admin {
				role = "admin"
			}

			user := &User{
				ID:    apiKey.Name,
				Role:  role,
				KeyID: apiKey.ID,
			}

			m.logger.Info("authenticated via API key",
				"key_id", apiKey.ID,
				"key_name", apiKey.Name,
				"admin", apiKey.Admin,
			)

			ctx := context.WithValue(r.Context(), UserContextKey, user)
			next.ServeHTTP(w, r.WithContext(ctx))
			return
		}

		// Legacy MVP fallback: headers-based auth
		user := &User{
			ID:    r.Header.Get("X-User-ID"),
			Email: r.Header.Get("X-User-Email"),
			Role:  r.Header.Get("X-User-Role"),
		}

		if user.ID == "" {
			user.ID = "anonymous"
		}
		if user.Role == "" {
			user.Role = "developer"
		}

		m.logger.Info("authenticated request",
			"user_id", user.ID,
			"role", user.Role,
		)

		ctx := context.WithValue(r.Context(), UserContextKey, user)
		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

// RequireAdmin checks that the authenticated user has the "admin" role.
// Must be applied after Authenticate.
func (m *Middleware) RequireAdmin(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		user := UserFromContext(r.Context())
		if user == nil || user.Role != "admin" {
			writeJSON(w, http.StatusForbidden, map[string]string{"error": "admin access required"})
			return
		}
		next.ServeHTTP(w, r)
	})
}

// UserFromContext extracts the User from the request context.
func UserFromContext(ctx context.Context) *User {
	user, ok := ctx.Value(UserContextKey).(*User)
	if !ok {
		return nil
	}
	return user
}

func writeJSON(w http.ResponseWriter, status int, v interface{}) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	// Simple manual encoding for error responses to avoid import cycle
	if m, ok := v.(map[string]string); ok {
		if errMsg, exists := m["error"]; exists {
			w.Write([]byte(`{"error":"` + errMsg + `"}`))
			return
		}
	}
}
