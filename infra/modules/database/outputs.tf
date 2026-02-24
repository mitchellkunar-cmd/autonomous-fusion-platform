output "autonomous_database_id" {
  description = "The OCID of the Autonomous JSON Database."
  value       = oci_database_autonomous_database.main.id
}

output "connection_string" {
  description = "The connection string for the Autonomous JSON Database."
  value       = oci_database_autonomous_database.main.connection_strings[0].all_connection_strings["HIGH"]
}

output "db_name" {
  description = "The database name."
  value       = oci_database_autonomous_database.main.db_name
}

output "private_endpoint" {
  description = "The private endpoint URL for the database."
  value       = oci_database_autonomous_database.main.private_endpoint
}
