locals {
  prefix = "${var.project_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# Autonomous JSON Database (Serverless)
# -----------------------------------------------------------------------------
resource "oci_database_autonomous_database" "main" {
  compartment_id = var.compartment_ocid
  display_name   = "${local.prefix}-adb"
  db_name        = replace("${var.db_name}${var.environment}", "-", "")

  # Serverless deployment with JSON workload type
  db_workload                         = "AJD"
  is_dedicated                        = false
  cpu_core_count                      = var.cpu_core_count
  data_storage_size_in_tbs            = var.data_storage_size_in_tbs
  is_auto_scaling_enabled             = true
  is_auto_scaling_for_storage_enabled = true

  # Private endpoint configuration
  subnet_id = var.subnet_id

  # Security settings
  is_mtls_connection_required = true
  license_model               = "LICENSE_INCLUDED"

  # Backup and maintenance
  is_local_data_guard_enabled = var.environment == "prod" ? true : false

  freeform_tags = merge(var.tags, {
    "Service" = "database"
  })

  lifecycle {
    ignore_changes = [
      # Admin password is managed outside Terraform
      admin_password,
    ]
  }
}
