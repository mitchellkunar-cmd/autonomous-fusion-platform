output "bucket_name" {
  description = "The name of the audit log Object Storage bucket."
  value       = oci_objectstorage_bucket.audit_logs.name
}

output "bucket_namespace" {
  description = "The Object Storage namespace of the bucket."
  value       = oci_objectstorage_bucket.audit_logs.namespace
}

output "bucket_id" {
  description = "The unique identifier of the bucket."
  value       = oci_objectstorage_bucket.audit_logs.bucket_id
}
