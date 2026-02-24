#!/usr/bin/env bash
set -euo pipefail

ENVIRONMENT="${1:-dev}"
echo "=== Deploying to ${ENVIRONMENT} ==="

# Validate environment
if [[ ! "$ENVIRONMENT" =~ ^(dev|staging|prod)$ ]]; then
    echo "Invalid environment: ${ENVIRONMENT}. Use dev, staging, or prod."
    exit 1
fi

# Build gateway
echo "Building gateway..."
cd gateway
CGO_ENABLED=0 GOOS=linux go build -o bin/gateway cmd/gateway/main.go
cd ..

# Build dashboard
echo "Building dashboard..."
cd dashboard
npm ci
npm run build
cd ..

# Apply Terraform
echo "Applying infrastructure changes..."
cd "infra/environments/${ENVIRONMENT}"
terraform init
terraform plan -out=tfplan
echo ""
echo "Review the plan above. Apply? (y/n)"
read -r confirm
if [[ "$confirm" == "y" ]]; then
    terraform apply tfplan
else
    echo "Deployment cancelled."
    exit 0
fi
cd ../../..

echo "=== Deployment to ${ENVIRONMENT} complete ==="
