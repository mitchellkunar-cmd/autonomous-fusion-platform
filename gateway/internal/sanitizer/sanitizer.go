package sanitizer

import (
	"fmt"
	"log/slog"
	"sort"

	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

// Sanitizer orchestrates all detection strategies and replaces sensitive data with tokens.
type Sanitizer struct {
	pattern    *PatternDetector
	dictionary *DictionaryDetector
	oracle     *OracleDetector
	logger     *slog.Logger
}

func New(logger *slog.Logger) *Sanitizer {
	return &Sanitizer{
		pattern:    NewPatternDetector(),
		dictionary: NewDictionaryDetector(),
		oracle:     NewOracleDetector(),
		logger:     logger,
	}
}

// Dictionary returns the dictionary detector for configuration.
func (s *Sanitizer) Dictionary() *DictionaryDetector {
	return s.dictionary
}

// SanitizeResult holds the sanitized text and metadata about what was masked.
type SanitizeResult struct {
	Text        string
	Mappings    []tokenmap.Mapping
	MaskedCount int
	MaskedTypes map[string]int
}

// Sanitize detects and replaces all sensitive data in the text using the provided token mapper.
func (s *Sanitizer) Sanitize(text string, tm *tokenmap.TokenMap) *SanitizeResult {
	result := &SanitizeResult{
		Text:        text,
		MaskedTypes: make(map[string]int),
	}

	// Run all detectors and collect unique values to mask
	valuesToMask := make(map[string]string) // value -> category

	for category, values := range s.pattern.Detect(text) {
		for _, v := range values {
			valuesToMask[v] = category
		}
	}

	for category, values := range s.dictionary.Detect(text) {
		for _, v := range values {
			valuesToMask[v] = "dict_" + category
		}
	}

	for category, values := range s.oracle.Detect(text) {
		for _, v := range values {
			valuesToMask[v] = "oracle_" + category
		}
	}

	// Sort values by length descending so longer matches are replaced first,
	// preventing shorter substrings from corrupting longer matches.
	type maskEntry struct {
		value    string
		category string
	}
	entries := make([]maskEntry, 0, len(valuesToMask))
	for value, category := range valuesToMask {
		entries = append(entries, maskEntry{value, category})
	}
	sort.Slice(entries, func(i, j int) bool {
		return len(entries[i].value) > len(entries[j].value)
	})

	// Replace each detected value with a token
	for _, e := range entries {
		token := tm.Store(e.value)
		placeholder := fmt.Sprintf("[MASKED:%s:%s]", e.category, token)
		result.Text = replaceAll(result.Text, e.value, placeholder)
		result.Mappings = append(result.Mappings, tokenmap.Mapping{
			Token:    token,
			Original: e.value,
			Category: e.category,
		})
		result.MaskedCount++
		result.MaskedTypes[e.category]++
	}

	if result.MaskedCount > 0 {
		s.logger.Info("sanitized sensitive data",
			"masked_count", result.MaskedCount,
			"masked_types", result.MaskedTypes,
		)
	}

	return result
}

// replaceAll replaces all occurrences of old with new in s (case-sensitive).
func replaceAll(s, old, new string) string {
	if old == "" {
		return s
	}
	result := s
	for {
		i := indexOf(result, old)
		if i < 0 {
			break
		}
		result = result[:i] + new + result[i+len(old):]
	}
	return result
}

func indexOf(s, substr string) int {
	for i := 0; i <= len(s)-len(substr); i++ {
		if s[i:i+len(substr)] == substr {
			return i
		}
	}
	return -1
}
