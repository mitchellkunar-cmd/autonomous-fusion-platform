package proxy

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"

	"github.com/autonomous-fusion/gateway/internal/auth"
	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

// handleStreamResponse processes an SSE streaming response from Anthropic,
// remapping tokens in each content_block_delta event and flushing immediately.
func (p *Proxy) handleStreamResponse(
	w http.ResponseWriter,
	r *http.Request,
	resp *http.Response,
	start time.Time,
	session *tokenmap.Session,
	tm *tokenmap.TokenMap,
	promptHash, sanitizedPrompt string,
	maskedTypes map[string]int,
	policyResult string,
) {
	flusher, ok := w.(http.Flusher)
	if !ok {
		p.logger.Error("response writer does not support flushing")
		writeError(w, http.StatusInternalServerError, "api_error", "streaming not supported")
		return
	}

	// If upstream returned an error, read body and return as JSON error (not SSE)
	if resp.StatusCode >= 400 {
		body, _ := io.ReadAll(resp.Body)
		latency := time.Since(start)
		p.logAudit(r, session.ID, promptHash, sanitizedPrompt, "", maskedTypes, 0, 0, latency, resp.StatusCode, policyResult)
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(resp.StatusCode)
		w.Write(body)
		return
	}

	// Set SSE headers
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.WriteHeader(http.StatusOK)

	// Accumulators for audit
	var textAccum strings.Builder
	inputTokens := 0
	outputTokens := 0

	// Scan upstream body line-by-line
	scanner := bufio.NewScanner(resp.Body)
	scanner.Buffer(make([]byte, 0, 1024*1024), 1024*1024) // 1MB buffer

	var currentEventType string
	var currentData strings.Builder
	clientGone := false

	for scanner.Scan() {
		line := scanner.Text()

		// Check for client disconnect
		select {
		case <-r.Context().Done():
			clientGone = true
			p.logger.Warn("client disconnected during stream", "session_id", session.ID)
			goto done
		default:
		}

		if strings.HasPrefix(line, "event: ") {
			currentEventType = strings.TrimPrefix(line, "event: ")
			continue
		}

		if strings.HasPrefix(line, "data: ") {
			currentData.WriteString(strings.TrimPrefix(line, "data: "))
			continue
		}

		// Empty line = event boundary
		if line == "" && currentData.Len() > 0 {
			data := currentData.String()
			currentData.Reset()

			// Process the event: remap tokens in text deltas, extract usage
			processedData, deltaText, inTok, outTok := p.processSSEEvent(currentEventType, data, tm)
			if deltaText != "" {
				textAccum.WriteString(deltaText)
			}
			inputTokens += inTok
			outputTokens += outTok

			// Write event to client
			if currentEventType != "" {
				fmt.Fprintf(w, "event: %s\n", currentEventType)
			}
			fmt.Fprintf(w, "data: %s\n\n", processedData)
			flusher.Flush()

			currentEventType = ""
		}
	}

done:
	latency := time.Since(start)

	// Build response summary from accumulated text
	summary := textAccum.String()
	if len(summary) > 200 {
		summary = summary[:200]
	}

	statusCode := http.StatusOK
	if clientGone {
		statusCode = 499 // nginx-style client closed request
	}

	p.logAudit(r, session.ID, promptHash, sanitizedPrompt, summary, maskedTypes, inputTokens, outputTokens, latency, statusCode, policyResult)

	p.logger.Info("stream completed",
		"session_id", session.ID,
		"input_tokens", inputTokens,
		"output_tokens", outputTokens,
		"latency_ms", latency.Milliseconds(),
		"client_disconnected", clientGone,
	)

	// Track per-key usage
	if p.keyStore != nil {
		if user := auth.UserFromContext(r.Context()); user != nil && user.KeyID != "" {
			p.keyStore.IncrementUsage(user.KeyID, int64(inputTokens+outputTokens))
		}
	}
}

// processSSEEvent handles a single SSE event, remapping tokens in text deltas
// and extracting usage information. Returns the (possibly modified) data string,
// any delta text (for audit accumulation), and token counts.
func (p *Proxy) processSSEEvent(eventType, data string, tm *tokenmap.TokenMap) (processedData string, deltaText string, inputTokens int, outputTokens int) {
	switch eventType {
	case "message_start":
		// Extract input_tokens from message.usage
		var evt struct {
			Message struct {
				Usage struct {
					InputTokens int `json:"input_tokens"`
				} `json:"usage"`
			} `json:"message"`
		}
		if json.Unmarshal([]byte(data), &evt) == nil {
			inputTokens = evt.Message.Usage.InputTokens
		}
		return data, "", inputTokens, 0

	case "content_block_delta":
		// Parse with overlay to preserve unknown fields
		var overlay map[string]json.RawMessage
		if err := json.Unmarshal([]byte(data), &overlay); err != nil {
			return data, "", 0, 0
		}

		deltaRaw, ok := overlay["delta"]
		if !ok {
			return data, "", 0, 0
		}

		var delta map[string]json.RawMessage
		if err := json.Unmarshal(deltaRaw, &delta); err != nil {
			return data, "", 0, 0
		}

		// Check delta type
		var deltaType string
		if typeRaw, ok := delta["type"]; ok {
			json.Unmarshal(typeRaw, &deltaType)
		}

		if deltaType != "text_delta" {
			return data, "", 0, 0
		}

		// Extract and remap text
		var text string
		if textRaw, ok := delta["text"]; ok {
			if err := json.Unmarshal(textRaw, &text); err != nil {
				return data, "", 0, 0
			}
		}

		restored := tm.RestoreAll(text)

		// Re-marshal the delta with restored text
		restoredJSON, err := json.Marshal(restored)
		if err != nil {
			return data, text, 0, 0
		}
		delta["text"] = restoredJSON

		deltaJSON, err := json.Marshal(delta)
		if err != nil {
			return data, restored, 0, 0
		}
		overlay["delta"] = deltaJSON

		out, err := json.Marshal(overlay)
		if err != nil {
			return data, restored, 0, 0
		}
		return string(out), restored, 0, 0

	case "message_delta":
		// Extract output_tokens from usage
		var evt struct {
			Usage struct {
				OutputTokens int `json:"output_tokens"`
			} `json:"usage"`
		}
		if json.Unmarshal([]byte(data), &evt) == nil {
			outputTokens = evt.Usage.OutputTokens
		}
		return data, "", 0, outputTokens

	default:
		// content_block_start, content_block_stop, message_stop, ping: pass through
		return data, "", 0, 0
	}
}
