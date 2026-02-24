locals {
  prefix = "${var.project_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# Latest Oracle Linux 8 image
# -----------------------------------------------------------------------------
data "oci_core_images" "oracle_linux" {
  compartment_id           = var.compartment_ocid
  operating_system         = "Oracle Linux"
  operating_system_version = "8"
  shape                    = var.shape
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
}

# -----------------------------------------------------------------------------
# Availability Domains
# -----------------------------------------------------------------------------
data "oci_identity_availability_domains" "ads" {
  compartment_id = var.compartment_ocid
}

# -----------------------------------------------------------------------------
# Gateway Compute Instances
# -----------------------------------------------------------------------------
resource "oci_core_instance" "gateway" {
  count = var.instance_count

  compartment_id      = var.compartment_ocid
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[count.index % length(data.oci_identity_availability_domains.ads.availability_domains)].name
  display_name        = "${local.prefix}-gateway-${count.index + 1}"
  shape               = var.shape

  shape_config {
    ocpus         = var.ocpus
    memory_in_gbs = var.memory_in_gbs
  }

  create_vnic_details {
    subnet_id        = var.subnet_id
    display_name     = "${local.prefix}-gateway-vnic-${count.index + 1}"
    assign_public_ip = false
    hostname_label   = "gateway${count.index + 1}"
  }

  source_details {
    source_type             = "image"
    source_id               = data.oci_core_images.oracle_linux.images[0].id
    boot_volume_size_in_gbs = var.boot_volume_size_in_gbs
  }

  metadata = {
    ssh_authorized_keys = var.ssh_public_key
    user_data = base64encode(<<-EOF
      #!/bin/bash
      # Bootstrap script for gateway instances
      yum update -y
      yum install -y docker
      systemctl enable docker
      systemctl start docker
    EOF
    )
  }

  freeform_tags = merge(var.tags, {
    "Role" = "gateway"
  })

  lifecycle {
    ignore_changes = [
      source_details[0].source_id,
    ]
  }
}
