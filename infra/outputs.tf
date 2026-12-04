output "vcn_id" {
  description = "The OCID of the Virtual Cloud Network."
  value       = module.network.vcn_id
}

output "gateway_ip" {
  description = "The public IP address of the internet gateway."
  value       = module.network.internet_gateway_ip
}

output "redis_endpoint" {
  description = "The primary endpoint for the OCI Redis cache cluster."
  value       = module.cache.redis_endpoint
}

output "adb_connection_string" {
  description = "The connection string for the Autonomous JSON Database."
  value       = module.database.connection_string
}

output "lb_ip" {
  description = "The public IP address of the load balancer subnet."
  value       = module.network.public_subnet_id
}

output "vault_id" {
  description = "The OCID of the OCI Vault."
  value       = module.vault.vault_id
}

output "audit_bucket" {
  description = "The name of the audit log Object Storage bucket."
  value       = module.storage.bucket_name
}

output "oke_cluster_id" {
  description = "The OCID of the OKE cluster."
  value       = module.oke.cluster_id
}

output "oke_cluster_endpoint" {
  description = "The Kubernetes API endpoint of the OKE cluster."
  value       = module.oke.cluster_endpoint
}

output "oke_node_pool_id" {
  description = "The OCID of the OKE node pool."
  value       = module.oke.node_pool_id
}

output "compute_instance_ids" {
  description = "The OCIDs of the provisioned compute instances."
  value       = module.compute.instance_ids
}

output "compute_private_ips" {
  description = "The private IP addresses of the compute instances."
  value       = module.compute.private_ips
}
