variable "compartment_ocid" {
  description = "The OCID of the compartment for network resources."
  type        = string
}

variable "vcn_cidr" {
  description = "The CIDR block for the Virtual Cloud Network."
  type        = string
  default     = "10.0.0.0/16"
}

variable "environment" {
  description = "The deployment environment name (dev, staging, prod)."
  type        = string
}

variable "project_name" {
  description = "The project name used for resource naming."
  type        = string
}

variable "tags" {
  description = "A map of freeform tags to apply to all network resources."
  type        = map(string)
  default     = {}
}
