package tokenmap

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/redis/go-redis/v9"
)

const defaultTTL = 30 * time.Minute

// Session represents a sanitization session with a unique ID and lifetime.
type Session struct {
	ID        string    `json:"id"`
	CreatedAt time.Time `json:"created_at"`
	TTL       time.Duration `json:"ttl"`
}

// NewSession creates a new session with a random UUID and the given TTL.
// If ttl is zero, defaultTTL (30 minutes) is used.
func NewSession(ttl time.Duration) *Session {
	if ttl == 0 {
		ttl = defaultTTL
	}
	return &Session{
		ID:        uuid.New().String(),
		CreatedAt: time.Now(),
		TTL:       ttl,
	}
}

// SessionStore manages session-scoped token mappings in Redis.
type SessionStore struct {
	client *redis.Client
	ttl    time.Duration
}

// NewSessionStore creates a SessionStore backed by the given Redis client.
// If ttl is zero, defaultTTL (30 minutes) is used for all sessions.
func NewSessionStore(client *redis.Client, ttl time.Duration) *SessionStore {
	if ttl == 0 {
		ttl = defaultTTL
	}
	return &SessionStore{
		client: client,
		ttl:    ttl,
	}
}

func redisKey(sessionID string) string {
	return "session:" + sessionID + ":mappings"
}

// StoreMapping serializes the mappings to JSON and stores them in Redis
// with the session's TTL as automatic expiry.
func (s *SessionStore) StoreMapping(ctx context.Context, sessionID string, mappings []Mapping) error {
	data, err := json.Marshal(mappings)
	if err != nil {
		return fmt.Errorf("marshal mappings: %w", err)
	}
	return s.client.Set(ctx, redisKey(sessionID), data, s.ttl).Err()
}

// GetMappings retrieves the mappings for a session from Redis.
// Returns nil, nil if the session does not exist (expired or deleted).
func (s *SessionStore) GetMappings(ctx context.Context, sessionID string) ([]Mapping, error) {
	data, err := s.client.Get(ctx, redisKey(sessionID)).Bytes()
	if err == redis.Nil {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("get mappings: %w", err)
	}

	var mappings []Mapping
	if err := json.Unmarshal(data, &mappings); err != nil {
		return nil, fmt.Errorf("unmarshal mappings: %w", err)
	}
	return mappings, nil
}

// Remap retrieves the mappings for a session and replaces all tokens in the
// response text with their original values. If the session does not exist,
// the original text is returned unchanged.
func (s *SessionStore) Remap(ctx context.Context, sessionID string, response string) (string, error) {
	mappings, err := s.GetMappings(ctx, sessionID)
	if err != nil {
		return "", err
	}
	if mappings == nil {
		return response, nil
	}

	result := response
	for _, m := range mappings {
		result = strings.ReplaceAll(result, m.Token, m.Original)
	}
	return result, nil
}

// DeleteSession immediately destroys the mappings for a session.
func (s *SessionStore) DeleteSession(ctx context.Context, sessionID string) error {
	return s.client.Del(ctx, redisKey(sessionID)).Err()
}
