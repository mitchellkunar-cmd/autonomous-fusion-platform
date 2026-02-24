variable "compartment_ocid" {
  description = "The OCID of the compartment for the Redis cache cluster."
  type        = string
}

variable "subnet_id" {
  description = "The OCID of the subnet to place the Redis cache cluster in."
  type        = string
}

variable "node_count" {
  description = "The number of nodes in the Redis cache cluster."
  type        = number
  default     = 1
}

variable "memory_in_gbs" {
  description = "The amount of memory in GBs per cache node."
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
  description = "A map of freeform tags to apply to all cache resources."
  type        = map(string)
  default     = {}
}
