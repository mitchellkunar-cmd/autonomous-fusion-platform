locals {
  prefix = "${var.project_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# Virtual Cloud Network
# -----------------------------------------------------------------------------
resource "oci_core_vcn" "main" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = [var.vcn_cidr]
  display_name   = "${local.prefix}-vcn"
  dns_label      = replace(var.environment, "-", "")

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Internet Gateway (for public subnet / LB)
# -----------------------------------------------------------------------------
resource "oci_core_internet_gateway" "main" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-igw"
  enabled        = true

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# NAT Gateway (for private subnet egress)
# -----------------------------------------------------------------------------
resource "oci_core_nat_gateway" "main" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-natgw"

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Service Gateway (for OCI service access from private subnet)
# -----------------------------------------------------------------------------
data "oci_core_services" "all" {}

resource "oci_core_service_gateway" "main" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-sgw"

  services {
    service_id = data.oci_core_services.all.services[0].id
  }

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Route Table - Public Subnet
# -----------------------------------------------------------------------------
resource "oci_core_route_table" "public" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-public-rt"

  route_rules {
    network_entity_id = oci_core_internet_gateway.main.id
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    description       = "Route all traffic to internet gateway"
  }

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Route Table - Private Subnet
# -----------------------------------------------------------------------------
resource "oci_core_route_table" "private" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-private-rt"

  route_rules {
    network_entity_id = oci_core_nat_gateway.main.id
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    description       = "Route internet-bound traffic through NAT gateway"
  }

  route_rules {
    network_entity_id = oci_core_service_gateway.main.id
    destination       = data.oci_core_services.all.services[0].cidr_block
    destination_type  = "SERVICE_CIDR_BLOCK"
    description       = "Route OCI service traffic through service gateway"
  }

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Security List - Public Subnet (Load Balancer only)
# -----------------------------------------------------------------------------
resource "oci_core_security_list" "public" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-public-sl"

  # Allow inbound HTTPS
  ingress_security_rules {
    protocol    = "6" # TCP
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow inbound HTTPS from anywhere"

    tcp_options {
      min = 443
      max = 443
    }
  }

  # Allow inbound HTTP (redirect to HTTPS)
  ingress_security_rules {
    protocol    = "6"
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow inbound HTTP from anywhere (for HTTPS redirect)"

    tcp_options {
      min = 80
      max = 80
    }
  }

  # Allow inbound Kubernetes API (OKE public endpoint)
  ingress_security_rules {
    protocol    = "6"
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow inbound Kubernetes API access"

    tcp_options {
      min = 6443
      max = 6443
    }
  }

  # Allow OKE control plane communication
  ingress_security_rules {
    protocol    = "6"
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow OKE control plane communication"

    tcp_options {
      min = 12250
      max = 12250
    }
  }

  # Allow all egress
  egress_security_rules {
    protocol         = "all"
    destination      = "0.0.0.0/0"
    destination_type = "CIDR_BLOCK"
    description      = "Allow all outbound traffic"
  }

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Security List - Private Subnet (compute, database, cache)
# -----------------------------------------------------------------------------
resource "oci_core_security_list" "private" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "${local.prefix}-private-sl"

  # Allow traffic from public subnet (LB to compute)
  ingress_security_rules {
    protocol    = "6"
    source      = cidrsubnet(var.vcn_cidr, 8, 0)
    source_type = "CIDR_BLOCK"
    description = "Allow traffic from public subnet to application port"

    tcp_options {
      min = 8080
      max = 8080
    }
  }

  # Allow SSH from within VCN (bastion access)
  ingress_security_rules {
    protocol    = "6"
    source      = var.vcn_cidr
    source_type = "CIDR_BLOCK"
    description = "Allow SSH from within VCN"

    tcp_options {
      min = 22
      max = 22
    }
  }

  # Allow intra-subnet communication
  ingress_security_rules {
    protocol    = "all"
    source      = cidrsubnet(var.vcn_cidr, 8, 1)
    source_type = "CIDR_BLOCK"
    description = "Allow all traffic within private subnet"
  }

  # Allow Kubernetes API to worker node communication (kubelet, metrics)
  ingress_security_rules {
    protocol    = "6"
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow K8s API server to worker node communication"

    tcp_options {
      min = 10250
      max = 10250
    }
  }

  # Allow OKE control plane to worker nodes
  ingress_security_rules {
    protocol    = "6"
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow OKE control plane to worker node communication"

    tcp_options {
      min = 12250
      max = 12250
    }
  }

  # Allow NodePort services
  ingress_security_rules {
    protocol    = "6"
    source      = cidrsubnet(var.vcn_cidr, 8, 0)
    source_type = "CIDR_BLOCK"
    description = "Allow NodePort service access from public subnet"

    tcp_options {
      min = 30000
      max = 32767
    }
  }

  # Allow ICMP for path discovery
  ingress_security_rules {
    protocol    = "1"
    source      = "0.0.0.0/0"
    source_type = "CIDR_BLOCK"
    description = "Allow ICMP for path discovery"
  }

  # Allow all egress
  egress_security_rules {
    protocol         = "all"
    destination      = "0.0.0.0/0"
    destination_type = "CIDR_BLOCK"
    description      = "Allow all outbound traffic"
  }

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Public Subnet (Load Balancer)
# -----------------------------------------------------------------------------
resource "oci_core_subnet" "public" {
  compartment_id             = var.compartment_ocid
  vcn_id                     = oci_core_vcn.main.id
  cidr_block                 = cidrsubnet(var.vcn_cidr, 8, 0)
  display_name               = "${local.prefix}-public-subnet"
  dns_label                  = "pub"
  prohibit_public_ip_on_vnic = false
  route_table_id             = oci_core_route_table.public.id
  security_list_ids          = [oci_core_security_list.public.id]

  freeform_tags = var.tags
}

# -----------------------------------------------------------------------------
# Private Subnet (Compute, Database, Cache)
# -----------------------------------------------------------------------------
resource "oci_core_subnet" "private" {
  compartment_id             = var.compartment_ocid
  vcn_id                     = oci_core_vcn.main.id
  cidr_block                 = cidrsubnet(var.vcn_cidr, 8, 1)
  display_name               = "${local.prefix}-private-subnet"
  dns_label                  = "priv"
  prohibit_public_ip_on_vnic = true
  route_table_id             = oci_core_route_table.private.id
  security_list_ids          = [oci_core_security_list.private.id]

  freeform_tags = var.tags
}
