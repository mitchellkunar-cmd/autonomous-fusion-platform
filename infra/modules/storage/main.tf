locals {
  prefix      = "${var.project_name}-${var.environment}"
  bucket_name = "${var.bucket_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# Object Storage Bucket for Audit Logs
# -----------------------------------------------------------------------------
resource "oci_objectstorage_bucket" "audit_logs" {
  compartment_id = var.compartment_ocid
  namespace      = var.namespace
  name           = local.bucket_name
  access_type    = "NoPublicAccess"

  # Enable versioning for audit trail integrity
  versioning = "Enabled"

  # Storage tier
  storage_tier = "Standard"

  # Auto-tiering for cost optimization
  auto_tiering = "InfrequentAccess"

  freeform_tags = merge(var.tags, {
    "Service" = "audit-storage"
  })
}

# -----------------------------------------------------------------------------
# Lifecycle Policy - Move old logs to Archive after 90 days, delete after 365
# -----------------------------------------------------------------------------
resource "oci_objectstorage_object_lifecycle_policy" "audit_lifecycle" {
  namespace  = var.namespace
  bucket     = oci_objectstorage_bucket.audit_logs.name

  rules {
    name        = "archive-old-logs"
    action      = "ARCHIVE"
    time_amount = 90
    time_unit   = "DAYS"
    is_enabled  = true
    target      = "objects"
  }

  rules {
    name        = "delete-expired-logs"
    action      = "DELETE"
    time_amount = 365
    time_unit   = "DAYS"
    is_enabled  = true
    target      = "objects"
  }
}
