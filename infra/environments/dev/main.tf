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
  #   bucket   = "afp-terraform-state-dev"
  #   key      = "dev/terraform.tfstate"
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
# Dev Environment
# Minimal resource sizing for development and testing.
# -----------------------------------------------------------------------------
module "platform" {
  source = "../../"

  tenancy_ocid     = var.tenancy_ocid
  compartment_ocid = var.compartment_ocid
  region           = var.region
  environment      = "dev"
  project_name     = "afp"

  # Network
  vcn_cidr = "10.0.0.0/16"

  # Compute - minimal for dev
  compute_shape          = "VM.Standard.E4.Flex"
  compute_instance_count = 1
  ssh_public_key         = var.ssh_public_key

  # Database - minimal for dev
  db_name                     = "afpdb"
  db_cpu_core_count           = 1
  db_data_storage_size_in_tbs = 1

  # Cache - single node for dev
  cache_node_count    = 1
  cache_memory_in_gbs = 2

  # Storage
  audit_bucket_name        = "afp-audit-logs"
  object_storage_namespace = var.object_storage_namespace

  # OKE - minimal for dev
  kubernetes_version     = "v1.34.2"
  oke_node_shape         = "VM.Standard.E5.Flex"
  oke_node_ocpus         = 1
  oke_node_memory_in_gbs = 16
  oke_node_count         = 2
  oke_node_image_id      = "ocid1.image.oc1.iad.aaaaaaaa57cckgua7jypbjeypijy7gbxa4qnpuvio6xbcpm2ctl4bsfiy3jq"

  # Vault
  vault_name = "afp-vault"
}

# -----------------------------------------------------------------------------
# Outputs
# -----------------------------------------------------------------------------
output "vcn_id" {
  description = "The VCN OCID for the dev environment."
  value       = module.platform.vcn_id
}

output "redis_endpoint" {
  description = "The Redis endpoint for the dev environment."
  value       = module.platform.redis_endpoint
}

output "adb_connection_string" {
  description = "The Autonomous DB connection string for the dev environment."
  value       = module.platform.adb_connection_string
}

output "oke_cluster_id" {
  description = "The OKE cluster OCID for the dev environment."
  value       = module.platform.oke_cluster_id
}

output "oke_cluster_endpoint" {
  description = "The OKE cluster endpoint for the dev environment."
  value       = module.platform.oke_cluster_endpoint
}
