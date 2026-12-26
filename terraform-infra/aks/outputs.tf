output "id" {
  description = "AKS cluster resource ID."
  value       = azurerm_kubernetes_cluster.this.id
}

output "name" {
  description = "AKS cluster name."
  value       = azurerm_kubernetes_cluster.this.name
}

output "node_resource_group" {
  description = "Managed resource group created by AKS."
  value       = azurerm_kubernetes_cluster.this.node_resource_group
}

output "oidc_issuer_url" {
  description = "OIDC issuer URL used for workload identity federation."
  value       = azurerm_kubernetes_cluster.this.oidc_issuer_url
}

output "kubelet_identity_object_id" {
  description = "Object ID of the AKS kubelet managed identity."
  value       = try(azurerm_kubernetes_cluster.this.kubelet_identity[0].object_id, null)
}

output "identity_type" {
  description = "Managed identity mode configured for the AKS control plane."
  value       = azurerm_kubernetes_cluster.this.identity[0].type
}

output "identity_principal_id" {
  description = "Principal ID for the system-assigned AKS identity; null for user-assigned mode."
  value       = try(azurerm_kubernetes_cluster.this.identity[0].principal_id, null)
}

output "identity_ids" {
  description = "User-assigned identity resource IDs attached to the AKS control plane."
  value       = try(azurerm_kubernetes_cluster.this.identity[0].identity_ids, [])
}
