variable "compartment_ocid" {
  description = "The OCID of the compartment for OKE resources."
  type        = string
}

variable "vcn_id" {
  description = "The OCID of the VCN for the OKE cluster."
  type        = string
}

variable "public_subnet_id" {
  description = "The OCID of the public subnet for the K8s API endpoint."
  type        = string
}

variable "private_subnet_id" {
  description = "The OCID of the private subnet for worker nodes."
  type        = string
}

variable "kubernetes_version" {
  description = "The Kubernetes version for the OKE cluster."
  type        = string
  default     = "v1.34.2"
}

variable "node_shape" {
  description = "The compute shape for OKE worker nodes."
  type        = string
  default     = "VM.Standard.E5.Flex"
}

variable "node_ocpus" {
  description = "The number of OCPUs per worker node (for flex shapes)."
  type        = number
  default     = 1
}

variable "node_memory_in_gbs" {
  description = "The memory in GBs per worker node (for flex shapes)."
  type        = number
  default     = 16
}

variable "node_count" {
  description = "The number of worker nodes in the node pool."
  type        = number
  default     = 2
}

variable "node_image_id" {
  description = "The OCID of the OKE-optimized OS image for worker nodes."
  type        = string
}

variable "ssh_public_key" {
  description = "The SSH public key for worker node access."
  type        = string
  default     = ""
}

variable "environment" {
  description = "The deployment environment name."
  type        = string
}

variable "project_name" {
  description = "The project name for resource naming."
  type        = string
}

variable "tags" {
  description = "A map of freeform tags to apply to OKE resources."
  type        = map(string)
  default     = {}
}
