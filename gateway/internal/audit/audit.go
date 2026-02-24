package audit

import (
	"encoding/json"
	"log/slog"
	"math"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/google/uuid"
)

const defaultBufferSize = 1000

// MaskingAction represents a single category of masked data and its count.
type MaskingAction struct {
	Category string `json:"category"`
	Count    int    `json:"count"`
}

// Entry represents a single audit record for a proxy request.
type Entry struct {
	RequestID          string          `json:"request_id"`
	Timestamp          time.Time       `json:"timestamp"`
	SessionID          string          `json:"session_id"`
	SourceIP           string          `json:"source_ip"`
	UserIdentifier     string          `json:"user_identifier"`
	OriginalPromptHash string          `json:"original_prompt_hash"`
	SanitizedPrompt    string          `json:"sanitized_prompt"`
	ResponseSummary    string          `json:"response_summary"`
	MaskingActions     []MaskingAction `json:"masking_actions"`
	TokensInput        int             `json:"tokens_input"`
	TokensOutput       int             `json:"tokens_output"`
	LatencyMs          int64           `json:"latency_ms"`
	StatusCode         int             `json:"status_code"`
	PolicyResult       string          `json:"policy_result"`
}

// RingBuffer is a thread-safe fixed-size circular buffer of audit entries.
type RingBuffer struct {
	mu      sync.RWMutex
	entries []Entry
	index   map[string]int // request_id -> position in entries
	head    int            // next write position
	count   int            // total entries stored (capped at capacity)
	cap     int
}

// NewRingBuffer creates a ring buffer with the given capacity.
func NewRingBuffer(capacity int) *RingBuffer {
	if capacity <= 0 {
		capacity = defaultBufferSize
	}
	return &RingBuffer{
		entries: make([]Entry, capacity),
		index:   make(map[string]int, capacity),
		cap:     capacity,
	}
}

// Add inserts an entry into the ring buffer. If full, the oldest entry is evicted.
func (rb *RingBuffer) Add(entry Entry) {
	rb.mu.Lock()
	defer rb.mu.Unlock()

	// Evict the entry being overwritten from the index
	if rb.count == rb.cap {
		delete(rb.index, rb.entries[rb.head].RequestID)
	}

	rb.entries[rb.head] = entry
	rb.index[entry.RequestID] = rb.head
	rb.head = (rb.head + 1) % rb.cap
	if rb.count < rb.cap {
		rb.count++
	}
}

// Get retrieves an entry by request ID. Returns the entry and true if found.
func (rb *RingBuffer) Get(requestID string) (Entry, bool) {
	rb.mu.RLock()
	defer rb.mu.RUnlock()

	pos, ok := rb.index[requestID]
	if !ok {
		return Entry{}, false
	}
	return rb.entries[pos], true
}

// List returns a page of entries in reverse chronological order (newest first).
// page is 1-based. Returns the entries and total count.
func (rb *RingBuffer) List(page, perPage int) ([]Entry, int) {
	rb.mu.RLock()
	defer rb.mu.RUnlock()

	if rb.count == 0 {
		return nil, 0
	}

	// Build a reverse-chronological slice
	all := make([]Entry, rb.count)
	for i := 0; i < rb.count; i++ {
		// head-1 is the most recently written, walk backwards
		pos := (rb.head - 1 - i + rb.cap) % rb.cap
		all[i] = rb.entries[pos]
	}

	total := rb.count
	start := (page - 1) * perPage
	if start >= total {
		return nil, total
	}
	end := start + perPage
	if end > total {
		end = total
	}
	return all[start:end], total
}

// Count returns the number of entries in the buffer.
func (rb *RingBuffer) Count() int {
	rb.mu.RLock()
	defer rb.mu.RUnlock()
	return rb.count
}

// Logger handles audit logging with an in-memory ring buffer and structured logging.
type Logger struct {
	logger *slog.Logger
	buffer *RingBuffer
}

// NewLogger creates a new audit Logger with a ring buffer of the given size.
// If bufferSize is 0, defaults to 1000.
func NewLogger(logger *slog.Logger, bufferSize int) *Logger {
	return &Logger{
		logger: logger,
		buffer: NewRingBuffer(bufferSize),
	}
}

// Log records an audit entry: assigns a request ID, stores in the ring buffer,
// and writes structured JSON to the slog logger.
func (l *Logger) Log(entry Entry) {
	if entry.RequestID == "" {
		entry.RequestID = uuid.New().String()
	}

	l.buffer.Add(entry)

	data, _ := json.Marshal(entry)
	l.logger.Info("audit", "entry", string(data))
}

// GetEntry retrieves a single audit entry by request ID.
func (l *Logger) GetEntry(requestID string) (Entry, bool) {
	return l.buffer.Get(requestID)
}

// ListEntries returns a page of entries (newest first) and the total count.
func (l *Logger) ListEntries(page, perPage int) ([]Entry, int) {
	return l.buffer.List(page, perPage)
}

// Buffer returns the underlying ring buffer (for testing).
func (l *Logger) Buffer() *RingBuffer {
	return l.buffer
}

// paginatedResponse is the JSON envelope for the audit list endpoint.
type paginatedResponse struct {
	Data       []Entry `json:"data"`
	Page       int     `json:"page"`
	PerPage    int     `json:"per_page"`
	Total      int     `json:"total"`
	TotalPages int     `json:"total_pages"`
}

// HandleList returns an http.HandlerFunc for GET /v1/audit with pagination.
func (l *Logger) HandleList() http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		page := 1
		perPage := 50

		if p := r.URL.Query().Get("page"); p != "" {
			if v, err := strconv.Atoi(p); err == nil && v > 0 {
				page = v
			}
		}
		if pp := r.URL.Query().Get("per_page"); pp != "" {
			if v, err := strconv.Atoi(pp); err == nil && v > 0 && v <= 100 {
				perPage = v
			}
		}

		entries, total := l.ListEntries(page, perPage)
		if entries == nil {
			entries = []Entry{}
		}

		totalPages := int(math.Ceil(float64(total) / float64(perPage)))

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(paginatedResponse{
			Data:       entries,
			Page:       page,
			PerPage:    perPage,
			Total:      total,
			TotalPages: totalPages,
		})
	}
}

// HandleGet returns an http.HandlerFunc for GET /v1/audit/{id}.
func (l *Logger) HandleGet() http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		// Extract ID from path: /v1/audit/{id}
		path := strings.TrimPrefix(r.URL.Path, "/v1/audit/")
		id := strings.TrimRight(path, "/")

		if id == "" {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusBadRequest)
			json.NewEncoder(w).Encode(map[string]string{"error": "missing request_id"})
			return
		}

		entry, ok := l.GetEntry(id)
		if !ok {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusNotFound)
			json.NewEncoder(w).Encode(map[string]string{"error": "audit record not found"})
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(entry)
	}
}
