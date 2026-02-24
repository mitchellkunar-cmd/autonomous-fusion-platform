#!/usr/bin/env bash
set -euo pipefail

echo "=== Autonomous Fusion Platform - Bootstrap ==="

# Check prerequisites
command -v go >/dev/null 2>&1 || { echo "Go is required but not installed."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "Node.js is required but not installed."; exit 1; }
command -v terraform >/dev/null 2>&1 || echo "Warning: Terraform not found. Install it for infrastructure management."

# Gateway setup
echo "Setting up gateway..."
cd gateway
go mod download
go build -o bin/gateway cmd/gateway/main.go
echo "Gateway built successfully."
cd ..

# Dashboard setup
echo "Setting up dashboard..."
cd dashboard
npm install
echo "Dashboard dependencies installed."
cd ..

# Create .env from example if it doesn't exist
if [ ! -f .env ]; then
    cat > .env.example <<'EOF'
ANTHROPIC_API_KEY=
OCI_TENANCY_OCID=
OCI_COMPARTMENT_OCID=
OCI_REGION=us-ashburn-1
GATEWAY_PORT=8080
REDIS_URL=redis://localhost:6379
ADB_CONNECTION_STRING=
OBJECT_STORAGE_BUCKET=fusion-gateway-audit
OCI_VAULT_OCID=
LOG_LEVEL=info
EOF
    echo "Created .env.example — copy to .env and fill in values."
fi

echo "=== Bootstrap complete ==="
