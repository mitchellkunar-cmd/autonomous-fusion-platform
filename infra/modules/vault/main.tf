locals {
  prefix = "${var.project_name}-${var.environment}"
}

# -----------------------------------------------------------------------------
# OCI Vault (KMS)
# -----------------------------------------------------------------------------
resource "oci_kms_vault" "main" {
  compartment_id = var.compartment_ocid
  display_name   = "${local.prefix}-${var.vault_name}"
  vault_type     = "DEFAULT"

  freeform_tags = merge(var.tags, {
    "Service" = "vault"
  })
}

# -----------------------------------------------------------------------------
# Master Encryption Key - AES 256-bit for data encryption
# -----------------------------------------------------------------------------
resource "oci_kms_key" "master_encryption_key" {
  compartment_id      = var.compartment_ocid
  display_name        = "${local.prefix}-master-key"
  management_endpoint = oci_kms_vault.main.management_endpoint

  key_shape {
    algorithm = "AES"
    length    = 32
  }

  protection_mode = "HSM"

  freeform_tags = merge(var.tags, {
    "Service" = "vault"
    "KeyType" = "master-encryption"
  })
}

# -----------------------------------------------------------------------------
# Signing Key - RSA for JWT and API signing
# -----------------------------------------------------------------------------
resource "oci_kms_key" "signing_key" {
  compartment_id      = var.compartment_ocid
  display_name        = "${local.prefix}-signing-key"
  management_endpoint = oci_kms_vault.main.management_endpoint

  key_shape {
    algorithm = "RSA"
    length    = 256
  }

  protection_mode = "HSM"

  freeform_tags = merge(var.tags, {
    "Service" = "vault"
    "KeyType" = "signing"
  })
}
