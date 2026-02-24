output "redis_cluster_id" {
  description = "The OCID of the Redis cache cluster."
  value       = oci_redis_redis_cluster.main.id
}

output "redis_endpoint" {
  description = "The primary endpoint for connecting to the Redis cache cluster."
  value       = oci_redis_redis_cluster.main.primary_endpoint_ip_address
}

output "redis_port" {
  description = "The port number for the Redis cache cluster."
  value       = 6379
}
