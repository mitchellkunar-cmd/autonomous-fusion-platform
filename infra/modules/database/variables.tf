variable "compartment_ocid" {
  description = "The OCID of the compartment for the Autonomous Database."
  type        = string
}

variable "db_name" {
  description = "The database name. Must begin with a letter and contain only alphanumeric characters."
  type        = string
  default     = "afpdb"
}

variable "cpu_core_count" {
  description = "The number of OCPU cores to allocate to the Autonomous Database."
  type        = number
  default     = 1
}

variable "data_storage_size_in_tbs" {
  description = "The size of the data storage in terabytes."
  type        = number
  default     = 1
}

variable "subnet_id" {
  description = "The OCID of the subnet for private endpoint access."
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
  description = "A map of freeform tags to apply to all database resources."
  type        = map(string)
  default     = {}
}
