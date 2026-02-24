package sanitizer

import (
	"strings"
	"sync"
)

// DictionaryDetector detects sensitive terms from a configurable dictionary.
type DictionaryDetector struct {
	mu    sync.RWMutex
	terms map[string]string // term -> category
}

func NewDictionaryDetector() *DictionaryDetector {
	return &DictionaryDetector{
		terms: make(map[string]string),
	}
}

// AddTerm adds a term to the dictionary with a category label.
func (d *DictionaryDetector) AddTerm(term, category string) {
	d.mu.Lock()
	defer d.mu.Unlock()
	d.terms[strings.ToLower(term)] = category
}

// AddTerms adds multiple terms under the same category.
func (d *DictionaryDetector) AddTerms(terms []string, category string) {
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, term := range terms {
		d.terms[strings.ToLower(term)] = category
	}
}

// Detect returns all dictionary terms found in the text.
func (d *DictionaryDetector) Detect(text string) map[string][]string {
	d.mu.RLock()
	defer d.mu.RUnlock()

	lower := strings.ToLower(text)
	matches := make(map[string][]string)
	for term, category := range d.terms {
		idx := strings.Index(lower, term)
		if idx >= 0 {
			// Return the original-case substring so replacement works on the actual text.
			matches[category] = append(matches[category], text[idx:idx+len(term)])
		}
	}
	return matches
}
