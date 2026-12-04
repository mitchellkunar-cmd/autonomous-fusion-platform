variable "tenancy_ocid" {
  description = "The OCID of the OCI tenancy."
  type        = string
}

variable "compartment_ocid" {
  description = "The OCID of the compartment where all resources will be created."
  type        = string
}

variable "region" {
  description = "The OCI region to deploy resources in (e.g., us-ashburn-1)."
  type        = string
}

variable "environment" {
  description = "The deployment environment name (dev, staging, prod)."
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "project_name" {
  description = "The name of the project, used for resource naming and tagging."
  type        = string
  default     = "autonomous-fusion-platform"
}

variable "vcn_cidr" {
  description = "The CIDR block for the Virtual Cloud Network."
  type        = string
  default     = "10.0.0.0/16"
}

variable "compute_shape" {
  description = "The OCI compute instance shape for gateway nodes."
  type        = string
  default     = "VM.Standard.E5.Flex"
}

variable "compute_instance_count" {
  description = "The number of compute instances to provision for the gateway."
  type        = number
  default     = 2
}

variable "ssh_public_key" {
  description = "The SSH public key for compute instance access."
  type        = string
  default     = ""
}

variable "db_name" {
  description = "The display name for the Autonomous JSON Database."
  type        = string
  default     = "afpdb"
}

variable "db_cpu_core_count" {
  description = "The number of OCPU cores for the Autonomous Database."
  type        = number
  default     = 1
}

variable "db_data_storage_size_in_tbs" {
  description = "The data storage size in terabytes for the Autonomous Database."
  type        = number
  default     = 1
}

variable "cache_node_count" {
  description = "The number of Redis cache nodes."
  type        = number
  default     = 1
}

variable "cache_memory_in_gbs" {
  description = "The memory allocation in GBs per Redis cache node."
  type        = number
  default     = 2
}

variable "kubernetes_version" {
  description = "The Kubernetes version for the OKE cluster."
  type        = string
  default     = "v1.34.2"
}

variable "oke_node_shape" {
  description = "The compute shape for OKE worker nodes."
  type        = string
  default     = "VM.Standard.E5.Flex"
}

variable "oke_node_ocpus" {
  description = "The number of OCPUs per OKE worker node."
  type        = number
  default     = 1
}

variable "oke_node_memory_in_gbs" {
  description = "The memory in GBs per OKE worker node."
  type        = number
  default     = 16
}

variable "oke_node_count" {
  description = "The number of OKE worker nodes."
  type        = number
  default     = 2
}

variable "oke_node_image_id" {
  description = "The OCID of the OKE-optimized OS image for worker nodes."
  type        = string
}

variable "audit_bucket_name" {
  description = "The name of the Object Storage bucket for audit logs."
  type        = string
  default     = "afp-audit-logs"
}

variable "object_storage_namespace" {
  description = "The Object Storage namespace for the tenancy."
  type        = string
  default     = ""
}

variable "vault_name" {
  description = "The display name for the OCI Vault (KMS)."
  type        = string
  default     = "afp-vault"
}
