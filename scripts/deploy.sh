#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

ENVIRONMENT="${1:-dev}"
NAMESPACE="${OCI_NAMESPACE:-}"
REGION="${OCI_REGION:-us-ashburn-1}"
IMAGE_TAG="${IMAGE_TAG:-latest}"

echo "=== Deploying to ${ENVIRONMENT} ==="

# Validate environment
if [[ ! "$ENVIRONMENT" =~ ^(dev|staging|prod)$ ]]; then
    echo "Invalid environment: ${ENVIRONMENT}. Use dev, staging, or prod."
    exit 1
fi

# Build Docker images
echo "Building Docker images..."
docker compose build

# Push to OCIR (if namespace is set)
if [[ -n "$NAMESPACE" ]]; then
    echo "Pushing images to OCIR..."
    IMAGE_TAG="$IMAGE_TAG" ./scripts/push-to-ocir.sh "$NAMESPACE" "$REGION"
else
    echo "Skipping OCIR push (OCI_NAMESPACE not set)"
fi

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
cd "$PROJECT_ROOT"

echo "=== Deployment to ${ENVIRONMENT} complete ==="
