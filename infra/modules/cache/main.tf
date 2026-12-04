locals {
  prefix = "${var.project_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# OCI Cache with Redis
# -----------------------------------------------------------------------------
resource "oci_redis_redis_cluster" "main" {
  compartment_id = var.compartment_ocid
  display_name   = "${local.prefix}-redis"
  subnet_id      = var.subnet_id

  node_count         = var.node_count
  node_memory_in_gbs = var.memory_in_gbs

  # Use Redis 7.0 for latest features
  software_version = "V7_0_5"

  freeform_tags = merge(var.tags, {
    "Service" = "cache"
  })
}
