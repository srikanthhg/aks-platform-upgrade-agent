output "id" {
  description = "Private endpoint resource ID, or null when disabled."
  value       = try(azurerm_private_endpoint.this[0].id, null)
}

output "private_ip_addresses" {
  description = "Private IP addresses allocated to the endpoint."
  value       = try(azurerm_private_endpoint.this[0].private_service_connection[0].private_ip_address, null)
}
