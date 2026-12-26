output "container_app_endpoint" {
  description = "The endpoint of the container app."
  value       = try(azurerm_container_app.module.ingress[0].fqdn, null)
}