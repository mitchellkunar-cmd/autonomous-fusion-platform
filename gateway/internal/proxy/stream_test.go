package proxy

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/alicebob/miniredis/v2"
	"github.com/redis/go-redis/v9"

	"github.com/autonomous-fusion/gateway/internal/audit"
	"github.com/autonomous-fusion/gateway/internal/sanitizer"
	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

// sseEvent represents a parsed SSE event from the response stream.
type sseEvent struct {
	Type string
	Data string
}

// mockSSEHandler returns an HTTP handler that emits a full Anthropic SSE event
// sequence with the given text deltas.
func mockSSEHandler(textDeltas []string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		flusher, ok := w.(http.Flusher)
		if !ok {
			http.Error(w, "no flusher", 500)
			return
		}

		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-cache")
		w.WriteHeader(200)

		// message_start
		fmt.Fprintf(w, "event: message_start\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_start\",\"message\":{\"id\":\"msg_test\",\"type\":\"message\",\"role\":\"assistant\",\"model\":\"claude-sonnet-4-20250514\",\"usage\":{\"input_tokens\":25}}}\n\n")
		flusher.Flush()

		// content_block_start
		fmt.Fprintf(w, "event: content_block_start\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_start\",\"index\":0,\"content_block\":{\"type\":\"text\",\"text\":\"\"}}\n\n")
		flusher.Flush()

		// ping
		fmt.Fprintf(w, "event: ping\n")
		fmt.Fprintf(w, "data: {\"type\":\"ping\"}\n\n")
		flusher.Flush()

		// content_block_delta for each text delta
		for _, text := range textDeltas {
			textJSON, _ := json.Marshal(text)
			fmt.Fprintf(w, "event: content_block_delta\n")
			fmt.Fprintf(w, "data: {\"type\":\"content_block_delta\",\"index\":0,\"delta\":{\"type\":\"text_delta\",\"text\":%s}}\n\n", textJSON)
			flusher.Flush()
		}

		// content_block_stop
		fmt.Fprintf(w, "event: content_block_stop\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_stop\",\"index\":0}\n\n")
		flusher.Flush()

		// message_delta
		fmt.Fprintf(w, "event: message_delta\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_delta\",\"delta\":{\"stop_reason\":\"end_turn\"},\"usage\":{\"output_tokens\":15}}\n\n")
		flusher.Flush()

		// message_stop
		fmt.Fprintf(w, "event: message_stop\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_stop\"}\n\n")
		flusher.Flush()
	}
}

// parseSSEEvents reads SSE events from a response body.
func parseSSEEvents(t *testing.T, body io.Reader) []sseEvent {
	t.Helper()
	var events []sseEvent
	scanner := bufio.NewScanner(body)
	var currentType string
	var currentData strings.Builder

	for scanner.Scan() {
		line := scanner.Text()

		if strings.HasPrefix(line, "event: ") {
			currentType = strings.TrimPrefix(line, "event: ")
			continue
		}
		if strings.HasPrefix(line, "data: ") {
			currentData.WriteString(strings.TrimPrefix(line, "data: "))
			continue
		}
		if line == "" && currentData.Len() > 0 {
			events = append(events, sseEvent{Type: currentType, Data: currentData.String()})
			currentType = ""
			currentData.Reset()
		}
	}
	return events
}

// setupStreamTestProxy creates a proxy and wraps it in an httptest.NewServer
// (required for http.Flusher support in streaming tests).
func setupStreamTestProxy(t *testing.T, upstream http.HandlerFunc) (*httptest.Server, *Proxy, *audit.Logger) {
	t.Helper()

	mock := httptest.NewServer(upstream)
	t.Cleanup(mock.Close)

	mr := miniredis.RunT(t)
	redisClient := redis.NewClient(&redis.Options{Addr: mr.Addr()})
	store := tokenmap.NewSessionStore(redisClient, 30*time.Minute)

	logger := slog.New(slog.NewJSONHandler(io.Discard, nil))
	san := sanitizer.New(logger)
	auditor := audit.NewLogger(logger, 100)

	p, err := New(mock.URL, "test-api-key", san, store, nil, nil, auditor, logger)
	if err != nil {
		t.Fatalf("failed to create proxy: %v", err)
	}

	proxyServer := httptest.NewServer(p)
	t.Cleanup(proxyServer.Close)

	return proxyServer, p, auditor
}

// ---------------------------------------------------------------------------
// Test 1: Tokens remapped in streaming deltas
// ---------------------------------------------------------------------------

func TestStream_TokensRemapped(t *testing.T) {
	// The mock will read the sanitized request, extract the token,
	// and echo it back in a text delta so we can verify remapping.
	upstream := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		var reqMap map[string]json.RawMessage
		json.Unmarshal(body, &reqMap)
		var msgs []map[string]json.RawMessage
		json.Unmarshal(reqMap["messages"], &msgs)
		var content string
		json.Unmarshal(msgs[0]["content"], &content)

		// Echo the sanitized content (contains [MASKED:ssn:TK_xxx]) as a text delta
		flusher := w.(http.Flusher)
		w.Header().Set("Content-Type", "text/event-stream")
		w.WriteHeader(200)

		fmt.Fprintf(w, "event: message_start\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_start\",\"message\":{\"id\":\"msg_test\",\"type\":\"message\",\"role\":\"assistant\",\"model\":\"claude-sonnet-4-20250514\",\"usage\":{\"input_tokens\":10}}}\n\n")
		flusher.Flush()

		fmt.Fprintf(w, "event: content_block_start\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_start\",\"index\":0,\"content_block\":{\"type\":\"text\",\"text\":\"\"}}\n\n")
		flusher.Flush()

		echoText := "Your SSN is " + content
		textJSON, _ := json.Marshal(echoText)
		fmt.Fprintf(w, "event: content_block_delta\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_delta\",\"index\":0,\"delta\":{\"type\":\"text_delta\",\"text\":%s}}\n\n", textJSON)
		flusher.Flush()

		fmt.Fprintf(w, "event: content_block_stop\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_stop\",\"index\":0}\n\n")
		flusher.Flush()

		fmt.Fprintf(w, "event: message_delta\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_delta\",\"delta\":{\"stop_reason\":\"end_turn\"},\"usage\":{\"output_tokens\":5}}\n\n")
		flusher.Flush()

		fmt.Fprintf(w, "event: message_stop\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_stop\"}\n\n")
		flusher.Flush()
	})

	proxyServer, _, _ := setupStreamTestProxy(t, upstream)

	reqBody := `{
		"model": "claude-sonnet-4-20250514",
		"max_tokens": 1024,
		"stream": true,
		"messages": [
			{"role": "user", "content": "My SSN is 123-45-6789"}
		]
	}`

	resp, err := http.Post(proxyServer.URL+"/v1/messages", "application/json", strings.NewReader(reqBody))
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		body, _ := io.ReadAll(resp.Body)
		t.Fatalf("expected 200, got %d: %s", resp.StatusCode, body)
	}

	if ct := resp.Header.Get("Content-Type"); ct != "text/event-stream" {
		t.Errorf("expected text/event-stream, got %q", ct)
	}

	events := parseSSEEvents(t, resp.Body)

	// Find the content_block_delta event
	found := false
	for _, evt := range events {
		if evt.Type != "content_block_delta" {
			continue
		}
		found = true
		// The delta text should contain the original SSN restored from the token
		if !strings.Contains(evt.Data, "123-45-6789") {
			t.Errorf("expected original SSN in delta, got %s", evt.Data)
		}
		if strings.Contains(evt.Data, "TK_") {
			t.Errorf("raw token should not appear in delta, got %s", evt.Data)
		}
	}
	if !found {
		t.Error("no content_block_delta event found")
	}
}

// ---------------------------------------------------------------------------
// Test 2: Clean prompt streams correctly
// ---------------------------------------------------------------------------

func TestStream_CleanPrompt(t *testing.T) {
	proxyServer, _, _ := setupStreamTestProxy(t, mockSSEHandler([]string{"Hello ", "world!"}))

	reqBody := `{
		"model": "claude-sonnet-4-20250514",
		"max_tokens": 1024,
		"stream": true,
		"messages": [
			{"role": "user", "content": "Say hello"}
		]
	}`

	resp, err := http.Post(proxyServer.URL+"/v1/messages", "application/json", strings.NewReader(reqBody))
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		body, _ := io.ReadAll(resp.Body)
		t.Fatalf("expected 200, got %d: %s", resp.StatusCode, body)
	}

	events := parseSSEEvents(t, resp.Body)

	// Verify event sequence
	expectedTypes := []string{"message_start", "content_block_start", "ping", "content_block_delta", "content_block_delta", "content_block_stop", "message_delta", "message_stop"}
	if len(events) != len(expectedTypes) {
		t.Fatalf("expected %d events, got %d: %+v", len(expectedTypes), len(events), events)
	}
	for i, expected := range expectedTypes {
		if events[i].Type != expected {
			t.Errorf("event[%d]: expected type %q, got %q", i, expected, events[i].Type)
		}
	}

	// Verify text deltas
	deltaTexts := []string{}
	for _, evt := range events {
		if evt.Type == "content_block_delta" {
			var d struct {
				Delta struct {
					Text string `json:"text"`
				} `json:"delta"`
			}
			json.Unmarshal([]byte(evt.Data), &d)
			deltaTexts = append(deltaTexts, d.Delta.Text)
		}
	}

	if len(deltaTexts) != 2 || deltaTexts[0] != "Hello " || deltaTexts[1] != "world!" {
		t.Errorf("unexpected delta texts: %v", deltaTexts)
	}
}

// ---------------------------------------------------------------------------
// Test 3: Audit capture after stream completes
// ---------------------------------------------------------------------------

func TestStream_AuditCapture(t *testing.T) {
	proxyServer, _, auditor := setupStreamTestProxy(t, mockSSEHandler([]string{"The answer ", "is 42."}))

	reqBody := `{
		"model": "claude-sonnet-4-20250514",
		"max_tokens": 1024,
		"stream": true,
		"messages": [
			{"role": "user", "content": "What is the meaning of life?"}
		]
	}`

	resp, err := http.Post(proxyServer.URL+"/v1/messages", "application/json", strings.NewReader(reqBody))
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	// Consume the full body to ensure stream completes
	io.ReadAll(resp.Body)
	resp.Body.Close()

	// Check audit entries
	entries, _ := auditor.ListEntries(1, 10)
	if len(entries) == 0 {
		t.Fatal("expected at least one audit entry")
	}

	entry := entries[0]
	if entry.ResponseSummary != "The answer is 42." {
		t.Errorf("expected response summary 'The answer is 42.', got %q", entry.ResponseSummary)
	}
	if entry.TokensInput != 25 {
		t.Errorf("expected 25 input tokens, got %d", entry.TokensInput)
	}
	if entry.TokensOutput != 15 {
		t.Errorf("expected 15 output tokens, got %d", entry.TokensOutput)
	}
	if entry.StatusCode != 200 {
		t.Errorf("expected status 200, got %d", entry.StatusCode)
	}
}

// ---------------------------------------------------------------------------
// Test 4: Upstream error returned as JSON (not SSE)
// ---------------------------------------------------------------------------

func TestStream_UpstreamError(t *testing.T) {
	upstream := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(400)
		w.Write([]byte(`{"type":"error","error":{"type":"invalid_request_error","message":"max_tokens required"}}`))
	})

	proxyServer, _, _ := setupStreamTestProxy(t, upstream)

	reqBody := `{
		"model": "claude-sonnet-4-20250514",
		"stream": true,
		"messages": [
			{"role": "user", "content": "Hello"}
		]
	}`

	resp, err := http.Post(proxyServer.URL+"/v1/messages", "application/json", strings.NewReader(reqBody))
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 400 {
		t.Errorf("expected 400, got %d", resp.StatusCode)
	}

	// Should be JSON, not SSE
	if ct := resp.Header.Get("Content-Type"); !strings.Contains(ct, "application/json") {
		t.Errorf("expected application/json content-type for error, got %q", ct)
	}

	body, _ := io.ReadAll(resp.Body)
	var errResp map[string]interface{}
	if err := json.Unmarshal(body, &errResp); err != nil {
		t.Fatalf("expected JSON error body, got: %s", body)
	}
	if errResp["type"] != "error" {
		t.Errorf("expected error type, got %v", errResp)
	}
}

// ---------------------------------------------------------------------------
// Test 5: Client disconnect mid-stream
// ---------------------------------------------------------------------------

func TestStream_ClientDisconnect(t *testing.T) {
	// This handler delays between events so the client can disconnect mid-stream
	upstream := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		flusher := w.(http.Flusher)
		w.Header().Set("Content-Type", "text/event-stream")
		w.WriteHeader(200)

		fmt.Fprintf(w, "event: message_start\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_start\",\"message\":{\"id\":\"msg_test\",\"type\":\"message\",\"role\":\"assistant\",\"model\":\"claude-sonnet-4-20250514\",\"usage\":{\"input_tokens\":10}}}\n\n")
		flusher.Flush()

		fmt.Fprintf(w, "event: content_block_start\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_start\",\"index\":0,\"content_block\":{\"type\":\"text\",\"text\":\"\"}}\n\n")
		flusher.Flush()

		// First delta succeeds
		fmt.Fprintf(w, "event: content_block_delta\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_delta\",\"index\":0,\"delta\":{\"type\":\"text_delta\",\"text\":\"first\"}}\n\n")
		flusher.Flush()

		// Delay to allow client cancel
		time.Sleep(200 * time.Millisecond)

		// Try to send more (client may be gone)
		fmt.Fprintf(w, "event: content_block_delta\n")
		fmt.Fprintf(w, "data: {\"type\":\"content_block_delta\",\"index\":0,\"delta\":{\"type\":\"text_delta\",\"text\":\"second\"}}\n\n")
		flusher.Flush()

		fmt.Fprintf(w, "event: message_stop\n")
		fmt.Fprintf(w, "data: {\"type\":\"message_stop\"}\n\n")
		flusher.Flush()
	})

	proxyServer, _, auditor := setupStreamTestProxy(t, upstream)

	ctx, cancel := context.WithCancel(context.Background())
	req, _ := http.NewRequestWithContext(ctx, "POST", proxyServer.URL+"/v1/messages", strings.NewReader(`{
		"model": "claude-sonnet-4-20250514",
		"max_tokens": 1024,
		"stream": true,
		"messages": [{"role": "user", "content": "Hello"}]
	}`))
	req.Header.Set("Content-Type", "application/json")

	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}

	// Read first few bytes to confirm stream started
	buf := make([]byte, 256)
	_, err = resp.Body.Read(buf)
	if err != nil {
		t.Fatalf("failed to read initial data: %v", err)
	}

	// Cancel the context to simulate client disconnect
	cancel()
	resp.Body.Close()

	// Wait a moment for the proxy to process the disconnect
	time.Sleep(500 * time.Millisecond)

	// Verify no panic occurred — if we got here, the test passed
	// Also check that an audit entry was still logged
	entries, _ := auditor.ListEntries(1, 10)
	if len(entries) == 0 {
		t.Error("expected audit entry even on client disconnect")
	}
}

// ---------------------------------------------------------------------------
// Test 6: Non-stream request unchanged (stream:false)
// ---------------------------------------------------------------------------

func TestStream_NonStreamUnchanged(t *testing.T) {
	upstream := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(200)
		w.Write([]byte(anthropicResponse("GL journals are posted monthly.")))
	})

	proxyServer, _, _ := setupStreamTestProxy(t, upstream)

	reqBody := `{
		"model": "claude-sonnet-4-20250514",
		"max_tokens": 1024,
		"stream": false,
		"messages": [
			{"role": "user", "content": "How do I post a GL journal?"}
		]
	}`

	resp, err := http.Post(proxyServer.URL+"/v1/messages", "application/json", strings.NewReader(reqBody))
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		body, _ := io.ReadAll(resp.Body)
		t.Fatalf("expected 200, got %d: %s", resp.StatusCode, body)
	}

	// Should be JSON, not SSE
	if ct := resp.Header.Get("Content-Type"); !strings.Contains(ct, "application/json") {
		t.Errorf("expected application/json for non-stream, got %q", ct)
	}

	body, _ := io.ReadAll(resp.Body)
	var respMap map[string]interface{}
	if err := json.Unmarshal(body, &respMap); err != nil {
		t.Fatalf("expected valid JSON response, got: %s", body)
	}
	if respMap["type"] != "message" {
		t.Errorf("expected message type, got %v", respMap["type"])
	}
}
