output "postgres_host_name" {
  description = "PostgreSQL server FQDN."
  value       = azurerm_postgresql_flexible_server.this.fqdn
}

output "postgres_server_id" {
  description = "PostgreSQL Flexible Server resource ID."
  value       = azurerm_postgresql_flexible_server.this.id
}

output "private_dns_zone_id" {
  description = "Private DNS zone resource ID."
  value       = azurerm_private_dns_zone.this.id
}

output "private_endpoint_id" {
  description = "PostgreSQL private endpoint resource ID, when enabled."
  value       = try(azurerm_private_endpoint.this[0].id, null)
}

output "application_database_name" {
  description = "Name of the application database."
  value       = azurerm_postgresql_flexible_server_database.application.name
}
