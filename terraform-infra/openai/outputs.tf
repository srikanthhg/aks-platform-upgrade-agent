
output "id" {
  description = "Cognitive Services account resource ID"
  value       = azurerm_cognitive_account.this.id
}

output "name" {
  description = "Cognitive Services account name"
  value       = azurerm_cognitive_account.this.name
}

output "endpoint" {
  description = "Cognitive Services endpoint"
  value       = azurerm_cognitive_account.this.endpoint
}

output "kind" {
  description = "Cognitive Services account kind"
  value       = azurerm_cognitive_account.this.kind
}

output "sku_name" {
  description = "Cognitive Services account SKU"
  value       = azurerm_cognitive_account.this.sku_name
}

output "principal_id" {
  description = "System-assigned managed identity principal ID"
  value       = try(azurerm_cognitive_account.this.identity[0].principal_id, null)
}

output "tenant_id" {
  description = "Managed identity tenant ID"
  value       = try(azurerm_cognitive_account.this.identity[0].tenant_id, null)
}

output "deployment_ids" {
  description = "Model deployment resource IDs"
  value = {
    for name, deployment in azurerm_cognitive_deployment.this :
    name => deployment.id
  }
}

output "deployment_names" {
  description = "Model deployment names"
  value       = keys(azurerm_cognitive_deployment.this)
}
