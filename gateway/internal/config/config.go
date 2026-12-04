package config

import (
	"fmt"
	"log"
	"os"
	"strconv"

	"github.com/autonomous-fusion/gateway/internal/vault"
)

type Config struct {
	GatewayPort         int
	AnthropicAPIKey     string
	AnthropicBaseURL    string
	RedisURL            string
	ADBConnString       string
	ObjectStorageBucket string
	OCIVaultOCID        string
	LogLevel            string
}

func Load() (*Config, error) {
	port := 8080
	if p := os.Getenv("GATEWAY_PORT"); p != "" {
		var err error
		port, err = strconv.Atoi(p)
		if err != nil {
			return nil, fmt.Errorf("invalid GATEWAY_PORT: %w", err)
		}
	}

	apiKey, err := loadAnthropicAPIKey()
	if err != nil {
		return nil, err
	}

	baseURL := os.Getenv("ANTHROPIC_BASE_URL")
	if baseURL == "" {
		baseURL = "https://api.anthropic.com"
	}

	logLevel := os.Getenv("LOG_LEVEL")
	if logLevel == "" {
		logLevel = "info"
	}

	return &Config{
		GatewayPort:         port,
		AnthropicAPIKey:     apiKey,
		AnthropicBaseURL:    baseURL,
		RedisURL:            getEnvDefault("REDIS_URL", "redis://redis:6379"),
		ADBConnString:       os.Getenv("ADB_CONNECTION_STRING"),
		ObjectStorageBucket: os.Getenv("OBJECT_STORAGE_BUCKET"),
		OCIVaultOCID:        os.Getenv("OCI_VAULT_OCID"),
		LogLevel:            logLevel,
	}, nil
}

// loadAnthropicAPIKey reads the API key from OCI Vault if
// ANTHROPIC_API_KEY_SECRET_OCID is set, otherwise falls back to the
// ANTHROPIC_API_KEY environment variable.
func loadAnthropicAPIKey() (string, error) {
	if secretOCID := os.Getenv("ANTHROPIC_API_KEY_SECRET_OCID"); secretOCID != "" {
		vc, err := vault.NewClient()
		if err != nil {
			return "", fmt.Errorf("failed to create vault client: %w", err)
		}
		key, err := vc.GetSecret(secretOCID)
		if err != nil {
			return "", fmt.Errorf("failed to read ANTHROPIC_API_KEY from vault: %w", err)
		}
		log.Println("config: loaded ANTHROPIC_API_KEY from OCI Vault")
		return key, nil
	}

	apiKey := os.Getenv("ANTHROPIC_API_KEY")
	if apiKey == "" {
		return "", fmt.Errorf("ANTHROPIC_API_KEY is required (set env var or ANTHROPIC_API_KEY_SECRET_OCID for vault)")
	}
	return apiKey, nil
}

func getEnvDefault(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
