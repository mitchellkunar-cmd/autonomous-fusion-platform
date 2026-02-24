variable "compartment_ocid" {
  description = "The OCID of the compartment for IAM resources."
  type        = string
}

variable "tenancy_ocid" {
  description = "The OCID of the OCI tenancy."
  type        = string
}

variable "project_name" {
  description = "The project name used for resource naming and policy scoping."
  type        = string
}

variable "environment" {
  description = "The deployment environment name."
  type        = string
}

variable "tags" {
  description = "A map of freeform tags to apply to all IAM resources."
  type        = map(string)
  default     = {}
}
