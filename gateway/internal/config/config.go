package config

import (
	"fmt"
	"os"
	"strconv"
)

type Config struct {
	GatewayPort    int
	AnthropicAPIKey string
	AnthropicBaseURL string
	RedisURL       string
	ADBConnString  string
	ObjectStorageBucket string
	OCIVaultOCID   string
	LogLevel       string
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

	apiKey := os.Getenv("ANTHROPIC_API_KEY")
	if apiKey == "" {
		return nil, fmt.Errorf("ANTHROPIC_API_KEY is required")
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

func getEnvDefault(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
