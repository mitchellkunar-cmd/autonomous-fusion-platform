package vault

import (
	"context"
	"encoding/base64"
	"fmt"
	"log"
	"sync"
	"time"

	"github.com/oracle/oci-go-sdk/v65/common"
	"github.com/oracle/oci-go-sdk/v65/common/auth"
	"github.com/oracle/oci-go-sdk/v65/secrets"
)

const defaultCacheTTL = 5 * time.Minute

type cachedSecret struct {
	value     string
	expiresAt time.Time
}

// Client reads secrets from OCI Vault.
type Client struct {
	secretsClient secrets.SecretsClient
	mu            sync.RWMutex
	cache         map[string]cachedSecret
	cacheTTL      time.Duration
}

// NewClient creates a Vault client authenticated via Instance Principal.
// Falls back to OCI config file (~/.oci/config) for local development.
func NewClient() (*Client, error) {
	provider, err := auth.InstancePrincipalConfigurationProvider()
	if err != nil {
		log.Println("vault: Instance Principal unavailable, falling back to config file auth:", err)
		provider = common.DefaultConfigProvider()
	}

	sc, err := secrets.NewSecretsClientWithConfigurationProvider(provider)
	if err != nil {
		return nil, fmt.Errorf("vault: failed to create secrets client: %w", err)
	}

	return &Client{
		secretsClient: sc,
		cache:         make(map[string]cachedSecret),
		cacheTTL:      defaultCacheTTL,
	}, nil
}

// GetSecret reads a secret's current bundle by its OCID and returns the
// decoded plaintext value. Results are cached in-memory for the configured TTL.
func (c *Client) GetSecret(secretOCID string) (string, error) {
	// Check cache first.
	c.mu.RLock()
	if entry, ok := c.cache[secretOCID]; ok && time.Now().Before(entry.expiresAt) {
		c.mu.RUnlock()
		return entry.value, nil
	}
	c.mu.RUnlock()

	resp, err := c.secretsClient.GetSecretBundle(context.Background(), secrets.GetSecretBundleRequest{
		SecretId: &secretOCID,
		Stage:    secrets.GetSecretBundleStageCurrent,
	})
	if err != nil {
		return "", fmt.Errorf("vault: failed to get secret %s: %w", secretOCID, err)
	}

	content, ok := resp.SecretBundleContent.(secrets.Base64SecretBundleContentDetails)
	if !ok {
		return "", fmt.Errorf("vault: unexpected secret content type for %s", secretOCID)
	}

	decoded, err := base64.StdEncoding.DecodeString(*content.Content)
	if err != nil {
		return "", fmt.Errorf("vault: failed to decode secret %s: %w", secretOCID, err)
	}

	value := string(decoded)

	// Update cache.
	c.mu.Lock()
	c.cache[secretOCID] = cachedSecret{value: value, expiresAt: time.Now().Add(c.cacheTTL)}
	c.mu.Unlock()

	return value, nil
}
