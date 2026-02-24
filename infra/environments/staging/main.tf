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
  #   bucket   = "afp-terraform-state-staging"
  #   key      = "staging/terraform.tfstate"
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
# Staging Environment
# Moderate resource sizing to mirror production topology at lower scale.
# -----------------------------------------------------------------------------
module "platform" {
  source = "../../"

  tenancy_ocid     = var.tenancy_ocid
  compartment_ocid = var.compartment_ocid
  region           = var.region
  environment      = "staging"
  project_name     = "afp"

  # Network
  vcn_cidr = "10.1.0.0/16"

  # Compute - 2 instances for staging
  compute_shape          = "VM.Standard.E4.Flex"
  compute_instance_count = 2
  ssh_public_key         = var.ssh_public_key

  # Database - moderate for staging
  db_name                     = "afpdb"
  db_cpu_core_count           = 2
  db_data_storage_size_in_tbs = 1

  # Cache - 2 nodes for staging
  cache_node_count    = 2
  cache_memory_in_gbs = 4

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
  description = "The VCN OCID for the staging environment."
  value       = module.platform.vcn_id
}

output "redis_endpoint" {
  description = "The Redis endpoint for the staging environment."
  value       = module.platform.redis_endpoint
}

output "adb_connection_string" {
  description = "The Autonomous DB connection string for the staging environment."
  value       = module.platform.adb_connection_string
}
