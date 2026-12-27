output "container_app_endpoint" {
  description = "The endpoint for each Container App with ingress enabled."
  value = {
    for name, app in module.containerapps : name => app.container_app_endpoint
  }
}

output "postgres_serverid" {
  value = module.postgres.postgres_server_id
}

output "postgres_host_name" {
  value = module.postgres.postgres_host_name
}

output "aks_cluster_id" {
  description = "AKS cluster resource ID."
  value       = module.aks.id
}

output "aks_cluster_name" {
  description = "AKS cluster name."
  value       = module.aks.name
}

output "aks_oidc_issuer_url" {
  description = "AKS OIDC issuer URL for workload identity federation."
  value       = module.aks.oidc_issuer_url
}

output "aks_identity_type" {
  description = "Managed identity mode configured for the AKS control plane."
  value       = module.aks.identity_type
}

output "aks_identity_principal_id" {
  description = "Principal ID for the system-assigned AKS identity; null for user-assigned mode."
  value       = module.aks.identity_principal_id
}

# Example: map of subnet_name => subnet_id
output "all_subnet_ids" { #myvnet
  value = { for name, subnet in data.azurerm_subnet.all : name => subnet.id }
}