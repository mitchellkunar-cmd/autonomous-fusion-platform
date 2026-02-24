# Deployment Guide

## Prerequisites

- OCI account with appropriate IAM permissions
- Terraform >= 1.5
- Go >= 1.22
- Node.js >= 20
- OCI CLI configured

## Environment Setup

1. Copy `.env.example` to `.env` and fill in values:
   ```bash
   cp .env.example .env
   ```

2. Set OCI credentials:
   ```bash
   export OCI_TENANCY_OCID=ocid1.tenancy.oc1..xxx
   export OCI_COMPARTMENT_OCID=ocid1.compartment.oc1..xxx
   export OCI_REGION=us-ashburn-1
   ```

## Infrastructure Deployment

```bash
cd infra/environments/dev
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values

terraform init
terraform plan
terraform apply
```

## Gateway Deployment

### Local Development
```bash
cd gateway
export ANTHROPIC_API_KEY=your-key
go run cmd/gateway/main.go
```

### Docker
```bash
docker build -f docker/gateway.Dockerfile -t gateway .
docker run -p 8080:8080 --env-file .env gateway
```

## Dashboard Deployment

### Local Development
```bash
cd dashboard
npm install
npm run dev
```

### Docker
```bash
docker build -f docker/dashboard.Dockerfile -t dashboard .
docker run -p 3000:3000 dashboard
```

## Quick Deploy Script

```bash
./scripts/deploy.sh dev      # Deploy to dev
./scripts/deploy.sh staging  # Deploy to staging
./scripts/deploy.sh prod     # Deploy to production
```
