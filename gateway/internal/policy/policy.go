package policy

import (
	"context"
	"fmt"
	"log/slog"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"

	"github.com/fsnotify/fsnotify"
	"github.com/open-policy-agent/opa/v1/ast"
	"github.com/open-policy-agent/opa/v1/rego"
)

// PIIItem represents a detected PII category and count for policy evaluation.
type PIIItem struct {
	Category string `json:"category"`
	Count    int    `json:"count"`
}

// Input represents the data passed to the policy engine for evaluation.
type Input struct {
	SanitizedPrompt string    `json:"sanitized_prompt"`
	UserIdentifier  string    `json:"user_identifier"`
	UserRole        string    `json:"user_role"`
	PIIDetected     []PIIItem `json:"pii_detected"`
	TotalPIICount   int       `json:"total_pii_count"`
	TargetModel     string    `json:"target_model"`
	EstimatedTokens int       `json:"estimated_tokens"`
	DailyTokensUsed int       `json:"daily_tokens_used"`
}

// Decision represents the result of a policy evaluation.
type Decision struct {
	Allowed    bool     `json:"allowed"`
	DenyPolicy string   `json:"deny_policy,omitempty"`
	Reasons    []string `json:"reasons,omitempty"`
	Warnings   []string `json:"warnings,omitempty"`
}

// Engine evaluates requests against OPA policies loaded from .rego files.
type Engine struct {
	mu          sync.RWMutex
	compiler    *ast.Compiler
	policiesDir string
	logger      *slog.Logger
	watcher     *fsnotify.Watcher
	stopCh      chan struct{}
	stopped     atomic.Bool
}

// NewEngine creates a new policy engine, loading all .rego files from the given directory.
func NewEngine(policiesDir string, logger *slog.Logger) (*Engine, error) {
	e := &Engine{
		policiesDir: policiesDir,
		logger:      logger,
		stopCh:      make(chan struct{}),
	}

	if err := e.loadPolicies(); err != nil {
		return nil, fmt.Errorf("load policies: %w", err)
	}

	return e, nil
}

// StartWatcher starts a file watcher that hot-reloads policies when .rego files change.
func (e *Engine) StartWatcher() error {
	watcher, err := fsnotify.NewWatcher()
	if err != nil {
		return fmt.Errorf("create watcher: %w", err)
	}
	e.watcher = watcher

	if err := watcher.Add(e.policiesDir); err != nil {
		watcher.Close()
		return fmt.Errorf("watch %s: %w", e.policiesDir, err)
	}

	go e.watchLoop()
	e.logger.Info("policy file watcher started", "dir", e.policiesDir)
	return nil
}

func (e *Engine) watchLoop() {
	for {
		select {
		case event, ok := <-e.watcher.Events:
			if !ok {
				return
			}
			if !strings.HasSuffix(event.Name, ".rego") {
				continue
			}
			if event.Op&(fsnotify.Write|fsnotify.Create|fsnotify.Remove) != 0 {
				e.logger.Info("policy file changed, reloading", "file", event.Name, "op", event.Op.String())
				if err := e.loadPolicies(); err != nil {
					e.logger.Error("failed to reload policies", "error", err)
				} else {
					e.logger.Info("policies reloaded successfully")
				}
			}
		case err, ok := <-e.watcher.Errors:
			if !ok {
				return
			}
			e.logger.Error("file watcher error", "error", err)
		case <-e.stopCh:
			return
		}
	}
}

// Stop shuts down the file watcher. Safe to call multiple times.
func (e *Engine) Stop() {
	if e.stopped.CompareAndSwap(false, true) {
		close(e.stopCh)
		if e.watcher != nil {
			e.watcher.Close()
		}
	}
}

// loadPolicies reads all .rego files from the policies directory and compiles them.
func (e *Engine) loadPolicies() error {
	modules := make(map[string]string)

	entries, err := os.ReadDir(e.policiesDir)
	if err != nil {
		return fmt.Errorf("read policies dir: %w", err)
	}

	for _, entry := range entries {
		if entry.IsDir() || !strings.HasSuffix(entry.Name(), ".rego") {
			continue
		}
		// Skip test files
		if strings.HasSuffix(entry.Name(), "_test.rego") {
			continue
		}

		path := filepath.Join(e.policiesDir, entry.Name())
		data, err := os.ReadFile(path)
		if err != nil {
			return fmt.Errorf("read %s: %w", path, err)
		}
		modules[entry.Name()] = string(data)
		e.logger.Info("loaded policy file", "file", entry.Name())
	}

	if len(modules) == 0 {
		e.logger.Warn("no policy files found", "dir", e.policiesDir)
	}

	compiler, err := ast.CompileModulesWithOpt(modules, ast.CompileOpts{ParserOptions: ast.ParserOptions{RegoVersion: ast.RegoV1}})
	if err != nil {
		return fmt.Errorf("compile policies: %w", err)
	}

	e.mu.Lock()
	e.compiler = compiler
	e.mu.Unlock()

	return nil
}

// Evaluate checks the input against all loaded policies.
// It queries all deny_* rule sets in the gateway.authz package.
func (e *Engine) Evaluate(ctx context.Context, input Input) (*Decision, error) {
	e.mu.RLock()
	compiler := e.compiler
	e.mu.RUnlock()

	if compiler == nil {
		return &Decision{Allowed: true}, nil
	}

	inputMap := toMap(input)

	// Check each deny rule set (hard blocks)
	denyRules := []struct {
		query  string
		policy string
	}{
		{"data.gateway.authz.deny_role", "default"},
		{"data.gateway.authz.deny_max_pii", "max_pii_per_request"},
		{"data.gateway.authz.deny_token_quota", "daily_token_quota"},
		{"data.gateway.authz.deny_compensation", "block_compensation_keywords"},
	}

	for _, rule := range denyRules {
		r := rego.New(
			rego.Query(rule.query),
			rego.Compiler(compiler),
			rego.Input(inputMap),
		)

		rs, err := r.Eval(ctx)
		if err != nil {
			e.logger.Error("policy evaluation error", "query", rule.query, "error", err)
			continue
		}

		if len(rs) > 0 && len(rs[0].Expressions) > 0 {
			val := rs[0].Expressions[0].Value
			reasons := extractReasons(val)
			if len(reasons) > 0 {
				return &Decision{
					Allowed:    false,
					DenyPolicy: rule.policy,
					Reasons:    reasons,
				}, nil
			}
		}
	}

	// Check warn rules (sanitize-and-forward — log but don't block)
	warnRules := []struct {
		query  string
		policy string
	}{
		{"data.gateway.authz.warn_compensation", "block_compensation_keywords"},
		{"data.gateway.authz.warn_prod_credentials", "block_production_credentials"},
		{"data.gateway.authz.warn_security_review", "require_review_for_security"},
	}

	var warnings []string
	for _, rule := range warnRules {
		r := rego.New(
			rego.Query(rule.query),
			rego.Compiler(compiler),
			rego.Input(inputMap),
		)

		rs, err := r.Eval(ctx)
		if err != nil {
			e.logger.Error("warn policy evaluation error", "query", rule.query, "error", err)
			continue
		}

		if len(rs) > 0 && len(rs[0].Expressions) > 0 {
			val := rs[0].Expressions[0].Value
			reasons := extractReasons(val)
			for _, reason := range reasons {
				warnings = append(warnings, fmt.Sprintf("[%s] %s", rule.policy, reason))
				e.logger.Warn("policy warning (sanitize-and-forward)", "policy", rule.policy, "reason", reason)
			}
		}
	}

	// Check the allow rule
	r := rego.New(
		rego.Query("data.gateway.authz.allow"),
		rego.Compiler(compiler),
		rego.Input(inputMap),
	)

	rs, err := r.Eval(ctx)
	if err != nil {
		return nil, fmt.Errorf("evaluate allow: %w", err)
	}

	if len(rs) > 0 && len(rs[0].Expressions) > 0 {
		if allowed, ok := rs[0].Expressions[0].Value.(bool); ok && allowed {
			return &Decision{Allowed: true, Warnings: warnings}, nil
		}
	}

	return &Decision{
		Allowed:    false,
		DenyPolicy: "default",
		Reasons:    []string{"request not allowed by policy"},
	}, nil
}

// toMap converts the Input struct to a map for OPA evaluation.
func toMap(input Input) map[string]interface{} {
	pii := make([]interface{}, len(input.PIIDetected))
	for i, item := range input.PIIDetected {
		pii[i] = map[string]interface{}{
			"category": item.Category,
			"count":    item.Count,
		}
	}

	return map[string]interface{}{
		"sanitized_prompt":  input.SanitizedPrompt,
		"user_identifier":   input.UserIdentifier,
		"user_role":         input.UserRole,
		"pii_detected":      pii,
		"total_pii_count":   input.TotalPIICount,
		"target_model":      input.TargetModel,
		"estimated_tokens":  input.EstimatedTokens,
		"daily_tokens_used": input.DailyTokensUsed,
	}
}

// extractReasons pulls string reasons from an OPA result set value.
func extractReasons(val interface{}) []string {
	var reasons []string

	switch v := val.(type) {
	case []interface{}:
		for _, item := range v {
			if s, ok := item.(string); ok {
				reasons = append(reasons, s)
			}
		}
	case map[string]interface{}:
		for k := range v {
			reasons = append(reasons, k)
		}
	}

	return reasons
}
