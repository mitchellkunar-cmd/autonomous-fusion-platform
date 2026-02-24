output "instance_ids" {
  description = "The OCIDs of the gateway compute instances."
  value       = oci_core_instance.gateway[*].id
}

output "private_ips" {
  description = "The private IP addresses of the gateway compute instances."
  value       = oci_core_instance.gateway[*].private_ip
}

output "display_names" {
  description = "The display names of the gateway compute instances."
  value       = oci_core_instance.gateway[*].display_name
}
