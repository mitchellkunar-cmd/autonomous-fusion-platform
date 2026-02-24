output "vault_id" {
  description = "The OCID of the OCI Vault."
  value       = oci_kms_vault.main.id
}

output "vault_management_endpoint" {
  description = "The management endpoint URL for the vault."
  value       = oci_kms_vault.main.management_endpoint
}

output "vault_crypto_endpoint" {
  description = "The crypto endpoint URL for the vault."
  value       = oci_kms_vault.main.crypto_endpoint
}

output "master_encryption_key_id" {
  description = "The OCID of the master encryption key."
  value       = oci_kms_key.master_encryption_key.id
}

output "signing_key_id" {
  description = "The OCID of the signing key."
  value       = oci_kms_key.signing_key.id
}
