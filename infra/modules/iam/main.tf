locals {
  prefix = "${var.project_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# Dynamic Group - Compute instances in the compartment
# -----------------------------------------------------------------------------
resource "oci_identity_dynamic_group" "compute_instances" {
  compartment_id = var.tenancy_ocid
  name           = "${local.prefix}-compute-dg"
  description    = "Dynamic group for ${var.project_name} compute instances in ${var.environment}"

  matching_rule = "ALL {instance.compartment.id = '${var.compartment_ocid}'}"

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Dynamic Group - Autonomous Database instances
# -----------------------------------------------------------------------------
resource "oci_identity_dynamic_group" "database_instances" {
  compartment_id = var.tenancy_ocid
  name           = "${local.prefix}-database-dg"
  description    = "Dynamic group for ${var.project_name} database resources in ${var.environment}"

  matching_rule = "ALL {resource.type = 'autonomousdatabase', resource.compartment.id = '${var.compartment_ocid}'}"

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Policy - Compute instances can read secrets from Vault
# -----------------------------------------------------------------------------
resource "oci_identity_policy" "compute_vault_access" {
  compartment_id = var.compartment_ocid
  name           = "${local.prefix}-compute-vault-policy"
  description    = "Allow compute instances to read secrets from OCI Vault"

  statements = [
    "Allow dynamic-group ${oci_identity_dynamic_group.compute_instances.name} to read secret-family in compartment id ${var.compartment_ocid}",
    "Allow dynamic-group ${oci_identity_dynamic_group.compute_instances.name} to use keys in compartment id ${var.compartment_ocid}",
  ]

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Policy - Compute instances can write to Object Storage (audit logs)
# -----------------------------------------------------------------------------
resource "oci_identity_policy" "compute_storage_access" {
  compartment_id = var.compartment_ocid
  name           = "${local.prefix}-compute-storage-policy"
  description    = "Allow compute instances to write audit logs to Object Storage"

  statements = [
    "Allow dynamic-group ${oci_identity_dynamic_group.compute_instances.name} to manage objects in compartment id ${var.compartment_ocid}",
    "Allow dynamic-group ${oci_identity_dynamic_group.compute_instances.name} to read buckets in compartment id ${var.compartment_ocid}",
  ]

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Policy - Compute instances can connect to Autonomous Database
# -----------------------------------------------------------------------------
resource "oci_identity_policy" "compute_database_access" {
  compartment_id = var.compartment_ocid
  name           = "${local.prefix}-compute-db-policy"
  description    = "Allow compute instances to connect to Autonomous Database"

  statements = [
    "Allow dynamic-group ${oci_identity_dynamic_group.compute_instances.name} to use autonomous-databases in compartment id ${var.compartment_ocid}",
  ]

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Policy - Compute instances can use Redis cache
# -----------------------------------------------------------------------------
resource "oci_identity_policy" "compute_cache_access" {
  compartment_id = var.compartment_ocid
  name           = "${local.prefix}-compute-cache-policy"
  description    = "Allow compute instances to use OCI Cache with Redis"

  statements = [
    "Allow dynamic-group ${oci_identity_dynamic_group.compute_instances.name} to use redis-clusters in compartment id ${var.compartment_ocid}",
  ]

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Group - Platform administrators
# -----------------------------------------------------------------------------
resource "oci_identity_group" "admins" {
  compartment_id = var.tenancy_ocid
  name           = "${local.prefix}-admins"
  description    = "Administrators for the ${var.project_name} platform in ${var.environment}"

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Policy - Admin group full access to compartment
# -----------------------------------------------------------------------------
resource "oci_identity_policy" "admin_access" {
  compartment_id = var.compartment_ocid
  name           = "${local.prefix}-admin-policy"
  description    = "Allow platform admins to manage all resources in the compartment"

  statements = [
    "Allow group ${oci_identity_group.admins.name} to manage all-resources in compartment id ${var.compartment_ocid}",
  ]

  freeform_tags = var.tags
}
