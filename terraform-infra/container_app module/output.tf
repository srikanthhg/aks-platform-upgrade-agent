output "container_app_endpoint" {
  description = "The endpoint of the container app."
  value       = try(azurerm_container_app.module.ingress[0].fqdn, null)
}
output "identity_principal_id" {
  description = "System-assigned Container App identity principal ID, when present."
  value       = try(azurerm_container_app.module.identity[0].principal_id, null)
}
