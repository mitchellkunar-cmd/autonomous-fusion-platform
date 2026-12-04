output "cluster_id" {
  description = "The OCID of the OKE cluster."
  value       = oci_containerengine_cluster.main.id
}

output "cluster_endpoint" {
  description = "The Kubernetes API endpoint of the OKE cluster."
  value       = oci_containerengine_cluster.main.endpoints[0].kubernetes
}

output "cluster_name" {
  description = "The name of the OKE cluster."
  value       = oci_containerengine_cluster.main.name
}

output "node_pool_id" {
  description = "The OCID of the OKE node pool."
  value       = oci_containerengine_node_pool.workers.id
}
