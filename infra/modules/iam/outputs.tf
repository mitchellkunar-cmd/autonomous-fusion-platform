output "compute_dynamic_group_id" {
  description = "The OCID of the compute instances dynamic group."
  value       = oci_identity_dynamic_group.compute_instances.id
}

output "database_dynamic_group_id" {
  description = "The OCID of the database dynamic group."
  value       = oci_identity_dynamic_group.database_instances.id
}

output "oke_nodes_dynamic_group_id" {
  description = "The OCID of the OKE worker nodes dynamic group."
  value       = oci_identity_dynamic_group.oke_nodes.id
}

output "oke_nodes_dynamic_group_name" {
  description = "The name of the OKE worker nodes dynamic group."
  value       = oci_identity_dynamic_group.oke_nodes.name
}

output "admin_group_id" {
  description = "The OCID of the platform administrators group."
  value       = oci_identity_group.admins.id
}

output "admin_group_name" {
  description = "The name of the platform administrators group."
  value       = oci_identity_group.admins.name
}
