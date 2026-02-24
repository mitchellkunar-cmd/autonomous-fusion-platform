variable "compartment_ocid" {
  description = "The OCID of the compartment for compute resources."
  type        = string
}

variable "subnet_id" {
  description = "The OCID of the subnet to place compute instances in."
  type        = string
}

variable "shape" {
  description = "The OCI compute instance shape (e.g., VM.Standard.E4.Flex)."
  type        = string
  default     = "VM.Standard.E4.Flex"
}

variable "ssh_public_key" {
  description = "The SSH public key for instance access."
  type        = string
  default     = ""
}

variable "instance_count" {
  description = "The number of compute instances to provision."
  type        = number
  default     = 2
}

variable "environment" {
  description = "The deployment environment name."
  type        = string
}

variable "project_name" {
  description = "The project name used for resource naming."
  type        = string
}

variable "tags" {
  description = "A map of freeform tags to apply to all compute resources."
  type        = map(string)
  default     = {}
}

variable "ocpus" {
  description = "The number of OCPUs for flex shapes."
  type        = number
  default     = 1
}

variable "memory_in_gbs" {
  description = "The amount of memory in GBs for flex shapes."
  type        = number
  default     = 16
}

variable "boot_volume_size_in_gbs" {
  description = "The size of the boot volume in GBs."
  type        = number
  default     = 50
}
