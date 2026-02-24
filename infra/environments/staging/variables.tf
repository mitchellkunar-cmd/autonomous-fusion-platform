variable "tenancy_ocid" {
  description = "The OCID of the OCI tenancy."
  type        = string
}

variable "compartment_ocid" {
  description = "The OCID of the compartment for staging environment resources."
  type        = string
}

variable "region" {
  description = "The OCI region to deploy staging resources in."
  type        = string
}

variable "ssh_public_key" {
  description = "The SSH public key for staging compute instance access."
  type        = string
  default     = ""
}

variable "object_storage_namespace" {
  description = "The Object Storage namespace for the tenancy."
  type        = string
}
