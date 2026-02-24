package proxy

import (
	"encoding/json"
	"fmt"
	"net/http"

	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

// sanitizeContent takes a json.RawMessage that is either a JSON string or an
// array of content blocks. It sanitizes all text fields and returns the mutated
// RawMessage plus collected mappings and mask stats.
func (p *Proxy) sanitizeContent(raw json.RawMessage, tm *tokenmap.TokenMap) (json.RawMessage, []tokenmap.Mapping, int, map[string]int, error) {
	var allMappings []tokenmap.Mapping
	totalMasked := 0
	maskedTypes := make(map[string]int)

	// Try as a plain JSON string first.
	var str string
	if err := json.Unmarshal(raw, &str); err == nil {
		result := p.sanitizer.Sanitize(str, tm)
		allMappings = append(allMappings, result.Mappings...)
		totalMasked += result.MaskedCount
		for k, v := range result.MaskedTypes {
			maskedTypes[k] += v
		}
		out, err := json.Marshal(result.Text)
		if err != nil {
			return nil, nil, 0, nil, fmt.Errorf("marshal sanitized string: %w", err)
		}
		return out, allMappings, totalMasked, maskedTypes, nil
	}

	// Otherwise treat as an array of content blocks.
	var blocks []map[string]json.RawMessage
	if err := json.Unmarshal(raw, &blocks); err != nil {
		return raw, nil, 0, nil, nil // not a recognized format; pass through
	}

	for i, block := range blocks {
		typeRaw, ok := block["type"]
		if !ok {
			continue
		}
		var blockType string
		if err := json.Unmarshal(typeRaw, &blockType); err != nil {
			continue
		}
		if blockType != "text" {
			continue
		}
		textRaw, ok := block["text"]
		if !ok {
			continue
		}
		var text string
		if err := json.Unmarshal(textRaw, &text); err != nil {
			continue
		}

		result := p.sanitizer.Sanitize(text, tm)
		allMappings = append(allMappings, result.Mappings...)
		totalMasked += result.MaskedCount
		for k, v := range result.MaskedTypes {
			maskedTypes[k] += v
		}

		sanitizedText, err := json.Marshal(result.Text)
		if err != nil {
			return nil, nil, 0, nil, fmt.Errorf("marshal sanitized text block: %w", err)
		}
		blocks[i]["text"] = sanitizedText
	}

	out, err := json.Marshal(blocks)
	if err != nil {
		return nil, nil, 0, nil, fmt.Errorf("marshal content blocks: %w", err)
	}
	return out, allMappings, totalMasked, maskedTypes, nil
}

// sanitizeMessages iterates over a messages array, sanitizing each message's
// content field. Returns the mutated messages plus aggregated mappings and stats.
func (p *Proxy) sanitizeMessages(messages []json.RawMessage, tm *tokenmap.TokenMap) ([]json.RawMessage, []tokenmap.Mapping, int, map[string]int, error) {
	var allMappings []tokenmap.Mapping
	totalMasked := 0
	maskedTypes := make(map[string]int)

	for i, msgRaw := range messages {
		var msg map[string]json.RawMessage
		if err := json.Unmarshal(msgRaw, &msg); err != nil {
			return nil, nil, 0, nil, fmt.Errorf("unmarshal message %d: %w", i, err)
		}

		contentRaw, ok := msg["content"]
		if !ok {
			continue
		}

		sanitized, mappings, count, types, err := p.sanitizeContent(contentRaw, tm)
		if err != nil {
			return nil, nil, 0, nil, fmt.Errorf("sanitize message %d content: %w", i, err)
		}

		msg["content"] = sanitized
		allMappings = append(allMappings, mappings...)
		totalMasked += count
		for k, v := range types {
			maskedTypes[k] += v
		}

		marshaled, err := json.Marshal(msg)
		if err != nil {
			return nil, nil, 0, nil, fmt.Errorf("marshal message %d: %w", i, err)
		}
		messages[i] = marshaled
	}

	return messages, allMappings, totalMasked, maskedTypes, nil
}

// remapResponseContent parses an Anthropic response, replaces tokens in text
// content blocks with original values, and returns the remapped response JSON.
// Falls back to in-memory TokenMap if the session store is unavailable.
func (p *Proxy) remapResponseContent(respBody []byte, sessionID string, tm *tokenmap.TokenMap) ([]byte, error) {
	var resp map[string]json.RawMessage
	if err := json.Unmarshal(respBody, &resp); err != nil {
		return respBody, nil // can't parse; return as-is
	}

	contentRaw, ok := resp["content"]
	if !ok {
		return respBody, nil
	}

	var blocks []map[string]json.RawMessage
	if err := json.Unmarshal(contentRaw, &blocks); err != nil {
		return respBody, nil
	}

	for i, block := range blocks {
		typeRaw, ok := block["type"]
		if !ok {
			continue
		}
		var blockType string
		if err := json.Unmarshal(typeRaw, &blockType); err != nil {
			continue
		}
		if blockType != "text" {
			continue
		}
		textRaw, ok := block["text"]
		if !ok {
			continue
		}
		var text string
		if err := json.Unmarshal(textRaw, &text); err != nil {
			continue
		}

		restored := tm.RestoreAll(text)
		restoredJSON, err := json.Marshal(restored)
		if err != nil {
			continue
		}
		blocks[i]["text"] = restoredJSON
	}

	blocksJSON, err := json.Marshal(blocks)
	if err != nil {
		return respBody, nil
	}
	resp["content"] = blocksJSON

	out, err := json.Marshal(resp)
	if err != nil {
		return respBody, nil
	}
	return out, nil
}

// writeError writes a JSON error response in the Anthropic error format.
func writeError(w http.ResponseWriter, status int, errType, message string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(map[string]interface{}{
		"type": "error",
		"error": map[string]string{
			"type":    errType,
			"message": message,
		},
	})
}
