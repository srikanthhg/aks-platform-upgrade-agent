
module "aks" {
  source = "./aks"

  resource_group_name = var.resource_group_name
  location            = var.location
  name                = "aks-upgrade-agent"
  dns_prefix          = "aks-upgrade-agent"

  # Existing dedicated subnet for AKS nodes; provide its ID in terraform.tfvars.
  vnet_subnet_id = var.aks_subnet_id

  # Consumers can select SystemAssigned or UserAssigned in the root variables.
  identity_type = var.aks_identity_type
  identity_ids  = var.aks_user_assigned_identity_ids

  private_cluster_enabled = true
  local_account_disabled  = true
  sku_tier                = "Standard"

  default_node_pool_node_count = 2
  default_node_pool_min_count  = 2
  default_node_pool_max_count  = 5

  oidc_issuer_enabled       = true
  workload_identity_enabled = true
  azure_policy_enabled      = true

  tags = {
    environment = "dev"
    managed_by  = "terraform"
    workload    = "aks-platform-upgrade-agent"
  }
}

resource "azurerm_container_app_environment" "shared" {
  name                = var.container_app_environment_name
  resource_group_name = var.resource_group_name
  location            = var.location
}

module "container_apps" {
  for_each = var.container_apps
  source   = "./container_app module"

  resource_group_name              = var.resource_group_name
  container_app_environment_id     = azurerm_container_app_environment.shared.id
  container_app_name               = each.key
  app                              = each.value
  container_registry_server        = var.container_registry_server
  container_registry_username      = var.container_registry_username
  container_registry_password_name = var.container_registry_password_name
  secrets = {
    for secret_name in each.value.secret_names :
    secret_name => var.container_secrets[secret_name]
  }
}

# moved {
#   from = module.container_app.azurerm_container_app_environment.module
#   to   = azurerm_container_app_environment.shared
# }

# moved {
#   from = module.container_app.azurerm_container_app.module["frontend-ui"]
#   to   = module.container_apps["frontend-ui"].azurerm_container_app.module
# }

module "postgres" {
  source = "./postgres"
  postgres_server_name = "myaksupgrade"
  resource_group_name = "myRG"
  location = "eastus2"
  postgres_version = "18"
  virtual_network_name = "myRG-vnet"
  delegated_subnet_id = "/subscriptions/2cab150b-4433-4b0e-95a8-fabb980b3485/resourceGroups/myRG/providers/Microsoft.Network/virtualNetworks/myRG-vnet/subnets/default"
  private_dns_zone_name = "aksupgradeserver"
  postgres_public_network_access_enabled = false
  virtual_network_id = "/subscriptions/2cab150b-4433-4b0e-95a8-fabb980b3485/resourceGroups/myRG/providers/Microsoft.Network/virtualNetworks/myRG-vnet"
  postgres_zone = "1"
  postgres_storage_type = "Premium_LRS"
  postgres_active_directory_auth_enabled = true
  postgres_admin_username = "postgres"
  postgres_admin_password = "cscdcdcdscd"
  postgres_storage_mb = "32768"
  postgres_sku_name = "GP_Standard_D2ds_v6"
  identity = {
    type = "SystemAssigned"
  }

  private_endpoint_name = "myPostgresEndpoint"
  pe_subnet_id = "/subscriptions/2cab150b-4433-4b0e-95a8-fabb980b3485/resourceGroups/myRG/providers/Microsoft.Network/virtualNetworks/myRG-vnet/subnets/default2"
  private_service_connection_name = "myPostgresConnection"
  postgres_server_id = module.postgres.postgres_server_id
  subresource_names = ["postgresqlServer"]
  enable_private_endpoint = true
  postgres_dns_zone_group_name = "aksupgradeagent"
  is_manual_connection = false
}

module "openai" {
  source = "./openai"

  resource_group_name = var.resource_group_name
  location = var.location

  name = "aksupgradeagent"
  kind = "OpenAI"
  sku_name = "S0"
  custom_subdomain_name = "aksupgradeagent"
  rai_policy_name = "Microsoft.Default"
  identity = {
    type = "UserAssigned"
    identity_ids = ["/subscriptions/2cab150b-4433-4b0e-95a8-fabb980b3485/resourceGroups/myRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/myManagedIdentity-eastus"]
  }

  deployments = {
    "gpt-4-1" = {
      model_format  = "OpenAI"
      model_name    = "gpt-4.1"
      model_version = "2025-04-14"
      sku_name      = "Standard"
      capacity      = 1
    }
  }

  tags = {
    environment = "dev"
    managed_by  = "terraform"
  }
}
