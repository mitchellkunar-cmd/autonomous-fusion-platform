terraform {
  required_version = ">= 1.5.0"

  required_providers {
    oci = {
      source  = "oracle/oci"
      version = ">= 5.0.0"
    }
  }

  # Backend configuration - uncomment and configure for remote state
  # backend "s3" {
  #   bucket   = "afp-terraform-state-prod"
  #   key      = "prod/terraform.tfstate"
  #   region   = "us-ashburn-1"
  #   endpoint = "https://<namespace>.compat.objectstorage.<region>.oraclecloud.com"
  #
  #   skip_region_validation      = true
  #   skip_credentials_validation = true
  #   skip_metadata_api_check     = true
  #   force_path_style            = true
  # }
}

provider "oci" {
  tenancy_ocid = var.tenancy_ocid
  region       = var.region
}

# -----------------------------------------------------------------------------
# Production Environment
# High availability configuration with larger resource allocations.
# Data Guard enabled for database, multi-node Redis cluster.
# -----------------------------------------------------------------------------
module "platform" {
  source = "../../"

  tenancy_ocid     = var.tenancy_ocid
  compartment_ocid = var.compartment_ocid
  region           = var.region
  environment      = "prod"
  project_name     = "afp"

  # Network
  vcn_cidr = "10.2.0.0/16"

  # Compute - 3 instances for HA in production
  compute_shape          = "VM.Standard.E4.Flex"
  compute_instance_count = 3
  ssh_public_key         = var.ssh_public_key

  # Database - production sizing with Data Guard enabled
  db_name                     = "afpdb"
  db_cpu_core_count           = 4
  db_data_storage_size_in_tbs = 2

  # Cache - 3-node cluster for production HA
  cache_node_count    = 3
  cache_memory_in_gbs = 8

  # Storage
  audit_bucket_name        = "afp-audit-logs"
  object_storage_namespace = var.object_storage_namespace

  # Vault
  vault_name = "afp-vault"
}

# -----------------------------------------------------------------------------
# Outputs
# -----------------------------------------------------------------------------
output "vcn_id" {
  description = "The VCN OCID for the production environment."
  value       = module.platform.vcn_id
}

output "redis_endpoint" {
  description = "The Redis endpoint for the production environment."
  value       = module.platform.redis_endpoint
}

output "adb_connection_string" {
  description = "The Autonomous DB connection string for the production environment."
  value       = module.platform.adb_connection_string
}

output "compute_instance_ids" {
  description = "The compute instance OCIDs for the production environment."
  value       = module.platform.compute_instance_ids
}
