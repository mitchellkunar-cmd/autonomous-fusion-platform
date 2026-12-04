package proxy

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/autonomous-fusion/gateway/internal/audit"
	"github.com/autonomous-fusion/gateway/internal/auth"
	"github.com/autonomous-fusion/gateway/internal/policy"
	"github.com/autonomous-fusion/gateway/internal/sanitizer"
	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

// Proxy is the reverse proxy core that forwards requests to the Anthropic API.
type Proxy struct {
	target       *url.URL
	apiKey       string
	sanitizer    *sanitizer.Sanitizer
	sessionStore *tokenmap.SessionStore // nil = in-memory only
	policyEngine *policy.Engine         // nil = skip policy evaluation
	keyStore     *auth.KeyStore         // nil = skip per-key usage tracking
	auditor      *audit.Logger
	logger       *slog.Logger
	client       *http.Client
	streamClient *http.Client // no timeout, for SSE streaming
}

// New creates a new Proxy instance. sessionStore, policyEngine, and keyStore may be nil.
func New(targetURL, apiKey string, san *sanitizer.Sanitizer, sessionStore *tokenmap.SessionStore, policyEngine *policy.Engine, keyStore *auth.KeyStore, auditor *audit.Logger, logger *slog.Logger) (*Proxy, error) {
	target, err := url.Parse(targetURL)
	if err != nil {
		return nil, err
	}

	return &Proxy{
		target:       target,
		apiKey:       apiKey,
		sanitizer:    san,
		sessionStore: sessionStore,
		policyEngine: policyEngine,
		keyStore:     keyStore,
		auditor:      auditor,
		logger:       logger,
		client: &http.Client{
			Timeout: 120 * time.Second,
		},
		streamClient: &http.Client{Transport: http.DefaultTransport},
	}, nil
}

// ServeHTTP handles incoming requests by parsing the Anthropic Messages API
// format, sanitizing content fields, forwarding to Anthropic, remapping
// tokens in the response, and returning the result.
func (p *Proxy) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	start := time.Now()

	// Route check: only POST /v1/messages
	if r.Method != http.MethodPost || r.URL.Path != "/v1/messages" {
		writeError(w, http.StatusMethodNotAllowed, "invalid_request_error", "only POST /v1/messages is supported")
		return
	}

	// Read request body
	body, err := io.ReadAll(r.Body)
	if err != nil {
		p.logger.Error("failed to read request body", "error", err)
		writeError(w, http.StatusBadRequest, "invalid_request_error", "failed to read request body")
		return
	}
	defer r.Body.Close()

	// Parse into overlay map (preserves all unknown fields)
	var reqMap map[string]json.RawMessage
	if err := json.Unmarshal(body, &reqMap); err != nil {
		writeError(w, http.StatusBadRequest, "invalid_request_error", "invalid JSON in request body")
		return
	}

	// Validate messages field exists
	if _, ok := reqMap["messages"]; !ok {
		writeError(w, http.StatusBadRequest, "invalid_request_error", "missing required field: messages")
		return
	}

	// Detect streaming mode
	var isStream bool
	if streamRaw, ok := reqMap["stream"]; ok {
		json.Unmarshal(streamRaw, &isStream)
	}

	// Create session and token map
	session := tokenmap.NewSession(30 * time.Minute)
	tm := tokenmap.New(30 * time.Minute)
	defer tm.Destroy()

	// Extract original content for hashing before sanitization
	originalContent := extractAllContent(reqMap)
	promptHash := sha256Hex(originalContent)

	var allMappings []tokenmap.Mapping
	totalMasked := 0
	maskedTypes := make(map[string]int)

	// Sanitize "system" field if present
	if sysRaw, ok := reqMap["system"]; ok {
		sanitized, mappings, count, types, err := p.sanitizeContent(sysRaw, tm)
		if err != nil {
			p.logger.Error("failed to sanitize system field", "error", err)
			writeError(w, http.StatusInternalServerError, "api_error", "failed to process request")
			return
		}
		reqMap["system"] = sanitized
		allMappings = append(allMappings, mappings...)
		totalMasked += count
		for k, v := range types {
			maskedTypes[k] += v
		}
	}

	// Sanitize messages
	var messages []json.RawMessage
	if err := json.Unmarshal(reqMap["messages"], &messages); err != nil {
		writeError(w, http.StatusBadRequest, "invalid_request_error", "invalid messages array")
		return
	}

	sanitizedMsgs, mappings, count, types, err := p.sanitizeMessages(messages, tm)
	if err != nil {
		p.logger.Error("failed to sanitize messages", "error", err)
		writeError(w, http.StatusInternalServerError, "api_error", "failed to process request")
		return
	}
	allMappings = append(allMappings, mappings...)
	totalMasked += count
	for k, v := range types {
		maskedTypes[k] += v
	}

	marshaledMsgs, err := json.Marshal(sanitizedMsgs)
	if err != nil {
		p.logger.Error("failed to marshal sanitized messages", "error", err)
		writeError(w, http.StatusInternalServerError, "api_error", "failed to process request")
		return
	}
	reqMap["messages"] = marshaledMsgs

	// Capture sanitized prompt text for audit
	sanitizedPrompt := extractAllContent(reqMap)

	// Policy evaluation (between sanitization and forwarding)
	policyResult := "skipped"
	if p.policyEngine != nil {
		// Build PII items from maskedTypes
		var piiItems []policy.PIIItem
		for cat, cnt := range maskedTypes {
			piiItems = append(piiItems, policy.PIIItem{Category: cat, Count: cnt})
		}

		// Extract user info from auth context
		userID := "anonymous"
		userRole := ""
		if user := auth.UserFromContext(r.Context()); user != nil {
			if user.ID != "" {
				userID = user.ID
			}
			userRole = user.Role
		}

		// Extract model from request
		var targetModel string
		if modelRaw, ok := reqMap["model"]; ok {
			json.Unmarshal(modelRaw, &targetModel)
		}

		policyInput := policy.Input{
			SanitizedPrompt: sanitizedPrompt,
			UserIdentifier:  userID,
			UserRole:        userRole,
			PIIDetected:     piiItems,
			TotalPIICount:   totalMasked,
			TargetModel:     targetModel,
		}

		decision, err := p.policyEngine.Evaluate(r.Context(), policyInput)
		if err != nil {
			p.logger.Error("policy evaluation failed", "error", err)
			// Fail open: log warning but continue
		} else if !decision.Allowed {
			policyResult = "blocked"
			latency := time.Since(start)
			p.logAudit(r, session.ID, promptHash, sanitizedPrompt, "", maskedTypes, 0, 0, latency, http.StatusForbidden, policyResult)
			p.logger.Warn("request blocked by policy",
				"session_id", session.ID,
				"policy", decision.DenyPolicy,
				"reasons", decision.Reasons,
			)
			writeError(w, http.StatusForbidden, "policy_error",
				fmt.Sprintf("request denied by policy %q: %s", decision.DenyPolicy, strings.Join(decision.Reasons, "; ")))
			return
		} else {
			if len(decision.Warnings) > 0 {
				policyResult = "passed_with_warnings"
				p.logger.Warn("policy warnings (sanitize-and-forward)",
					"session_id", session.ID,
					"warnings", decision.Warnings,
				)
			} else {
				policyResult = "passed"
			}
		}
	}

	// Store mappings in Redis if available
	if p.sessionStore != nil && len(allMappings) > 0 {
		if err := p.sessionStore.StoreMapping(r.Context(), session.ID, allMappings); err != nil {
			p.logger.Warn("failed to store session mappings in Redis, using in-memory fallback", "error", err)
		}
	}

	// Reconstruct request body
	sanitizedBody, err := json.Marshal(reqMap)
	if err != nil {
		p.logger.Error("failed to marshal sanitized request", "error", err)
		writeError(w, http.StatusInternalServerError, "api_error", "failed to process request")
		return
	}

	// Build upstream request
	upstreamURL := *p.target
	upstreamURL.Path = "/v1/messages"

	upstreamReq, err := http.NewRequestWithContext(r.Context(), http.MethodPost, upstreamURL.String(), bytes.NewReader(sanitizedBody))
	if err != nil {
		p.logger.Error("failed to create upstream request", "error", err)
		writeError(w, http.StatusInternalServerError, "api_error", "internal error")
		return
	}

	// Set required headers
	upstreamReq.Header.Set("Content-Type", "application/json")
	upstreamReq.Header.Set("x-api-key", p.apiKey)
	upstreamReq.Header.Set("anthropic-version", "2023-06-01")
	if beta := r.Header.Get("anthropic-beta"); beta != "" {
		upstreamReq.Header.Set("anthropic-beta", beta)
	}

	// Log sanitization summary
	p.logger.Info("forwarding sanitized request",
		"session_id", session.ID,
		"masked_count", totalMasked,
		"masked_types", maskedTypes,
	)

	// Forward to Anthropic
	var resp *http.Response
	if isStream {
		resp, err = p.streamClient.Do(upstreamReq)
	} else {
		resp, err = p.client.Do(upstreamReq)
	}
	if err != nil {
		p.logger.Error("upstream request failed", "error", err)

		latency := time.Since(start)
		statusCode := http.StatusBadGateway
		var netErr net.Error
		if errors.As(err, &netErr) && netErr.Timeout() {
			statusCode = http.StatusGatewayTimeout
		}

		p.logAudit(r, session.ID, promptHash, sanitizedPrompt, "", maskedTypes, 0, 0, latency, statusCode, policyResult)

		if statusCode == http.StatusGatewayTimeout {
			writeError(w, http.StatusGatewayTimeout, "api_error", "upstream request timed out")
		} else {
			writeError(w, http.StatusBadGateway, "api_error", "upstream request failed")
		}
		return
	}
	defer resp.Body.Close()

	// Branch to streaming handler if stream:true
	if isStream {
		p.handleStreamResponse(w, r, resp, start, session, tm, promptHash, sanitizedPrompt, maskedTypes, policyResult)
		return
	}

	// Read response
	respBody, err := io.ReadAll(resp.Body)
	if err != nil {
		p.logger.Error("failed to read upstream response", "error", err)
		writeError(w, http.StatusBadGateway, "api_error", "failed to read upstream response")
		return
	}

	// Extract token usage and response summary from response
	tokensInput, tokensOutput := extractUsage(respBody)
	responseSummary := extractResponseSummary(respBody)

	// Remap response content (only for success responses)
	var finalBody []byte
	if resp.StatusCode >= 200 && resp.StatusCode < 300 {
		remapped, err := p.remapResponseContent(respBody, session.ID, tm)
		if err != nil {
			p.logger.Warn("failed to remap response, returning raw", "error", err)
			finalBody = respBody
		} else {
			finalBody = remapped
		}
	} else {
		finalBody = respBody
	}

	latency := time.Since(start)

	// Audit log
	p.logAudit(r, session.ID, promptHash, sanitizedPrompt, responseSummary, maskedTypes, tokensInput, tokensOutput, latency, resp.StatusCode, policyResult)

	p.logger.Info("request completed",
		"session_id", session.ID,
		"status", resp.StatusCode,
		"masked_count", totalMasked,
		"latency_ms", latency.Milliseconds(),
	)

	// Track per-key usage
	if p.keyStore != nil {
		if user := auth.UserFromContext(r.Context()); user != nil && user.KeyID != "" {
			p.keyStore.IncrementUsage(user.KeyID, int64(tokensInput+tokensOutput))
		}
	}

	// Return response
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(resp.StatusCode)
	w.Write(finalBody)
}

// logAudit builds and records a full audit entry.
func (p *Proxy) logAudit(r *http.Request, sessionID, promptHash, sanitizedPrompt, responseSummary string, maskedTypes map[string]int, tokensInput, tokensOutput int, latency time.Duration, statusCode int, policyResult string) {
	// Resolve source IP: prefer X-Forwarded-For, fall back to RemoteAddr
	sourceIP := r.Header.Get("X-Forwarded-For")
	if sourceIP != "" {
		// Take the first IP in the chain
		if idx := strings.Index(sourceIP, ","); idx != -1 {
			sourceIP = strings.TrimSpace(sourceIP[:idx])
		}
	} else {
		sourceIP = r.RemoteAddr
	}

	// Resolve user identifier from auth context
	userID := "anonymous"
	if user := auth.UserFromContext(r.Context()); user != nil && user.ID != "" {
		userID = user.ID
	}

	// Build masking actions array
	var actions []audit.MaskingAction
	for cat, cnt := range maskedTypes {
		actions = append(actions, audit.MaskingAction{Category: cat, Count: cnt})
	}

	p.auditor.Log(audit.Entry{
		Timestamp:          time.Now(),
		SessionID:          sessionID,
		SourceIP:           sourceIP,
		UserIdentifier:     userID,
		OriginalPromptHash: promptHash,
		SanitizedPrompt:    sanitizedPrompt,
		ResponseSummary:    responseSummary,
		MaskingActions:     actions,
		TokensInput:        tokensInput,
		TokensOutput:       tokensOutput,
		LatencyMs:          latency.Milliseconds(),
		StatusCode:         statusCode,
		PolicyResult:       policyResult,
	})
}

// extractAllContent extracts all text content from the request map (system + messages)
// and concatenates it into a single string for hashing / audit capture.
func extractAllContent(reqMap map[string]json.RawMessage) string {
	var parts []string

	if sysRaw, ok := reqMap["system"]; ok {
		var s string
		if json.Unmarshal(sysRaw, &s) == nil {
			parts = append(parts, s)
		}
	}

	if msgsRaw, ok := reqMap["messages"]; ok {
		var msgs []map[string]json.RawMessage
		if json.Unmarshal(msgsRaw, &msgs) == nil {
			for _, msg := range msgs {
				contentRaw, ok := msg["content"]
				if !ok {
					continue
				}
				// Try string
				var s string
				if json.Unmarshal(contentRaw, &s) == nil {
					parts = append(parts, s)
					continue
				}
				// Try content blocks
				var blocks []map[string]json.RawMessage
				if json.Unmarshal(contentRaw, &blocks) == nil {
					for _, block := range blocks {
						typeRaw, ok := block["type"]
						if !ok {
							continue
						}
						var blockType string
						if json.Unmarshal(typeRaw, &blockType) != nil || blockType != "text" {
							continue
						}
						textRaw, ok := block["text"]
						if !ok {
							continue
						}
						var text string
						if json.Unmarshal(textRaw, &text) == nil {
							parts = append(parts, text)
						}
					}
				}
			}
		}
	}

	return strings.Join(parts, "\n")
}

// sha256Hex returns the hex-encoded SHA-256 hash of a string.
func sha256Hex(s string) string {
	h := sha256.Sum256([]byte(s))
	return hex.EncodeToString(h[:])
}

// extractUsage extracts input_tokens and output_tokens from the Anthropic response.
func extractUsage(respBody []byte) (int, int) {
	var resp struct {
		Usage struct {
			InputTokens  int `json:"input_tokens"`
			OutputTokens int `json:"output_tokens"`
		} `json:"usage"`
	}
	if json.Unmarshal(respBody, &resp) != nil {
		return 0, 0
	}
	return resp.Usage.InputTokens, resp.Usage.OutputTokens
}

// extractResponseSummary extracts the first 200 characters of text content
// from the Anthropic response.
func extractResponseSummary(respBody []byte) string {
	var resp struct {
		Content []struct {
			Type string `json:"type"`
			Text string `json:"text"`
		} `json:"content"`
	}
	if json.Unmarshal(respBody, &resp) != nil {
		return ""
	}
	var parts []string
	for _, block := range resp.Content {
		if block.Type == "text" && block.Text != "" {
			parts = append(parts, block.Text)
		}
	}
	summary := strings.Join(parts, " ")
	if len(summary) > 200 {
		summary = summary[:200]
	}
	return summary
}
