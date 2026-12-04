locals {
  common_tags = {
    "Project"     = var.project_name
    "Environment" = var.environment
    "ManagedBy"   = "terraform"
  }
}

# -----------------------------------------------------------------------------
# Network Module - VCN, subnets, gateways, security lists, route tables
# -----------------------------------------------------------------------------
module "network" {
  source = "./modules/network"

  compartment_ocid = var.compartment_ocid
  vcn_cidr         = var.vcn_cidr
  environment      = var.environment
  project_name     = var.project_name
  tags             = local.common_tags
}

# -----------------------------------------------------------------------------
# IAM Module - Policies, groups, dynamic groups
# -----------------------------------------------------------------------------
module "iam" {
  source = "./modules/iam"

  compartment_ocid = var.compartment_ocid
  tenancy_ocid     = var.tenancy_ocid
  project_name     = var.project_name
  environment      = var.environment
  tags             = local.common_tags
}

# -----------------------------------------------------------------------------
# Vault Module - OCI Vault (KMS) for encryption keys and secrets
# -----------------------------------------------------------------------------
module "vault" {
  source = "./modules/vault"

  compartment_ocid = var.compartment_ocid
  vault_name       = var.vault_name
  environment      = var.environment
  project_name     = var.project_name
  tags             = local.common_tags
}

# -----------------------------------------------------------------------------
# Compute Module - Gateway compute instances
# -----------------------------------------------------------------------------
module "compute" {
  source = "./modules/compute"

  compartment_ocid = var.compartment_ocid
  subnet_id        = module.network.private_subnet_id
  shape            = var.compute_shape
  ssh_public_key   = var.ssh_public_key
  instance_count   = var.compute_instance_count
  environment      = var.environment
  project_name     = var.project_name
  tags             = local.common_tags

  depends_on = [module.network]
}

# -----------------------------------------------------------------------------
# Database Module - Autonomous JSON Database (Serverless)
# -----------------------------------------------------------------------------
module "database" {
  source = "./modules/database"

  compartment_ocid         = var.compartment_ocid
  db_name                  = var.db_name
  cpu_core_count           = var.db_cpu_core_count
  data_storage_size_in_tbs = var.db_data_storage_size_in_tbs
  subnet_id                = module.network.private_subnet_id
  environment              = var.environment
  project_name             = var.project_name
  tags                     = local.common_tags

  depends_on = [module.network]
}

# -----------------------------------------------------------------------------
# Cache Module - OCI Cache with Redis
# -----------------------------------------------------------------------------
module "cache" {
  source = "./modules/cache"

  compartment_ocid = var.compartment_ocid
  subnet_id        = module.network.private_subnet_id
  node_count       = var.cache_node_count
  memory_in_gbs    = var.cache_memory_in_gbs
  environment      = var.environment
  project_name     = var.project_name
  tags             = local.common_tags

  depends_on = [module.network]
}

# -----------------------------------------------------------------------------
# OKE Module - Container Engine for Kubernetes
# -----------------------------------------------------------------------------
module "oke" {
  source = "./modules/oke"

  compartment_ocid   = var.compartment_ocid
  vcn_id             = module.network.vcn_id
  public_subnet_id   = module.network.public_subnet_id
  private_subnet_id  = module.network.private_subnet_id
  kubernetes_version = var.kubernetes_version
  node_shape         = var.oke_node_shape
  node_ocpus         = var.oke_node_ocpus
  node_memory_in_gbs = var.oke_node_memory_in_gbs
  node_count         = var.oke_node_count
  node_image_id      = var.oke_node_image_id
  ssh_public_key     = var.ssh_public_key
  environment        = var.environment
  project_name       = var.project_name
  tags               = local.common_tags

  depends_on = [module.network]
}

# -----------------------------------------------------------------------------
# Storage Module - Object Storage for audit logs
# -----------------------------------------------------------------------------
module "storage" {
  source = "./modules/storage"

  compartment_ocid = var.compartment_ocid
  bucket_name      = var.audit_bucket_name
  namespace        = var.object_storage_namespace
  environment      = var.environment
  project_name     = var.project_name
  tags             = local.common_tags
}
