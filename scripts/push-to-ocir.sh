#!/usr/bin/env bash
set -euo pipefail

# Push AFP container images to OCI Container Registry (OCIR).
#
# Usage:
#   ./scripts/push-to-ocir.sh <namespace> [region]
#
# Arguments:
#   namespace  OCI tenancy namespace (object storage namespace)
#   region     OCI region key (default: us-ashburn-1, or $OCI_REGION)
#
# Environment:
#   OCIR_USERNAME   OCIR login username (default: <namespace>/oracleidentitycloudservice/<user>)
#   OCIR_PASSWORD   OCIR auth token (prompted if not set)
#   IMAGE_TAG       Tag for pushed images (default: latest)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# ── Args / defaults ─────────────────────────────────────────────────────────
NAMESPACE="${1:-}"
REGION="${2:-${OCI_REGION:-us-ashburn-1}}"
IMAGE_TAG="${IMAGE_TAG:-latest}"

if [[ -z "$NAMESPACE" ]]; then
  echo "Usage: $0 <namespace> [region]"
  echo ""
  echo "  namespace  OCI tenancy namespace"
  echo "  region     OCI region (default: us-ashburn-1)"
  exit 1
fi

REGISTRY="${REGION}.ocir.io"
REPO_PREFIX="${REGISTRY}/${NAMESPACE}/afp"

IMAGES=(gateway agent-service dashboard)

# ── Authenticate ─────────────────────────────────────────────────────────────
echo "==> Authenticating to ${REGISTRY} ..."

if [[ -z "${OCIR_PASSWORD:-}" ]]; then
  echo "OCIR_PASSWORD not set — you will be prompted for your auth token."
fi

OCIR_USERNAME="${OCIR_USERNAME:-${NAMESPACE}/oracleidentitycloudservice/\$USER}"
echo "${OCIR_PASSWORD:-}" | docker login "$REGISTRY" \
  --username "$OCIR_USERNAME" \
  --password-stdin

# ── Tag & Push ───────────────────────────────────────────────────────────────
for img in "${IMAGES[@]}"; do
  local_image="afp-${img}:${IMAGE_TAG}"
  remote_image="${REPO_PREFIX}/${img}:${IMAGE_TAG}"

  echo "==> Tagging ${local_image} -> ${remote_image}"
  docker tag "$local_image" "$remote_image"

  echo "==> Pushing ${remote_image} ..."
  docker push "$remote_image"
done

echo ""
echo "All images pushed to ${REPO_PREFIX}/*:${IMAGE_TAG}"
