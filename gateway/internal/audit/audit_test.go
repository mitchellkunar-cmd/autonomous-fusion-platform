package audit

import (
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

func testLogger(bufSize int) *Logger {
	return NewLogger(slog.New(slog.NewJSONHandler(io.Discard, nil)), bufSize)
}

func sampleEntry(id string) Entry {
	return Entry{
		RequestID:          id,
		Timestamp:          time.Now(),
		SessionID:          "sess-" + id,
		SourceIP:           "10.0.0.1",
		UserIdentifier:     "user1",
		OriginalPromptHash: "abc123hash",
		SanitizedPrompt:    "sanitized content",
		ResponseSummary:    "response text",
		MaskingActions:     []MaskingAction{{Category: "ssn", Count: 1}},
		TokensInput:        100,
		TokensOutput:       200,
		LatencyMs:          42,
		StatusCode:         200,
		PolicyResult:       "skipped",
	}
}

// ---------------------------------------------------------------------------
// Ring buffer: store and retrieve
// ---------------------------------------------------------------------------

func TestRingBuffer_StoreAndGet(t *testing.T) {
	l := testLogger(100)
	e := sampleEntry("req-001")
	l.Log(e)

	got, ok := l.GetEntry("req-001")
	if !ok {
		t.Fatal("expected to find entry req-001")
	}
	if got.SessionID != "sess-req-001" {
		t.Errorf("expected session_id sess-req-001, got %q", got.SessionID)
	}
	if got.SourceIP != "10.0.0.1" {
		t.Errorf("expected source_ip 10.0.0.1, got %q", got.SourceIP)
	}
	if got.PolicyResult != "skipped" {
		t.Errorf("expected policy_result skipped, got %q", got.PolicyResult)
	}
}

func TestRingBuffer_AutoAssignsRequestID(t *testing.T) {
	l := testLogger(100)
	e := Entry{
		SessionID:  "sess-auto",
		StatusCode: 200,
	}
	l.Log(e)

	entries, total := l.ListEntries(1, 10)
	if total != 1 {
		t.Fatalf("expected 1 entry, got %d", total)
	}
	if entries[0].RequestID == "" {
		t.Error("expected auto-assigned request_id")
	}
}

// ---------------------------------------------------------------------------
// Ring buffer: eviction when full
// ---------------------------------------------------------------------------

func TestRingBuffer_Eviction(t *testing.T) {
	bufSize := 5
	l := testLogger(bufSize)

	// Fill the buffer and overflow by 2
	for i := 0; i < 7; i++ {
		l.Log(sampleEntry("req-" + string(rune('A'+i))))
	}

	// Buffer should hold exactly 5 entries
	if l.Buffer().Count() != bufSize {
		t.Errorf("expected %d entries, got %d", bufSize, l.Buffer().Count())
	}

	// First two should be evicted
	if _, ok := l.GetEntry("req-A"); ok {
		t.Error("req-A should have been evicted")
	}
	if _, ok := l.GetEntry("req-B"); ok {
		t.Error("req-B should have been evicted")
	}

	// Last five should exist
	for _, id := range []string{"req-C", "req-D", "req-E", "req-F", "req-G"} {
		if _, ok := l.GetEntry(id); !ok {
			t.Errorf("%s should exist in buffer", id)
		}
	}
}

// ---------------------------------------------------------------------------
// Ring buffer: list returns newest first
// ---------------------------------------------------------------------------

func TestRingBuffer_ListNewestFirst(t *testing.T) {
	l := testLogger(100)
	l.Log(sampleEntry("first"))
	l.Log(sampleEntry("second"))
	l.Log(sampleEntry("third"))

	entries, total := l.ListEntries(1, 10)
	if total != 3 {
		t.Fatalf("expected 3 total, got %d", total)
	}
	if entries[0].RequestID != "third" {
		t.Errorf("expected newest first, got %q", entries[0].RequestID)
	}
	if entries[2].RequestID != "first" {
		t.Errorf("expected oldest last, got %q", entries[2].RequestID)
	}
}

// ---------------------------------------------------------------------------
// Pagination
// ---------------------------------------------------------------------------

func TestRingBuffer_Pagination(t *testing.T) {
	l := testLogger(100)
	for i := 0; i < 12; i++ {
		l.Log(sampleEntry("req-" + string(rune('A'+i))))
	}

	// Page 1, 5 per page
	entries, total := l.ListEntries(1, 5)
	if total != 12 {
		t.Fatalf("expected 12 total, got %d", total)
	}
	if len(entries) != 5 {
		t.Errorf("expected 5 entries on page 1, got %d", len(entries))
	}

	// Page 3, 5 per page — should have 2 entries
	entries, _ = l.ListEntries(3, 5)
	if len(entries) != 2 {
		t.Errorf("expected 2 entries on page 3, got %d", len(entries))
	}

	// Page beyond range — empty
	entries, _ = l.ListEntries(10, 5)
	if len(entries) != 0 {
		t.Errorf("expected 0 entries on page 10, got %d", len(entries))
	}
}

func TestRingBuffer_EmptyList(t *testing.T) {
	l := testLogger(100)
	entries, total := l.ListEntries(1, 10)
	if total != 0 || entries != nil {
		t.Errorf("expected empty list, got %d entries, total %d", len(entries), total)
	}
}

// ---------------------------------------------------------------------------
// Get: not found
// ---------------------------------------------------------------------------

func TestRingBuffer_GetNotFound(t *testing.T) {
	l := testLogger(100)
	_, ok := l.GetEntry("nonexistent")
	if ok {
		t.Error("expected not found for nonexistent entry")
	}
}

// ---------------------------------------------------------------------------
// Entry field validation
// ---------------------------------------------------------------------------

func TestEntry_AllFieldsPresent(t *testing.T) {
	e := sampleEntry("req-full")
	e.OriginalPromptHash = "sha256abcdef"
	e.SanitizedPrompt = "Write a formula for [MASKED:ssn:TK_abc]"
	e.ResponseSummary = "Here is a Fast Formula..."
	e.MaskingActions = []MaskingAction{
		{Category: "ssn", Count: 2},
		{Category: "email", Count: 1},
	}
	e.TokensInput = 150
	e.TokensOutput = 300

	data, err := json.Marshal(e)
	if err != nil {
		t.Fatalf("failed to marshal entry: %v", err)
	}

	var parsed map[string]interface{}
	json.Unmarshal(data, &parsed)

	requiredFields := []string{
		"request_id", "timestamp", "session_id", "source_ip",
		"user_identifier", "original_prompt_hash", "sanitized_prompt",
		"response_summary", "masking_actions", "tokens_input",
		"tokens_output", "latency_ms", "status_code", "policy_result",
	}
	for _, f := range requiredFields {
		if _, ok := parsed[f]; !ok {
			t.Errorf("missing field %q in JSON output", f)
		}
	}
}

func TestEntry_MaskingActionsStructure(t *testing.T) {
	e := sampleEntry("req-actions")
	e.MaskingActions = []MaskingAction{
		{Category: "ssn", Count: 3},
		{Category: "oracle_object_id", Count: 1},
	}

	data, _ := json.Marshal(e)
	var parsed struct {
		MaskingActions []MaskingAction `json:"masking_actions"`
	}
	json.Unmarshal(data, &parsed)

	if len(parsed.MaskingActions) != 2 {
		t.Fatalf("expected 2 masking actions, got %d", len(parsed.MaskingActions))
	}
	if parsed.MaskingActions[0].Category != "ssn" || parsed.MaskingActions[0].Count != 3 {
		t.Errorf("unexpected first action: %+v", parsed.MaskingActions[0])
	}
}

// ---------------------------------------------------------------------------
// Thread safety
// ---------------------------------------------------------------------------

func TestRingBuffer_ConcurrentAccess(t *testing.T) {
	l := testLogger(100)
	var wg sync.WaitGroup

	// Concurrent writers
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func(n int) {
			defer wg.Done()
			l.Log(sampleEntry("concurrent-" + string(rune('A'+n%26))))
		}(i)
	}

	// Concurrent readers
	for i := 0; i < 20; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			l.ListEntries(1, 10)
			l.GetEntry("concurrent-A")
		}()
	}

	wg.Wait()

	// Should not panic; count should be reasonable
	count := l.Buffer().Count()
	if count == 0 || count > 100 {
		t.Errorf("unexpected count after concurrent access: %d", count)
	}
}

// ---------------------------------------------------------------------------
// HTTP handler: GET /v1/audit (list)
// ---------------------------------------------------------------------------

func TestHandleList_DefaultPagination(t *testing.T) {
	l := testLogger(100)
	for i := 0; i < 3; i++ {
		l.Log(sampleEntry("list-" + string(rune('A'+i))))
	}

	req := httptest.NewRequest(http.MethodGet, "/v1/audit", nil)
	w := httptest.NewRecorder()
	l.HandleList()(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}

	var resp paginatedResponse
	json.Unmarshal(w.Body.Bytes(), &resp)

	if resp.Total != 3 {
		t.Errorf("expected total 3, got %d", resp.Total)
	}
	if resp.Page != 1 {
		t.Errorf("expected page 1, got %d", resp.Page)
	}
	if resp.PerPage != 50 {
		t.Errorf("expected per_page 50, got %d", resp.PerPage)
	}
	if len(resp.Data) != 3 {
		t.Errorf("expected 3 entries, got %d", len(resp.Data))
	}
}

func TestHandleList_CustomPagination(t *testing.T) {
	l := testLogger(100)
	for i := 0; i < 10; i++ {
		l.Log(sampleEntry("page-" + string(rune('A'+i))))
	}

	req := httptest.NewRequest(http.MethodGet, "/v1/audit?page=2&per_page=3", nil)
	w := httptest.NewRecorder()
	l.HandleList()(w, req)

	var resp paginatedResponse
	json.Unmarshal(w.Body.Bytes(), &resp)

	if resp.Page != 2 {
		t.Errorf("expected page 2, got %d", resp.Page)
	}
	if resp.PerPage != 3 {
		t.Errorf("expected per_page 3, got %d", resp.PerPage)
	}
	if len(resp.Data) != 3 {
		t.Errorf("expected 3 entries on page 2, got %d", len(resp.Data))
	}
	if resp.TotalPages != 4 {
		t.Errorf("expected 4 total pages, got %d", resp.TotalPages)
	}
}

func TestHandleList_EmptyBuffer(t *testing.T) {
	l := testLogger(100)

	req := httptest.NewRequest(http.MethodGet, "/v1/audit", nil)
	w := httptest.NewRecorder()
	l.HandleList()(w, req)

	var resp paginatedResponse
	json.Unmarshal(w.Body.Bytes(), &resp)

	if resp.Total != 0 {
		t.Errorf("expected total 0, got %d", resp.Total)
	}
	if len(resp.Data) != 0 {
		t.Errorf("expected empty data array, got %d entries", len(resp.Data))
	}
}

// ---------------------------------------------------------------------------
// HTTP handler: GET /v1/audit/{id} (single record)
// ---------------------------------------------------------------------------

func TestHandleGet_Found(t *testing.T) {
	l := testLogger(100)
	l.Log(sampleEntry("get-001"))

	req := httptest.NewRequest(http.MethodGet, "/v1/audit/get-001", nil)
	w := httptest.NewRecorder()
	l.HandleGet()(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", w.Code)
	}

	var entry Entry
	json.Unmarshal(w.Body.Bytes(), &entry)
	if entry.RequestID != "get-001" {
		t.Errorf("expected request_id get-001, got %q", entry.RequestID)
	}
}

func TestHandleGet_NotFound(t *testing.T) {
	l := testLogger(100)

	req := httptest.NewRequest(http.MethodGet, "/v1/audit/nonexistent", nil)
	w := httptest.NewRecorder()
	l.HandleGet()(w, req)

	if w.Code != http.StatusNotFound {
		t.Errorf("expected 404, got %d", w.Code)
	}
}

func TestHandleGet_MissingID(t *testing.T) {
	l := testLogger(100)

	req := httptest.NewRequest(http.MethodGet, "/v1/audit/", nil)
	w := httptest.NewRecorder()
	l.HandleGet()(w, req)

	if w.Code != http.StatusBadRequest {
		t.Errorf("expected 400, got %d", w.Code)
	}
}

// ---------------------------------------------------------------------------
// Default buffer size
// ---------------------------------------------------------------------------

func TestNewLogger_DefaultBufferSize(t *testing.T) {
	l := NewLogger(slog.New(slog.NewJSONHandler(io.Discard, nil)), 0)
	if l.Buffer().cap != defaultBufferSize {
		t.Errorf("expected default buffer size %d, got %d", defaultBufferSize, l.Buffer().cap)
	}
}
