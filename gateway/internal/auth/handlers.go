package auth

import (
	"encoding/json"
	"net/http"
	"time"
)

// KeyHandler provides HTTP handlers for API key management.
type KeyHandler struct {
	store *KeyStore
}

// NewKeyHandler creates a new KeyHandler.
func NewKeyHandler(store *KeyStore) *KeyHandler {
	return &KeyHandler{store: store}
}

type createKeyRequest struct {
	Name  string `json:"name"`
	Admin bool   `json:"admin"`
}

type createKeyResponse struct {
	Key       string    `json:"key"`
	ID        string    `json:"id"`
	Name      string    `json:"name"`
	Admin     bool      `json:"admin"`
	CreatedAt time.Time `json:"created_at"`
}

// HandleCreate returns a handler for POST /v1/admin/keys.
// The plaintext key is returned once and never stored.
func (h *KeyHandler) HandleCreate() http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var req createKeyRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusBadRequest)
			json.NewEncoder(w).Encode(map[string]string{"error": "invalid request body"})
			return
		}

		if req.Name == "" {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusBadRequest)
			json.NewEncoder(w).Encode(map[string]string{"error": "name is required"})
			return
		}

		plaintext, apiKey, err := h.store.GenerateKey(req.Name, req.Admin)
		if err != nil {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusInternalServerError)
			json.NewEncoder(w).Encode(map[string]string{"error": "failed to generate key"})
			return
		}

		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusCreated)
		json.NewEncoder(w).Encode(createKeyResponse{
			Key:       plaintext,
			ID:        apiKey.ID,
			Name:      apiKey.Name,
			Admin:     apiKey.Admin,
			CreatedAt: apiKey.CreatedAt,
		})
	}
}

// HandleList returns a handler for GET /v1/admin/keys.
func (h *KeyHandler) HandleList() http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		keys := h.store.ListKeys()
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"data": keys,
		})
	}
}

// HandleRevoke returns a handler for DELETE /v1/admin/keys/{id}.
func (h *KeyHandler) HandleRevoke() http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if id == "" {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusBadRequest)
			json.NewEncoder(w).Encode(map[string]string{"error": "missing key id"})
			return
		}

		if !h.store.RevokeKey(id) {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusNotFound)
			json.NewEncoder(w).Encode(map[string]string{"error": "key not found"})
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]string{"status": "revoked"})
	}
}
