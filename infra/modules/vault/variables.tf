variable "compartment_ocid" {
  description = "The OCID of the compartment for the OCI Vault."
  type        = string
}

variable "vault_name" {
  description = "The display name for the OCI Vault."
  type        = string
  default     = "afp-vault"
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
  description = "A map of freeform tags to apply to all vault resources."
  type        = map(string)
  default     = {}
}
