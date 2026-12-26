output "postgres_host_name" {
  value = azurerm_postgresql_flexible_server.example.name
}

output "postgres_server_id" {
  value = azurerm_postgresql_flexible_server.example.id
}