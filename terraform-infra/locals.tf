locals {
  backend_api_host                    = trimprefix(module.containerapps["backend-api"].container_app_endpoint, "https://")
  postgres_active_directory_tenant_id = data.azuread_service_principal.example.application_tenant_id
  postgres_entra_administrator = {
    object_id      = data.azurerm_user_assigned_identity.example.principal_id
    principal_name = data.azurerm_user_assigned_identity.example.name
    principal_type = "ServicePrincipal"
  }
  openai_identity = {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [ data.azurerm_user_assigned_identity.example.id ]
  }
  user_assigned_managed_identity = [data.azurerm_user_assigned_identity.example.id]
}
