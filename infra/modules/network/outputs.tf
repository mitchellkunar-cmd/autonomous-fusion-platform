output "vcn_id" {
  description = "The OCID of the Virtual Cloud Network."
  value       = oci_core_vcn.main.id
}

output "public_subnet_id" {
  description = "The OCID of the public subnet (for load balancers)."
  value       = oci_core_subnet.public.id
}

output "private_subnet_id" {
  description = "The OCID of the private subnet (for compute, database, cache)."
  value       = oci_core_subnet.private.id
}

output "internet_gateway_ip" {
  description = "The OCID of the internet gateway."
  value       = oci_core_internet_gateway.main.id
}

output "nat_gateway_id" {
  description = "The OCID of the NAT gateway."
  value       = oci_core_nat_gateway.main.id
}

output "public_security_list_id" {
  description = "The OCID of the public subnet security list."
  value       = oci_core_security_list.public.id
}

output "private_security_list_id" {
  description = "The OCID of the private subnet security list."
  value       = oci_core_security_list.private.id
}
