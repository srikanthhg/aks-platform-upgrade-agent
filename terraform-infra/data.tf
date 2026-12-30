data "azuread_service_principal" "example" {
  display_name = "GitHub app"
}


data "azurerm_virtual_network" "example" { # eastus2
  name                = var.postgres_virtual_network_name
  resource_group_name = var.resource_group_name
}

data "azurerm_virtual_network" "example2" { # eastus
  name                = "myvnet"
  resource_group_name = var.resource_group_name
}

data "azurerm_user_assigned_identity" "example" {
  name                = var.common_managed_identity_name
  resource_group_name = var.resource_group_name
}

data "azurerm_subnet" "example" {
  name                 = var.postgres_delegated_subnet_name
  virtual_network_name = data.azurerm_virtual_network.example.name
  resource_group_name  = var.resource_group_name
}

data "azurerm_subnet" "all_subnets" { # myvnet subnets
  for_each             = toset(data.azurerm_virtual_network.example2.subnets)
  name                 = each.value
  virtual_network_name = data.azurerm_virtual_network.example2.name
  resource_group_name  = var.resource_group_name
}
data "azurerm_eastus2_subnets" "all_subnets" {
 for_each             = toset(data.azurerm_virtual_network.example.subnets)
  name                 = each.value
  virtual_network_name = data.azurerm_virtual_network.example.name
  resource_group_name  = var.resource_group_name
}

data "azurerm_container_registry" "this" {
  name                = var.acr_name
  resource_group_name = var.resource_group_name
}

data "azurerm_key_vault" "example" {
  name                = var.key_vault_name
  resource_group_name = var.resource_group_name
}

data "azurerm_key_vault_secret" "postgres_admin_password" {
  name         = "postgres-admin-password"
  key_vault_id = data.azurerm_key_vault.example.id
  depends_on = [ azurerm_role_assignment.keyvault ]
}