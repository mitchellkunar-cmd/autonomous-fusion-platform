variable "compartment_ocid" {
  description = "The OCID of the compartment for Object Storage resources."
  type        = string
}

variable "bucket_name" {
  description = "The name of the Object Storage bucket for audit logs."
  type        = string
  default     = "afp-audit-logs"
}

variable "namespace" {
  description = "The Object Storage namespace for the tenancy."
  type        = string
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
  description = "A map of freeform tags to apply to all storage resources."
  type        = map(string)
  default     = {}
}
