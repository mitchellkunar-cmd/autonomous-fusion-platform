package main

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"time"

	"github.com/redis/go-redis/v9"

	"github.com/autonomous-fusion/gateway/internal/audit"
	"github.com/autonomous-fusion/gateway/internal/auth"
	"github.com/autonomous-fusion/gateway/internal/config"
	"github.com/autonomous-fusion/gateway/internal/policy"
	"github.com/autonomous-fusion/gateway/internal/proxy"
	"github.com/autonomous-fusion/gateway/internal/sanitizer"
	"github.com/autonomous-fusion/gateway/internal/tokenmap"
)

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))

	cfg, err := config.Load()
	if err != nil {
		logger.Error("failed to load config", "error", err)
		os.Exit(1)
	}

	// Initialize Redis client (required for API key store and session store)
	if cfg.RedisURL == "" {
		logger.Error("REDIS_URL is required")
		os.Exit(1)
	}
	opts, err := redis.ParseURL(cfg.RedisURL)
	if err != nil {
		logger.Error("invalid REDIS_URL", "error", err)
		os.Exit(1)
	}
	redisClient := redis.NewClient(opts)
	{
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		if err := redisClient.Ping(ctx).Err(); err != nil {
			logger.Error("Redis is not reachable", "error", err)
			os.Exit(1)
		}
	}
	logger.Info("Redis connected")

	// Initialize API key store (Redis-backed, shared across replicas)
	keyStore := auth.NewKeyStore(redisClient, logger)
	if bootstrapKey := keyStore.Bootstrap(); bootstrapKey != "" {
		logger.Info("=== INITIAL ADMIN API KEY (save this, it will not be shown again) ===")
		logger.Info("admin_key", "key", bootstrapKey)
		logger.Info("=====================================================================")
	}

	san := sanitizer.New(logger)
	auditor := audit.NewLogger(logger, 1000)
	authMW := auth.NewMiddleware(logger, keyStore)
	keyHandler := auth.NewKeyHandler(keyStore)

	// Session store for token mapping (uses same Redis client)
	sessionStore := tokenmap.NewSessionStore(redisClient, 30*time.Minute)
	logger.Info("Redis session store initialized")

	// Create policy engine (loads .rego files from policies directory)
	policiesDir := os.Getenv("POLICIES_DIR")
	if policiesDir == "" {
		policiesDir = "policies"
	}
	policyEngine, err := policy.NewEngine(policiesDir, logger)
	if err != nil {
		logger.Warn("failed to load policy engine, running without policy enforcement", "error", err)
	} else {
		if err := policyEngine.StartWatcher(); err != nil {
			logger.Warn("failed to start policy file watcher", "error", err)
		}
		defer policyEngine.Stop()
	}

	p, err := proxy.New(cfg.AnthropicBaseURL, cfg.AnthropicAPIKey, san, sessionStore, policyEngine, keyStore, auditor, logger)
	if err != nil {
		logger.Error("failed to create proxy", "error", err)
		os.Exit(1)
	}

	mux := http.NewServeMux()

	// Health check endpoint (unauthenticated)
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"ok"}`))
	})

	// Admin key management endpoints (require auth + admin role)
	mux.Handle("POST /v1/admin/keys", authMW.Authenticate(authMW.RequireAdmin(http.HandlerFunc(keyHandler.HandleCreate()))))
	mux.Handle("GET /v1/admin/keys", authMW.Authenticate(authMW.RequireAdmin(http.HandlerFunc(keyHandler.HandleList()))))
	mux.Handle("DELETE /v1/admin/keys/{id}", authMW.Authenticate(authMW.RequireAdmin(http.HandlerFunc(keyHandler.HandleRevoke()))))

	// Audit endpoints (behind auth)
	mux.Handle("GET /v1/audit", authMW.Authenticate(http.HandlerFunc(auditor.HandleList())))
	mux.Handle("GET /v1/audit/{id}", authMW.Authenticate(http.HandlerFunc(auditor.HandleGet())))

	// Proxy all API requests through auth middleware
	mux.Handle("/v1/", authMW.Authenticate(p))

	addr := fmt.Sprintf(":%d", cfg.GatewayPort)
	logger.Info("starting gateway", "addr", addr)

	if err := http.ListenAndServe(addr, mux); err != nil {
		logger.Error("server failed", "error", err)
		os.Exit(1)
	}
}
