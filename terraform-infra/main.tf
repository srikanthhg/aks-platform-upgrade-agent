resource "azurerm_container_app_environment" "shared" {
  name                           = var.container_app_environment_name
  resource_group_name            = var.resource_group_name
  location                       = var.location
  infrastructure_subnet_id       = data.azurerm_subnet.all_subnets[var.aca_subnet_name].id
  internal_load_balancer_enabled = var.container_app_environment_internal_load_balancer_enabled
  zone_redundancy_enabled        = var.container_app_environment_zone_redundancy_enabled

  workload_profile {
    name                  = var.container_app_environment_workload_profile_name
    workload_profile_type = var.container_app_environment_workload_profile_type
  }
}

module "containerapps" {
  for_each   = var.container_apps
  source     = "./container_app module"
  depends_on = [module.postgres, azurerm_role_assignment.acr_pull, module.openai] # database and pull access must exist first

  resource_group_name          = var.resource_group_name
  container_app_environment_id = azurerm_container_app_environment.shared.id
  container_app_name           = each.key

  app = merge(each.value, {
    image = "${data.azurerm_container_registry.this.login_server}/${each.value.image}"
    environment_variables = merge(
      each.value.environment_variables,
      contains(["backend-api", "background-worker"], each.key) ? {
        POSTGRES_HOST           = module.postgres.postgres_host_name
        POSTGRES_PORT           = "5432"
        POSTGRES_DB             = var.postgres_app_database
        POSTGRES_USER           = var.postgres_app_username
        POSTGRES_AUTH_MODE      = var.postgres_app_auth_mode
        POSTGRES_SSLMODE        = "require"
        AZURE_OPENAI_ENDPOINT   = module.openai.endpoint
        AZURE_OPENAI_DEPLOYMENT = var.openai_deployment_name
        AZURE_OPENAI_AUTH_MODE  = var.openai_auth_mode
        AZURE_SUBSCRIPTION_ID   = var.azure_subscription_id
        ALLOW_REAL_UPGRADES     = "false"
        DEFAULT_DRY_RUN         = "true"
        AI_ADVISOR_ENABLED      = "true"
      } : {},
      var.azure_managed_identity_client_id != null ? { AZURE_MANAGED_IDENTITY_CLIENT_ID = var.azure_managed_identity_client_id } : {},
      each.key == "background-worker" ? { AZURE_AUTH_MODE = "managed_identity" } : {},
      each.key == "backend-api" ? { CORS_ALLOWED_ORIGINS = coalesce(var.cors_allowed_origins, "https://frontend-ui.${azurerm_container_app_environment.shared.default_domain}") } : {},
      each.key == "frontend-ui" ? { BACKEND_API_HOST = "backend-api.internal.${azurerm_container_app_environment.shared.default_domain}" } : {}
    )
    secret_environment_variables = merge(
      each.value.secret_environment_variables,
      contains(["backend-api", "background-worker"], each.key) && var.postgres_app_auth_mode == "password" ? { POSTGRES_PASSWORD = "postgres-password" } : {},
      contains(["backend-api", "background-worker"], each.key) && var.openai_auth_mode == "api_key" ? { AZURE_OPENAI_API_KEY = "azure-openai-api-key" } : {}
    )
    secret_names = setunion(
      each.value.secret_names,
      contains(["backend-api", "background-worker"], each.key) && var.postgres_app_auth_mode == "password" ? ["postgres-password"] : [],
      contains(["backend-api", "background-worker"], each.key) && var.openai_auth_mode == "api_key" ? ["azure-openai-api-key"] : []
    )
  })

  # The system identity is used for Azure access; the shared user identity only pulls images from ACR.
  identity = {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.example.id]
  }
  container_registry_server   = data.azurerm_container_registry.this.login_server
  container_registry_identity = data.azurerm_user_assigned_identity.example.id

  secrets = merge(
    {
      for secret_name in each.value.secret_names :
      secret_name => var.container_secrets[secret_name]
    },
    contains(["backend-api", "background-worker"], each.key) && var.postgres_app_auth_mode == "password" ? {
      "postgres-password" = coalesce(var.postgres_app_password, data.azurerm_key_vault_secret.postgres_admin_password.value)
    } : {},
    contains(["backend-api", "background-worker"], each.key) && var.openai_auth_mode == "api_key" ? {
      "azure-openai-api-key" = var.container_secrets["azure-openai-api-key"]
    } : {}
  )
}

# if pe_subnet_id is null, the postgres module will use delegated_subnet_id instead
module "postgres" {
  source = "./postgres"

  resource_group_name            = var.resource_group_name
  location                       = "eastus2"
  postgres_server_name           = var.postgres_server_name
  application_database_name      = var.postgres_app_database
  application_database_charset   = var.postgres_app_database_charset
  application_database_collation = var.postgres_app_database_collation
  postgres_version               = var.postgres_version
  # delegated_subnet_id                        = data.azurerm_subnet.all_eastus2_subnets["default"].id
  private_dns_zone_name                      = var.postgres_private_dns_zone_name
  private_dns_zone_virtual_network_link_name = var.postgres_private_dns_link_name
  virtual_network_id                         = data.azurerm_virtual_network.example.id # the VNet the apps run in
  private_endpoint_location                  = data.azurerm_virtual_network.example.location
  postgres_admin_username                    = var.postgres_admin_username
  postgres_admin_password                    = data.azurerm_key_vault_secret.postgres_admin_password.value
  postgres_storage_mb                        = var.postgres_storage_mb
  postgres_storage_tier                      = var.postgres_storage_tier
  postgres_storage_type                      = var.postgres_storage_type
  postgres_backup_retention_days             = var.postgres_backup_retention_days
  postgres_sku_name                          = var.postgres_sku_name
  postgres_zone                              = var.postgres_zone
  postgres_public_network_access_enabled     = var.postgres_public_network_access_enabled
  postgres_password_auth_enabled             = var.postgres_password_auth_enabled

  postgres_active_directory_tenant_id    = local.postgres_active_directory_tenant_id
  entra_administrator                    = local.postgres_entra_administrator
  postgres_active_directory_auth_enabled = var.postgres_active_directory_auth_enabled

  identity = {
    type = "SystemAssigned, UserAssigned"
    identity_ids = [
      data.azurerm_user_assigned_identity.example.id
    ]
  }
  enable_private_endpoint = var.postgres_enable_private_endpoint
  private_endpoint_name   = var.postgres_private_endpoint_name
  pe_subnet_id            = data.azurerm_subnet.all_eastus2_subnets["default"].id
  # pe_subnet_id                    = data.azurerm_subnet.all_subnets["subnet-pep"].id
  private_service_connection_name = var.postgres_private_service_connection_name
  subresource_names               = var.postgres_private_subresource_names
  postgres_dns_zone_group_name    = var.postgres_dns_zone_group_name
  is_manual_connection            = var.postgres_private_connection_manual
  tags                            = var.postgres_tags
  depends_on                      = [azurerm_role_assignment.keyvault]
}

module "openai" {
  source = "./openai"

  resource_group_name                = var.resource_group_name
  location                           = var.location
  name                               = var.openai_name
  kind                               = var.openai_kind
  sku_name                           = var.openai_sku_name
  custom_subdomain_name              = var.openai_custom_subdomain_name
  rai_policy_name                    = var.openai_rai_policy_name
  identity                           = local.openai_identity
  public_network_access_enabled      = var.openai_public_network_access_enabled
  local_auth_enabled                 = var.openai_local_auth_enabled
  outbound_network_access_restricted = var.openai_outbound_network_access_restricted
  deployments                        = var.openai_deployments
  tags                               = var.openai_tags

  private_endpoint_name              = "openai-pe"
  pe_subnet_id                       = data.azurerm_subnet.all_subnets["subnet-pep"].id
  private_service_connection_name    = "openai-pe-connection"
  postgres_dns_zone_group_name       = "upgradeagentopenai"
  virtual_network_id                 = data.azurerm_virtual_network.example2.id
  private_dns_zone_virtual_network_link_name = "aks-upgrade-agent-openai-link"
  private_dns_zone_name              = "privatelink.openai.azure.com"
  private_endpoint_location          = var.location
}

module "aks" {
  source = "./aks"

  resource_group_name                                                     = var.resource_group_name
  location                                                                = var.location
  name                                                                    = var.aks_name
  dns_prefix                                                              = var.aks_dns_prefix
  vnet_subnet_id                                                          = data.azurerm_subnet.all_subnets[var.aks_subnet_name].id
  identity_type                                                           = var.aks_identity_type
  identity_ids                                                            = local.user_assigned_managed_identity
  kubernetes_version                                                      = var.aks_kubernetes_version
  node_provisioning_mode                                                  = var.aks_node_provisioning_mode
  node_provisioning_default_node_pools                                    = var.aks_node_provisioning_default_node_pools
  sku_tier                                                                = var.aks_sku_tier
  private_cluster_enabled                                                 = var.aks_private_cluster_enabled
  local_account_disabled                                                  = var.aks_local_account_disabled
  automatic_upgrade_channel                                               = var.aks_automatic_upgrade_channel
  role_based_access_control_enabled                                       = var.aks_role_based_access_control_enabled
  azure_active_directory_role_based_access_control_enabled                = var.aks_entra_rbac_enabled
  azure_rbac_enabled                                                      = var.aks_azure_rbac_enabled
  azure_active_directory_role_based_access_control_admin_group_object_ids = var.aks_entra_admin_group_object_ids
  azure_active_directory_role_based_access_control_tenant_id              = var.aks_entra_tenant_id
  default_node_pool_name                                                  = var.aks_default_node_pool_name
  default_node_pool_vm_size                                               = var.aks_default_node_pool_vm_size
  default_node_pool_node_count                                            = var.aks_default_node_pool_node_count
  default_node_pool_enable_auto_scaling                                   = var.aks_default_node_pool_enable_auto_scaling
  default_node_pool_min_count                                             = var.aks_default_node_pool_min_count
  default_node_pool_max_count                                             = var.aks_default_node_pool_max_count
  default_node_pool_max_pods                                              = var.aks_default_node_pool_max_pods
  default_node_pool_os_disk_size_gb                                       = var.aks_default_node_pool_os_disk_size_gb
  default_node_pool_type                                                  = var.aks_default_node_pool_type
  temporary_name_for_rotation                                             = var.aks_temporary_name_for_rotation
  network_plugin                                                          = var.aks_network_plugin
  network_policy                                                          = var.aks_network_policy
  load_balancer_sku                                                       = var.aks_load_balancer_sku
  outbound_type                                                           = var.aks_outbound_type
  oidc_issuer_enabled                                                     = var.aks_oidc_issuer_enabled
  workload_identity_enabled                                               = var.aks_workload_identity_enabled
  azure_policy_enabled                                                    = var.aks_azure_policy_enabled
  tags                                                                    = var.aks_tags
  additional_node_pools                                                   = var.additional_node_pools
}

resource "azurerm_role_assignment" "openai_user" {
  for_each = {
    for name, app in var.container_apps : name => app
    if contains(["backend-api", "background-worker"], name) && app.identity.type == "SystemAssigned" && var.openai_auth_mode == "managed_identity"
  }

  scope                = module.openai.id
  role_definition_name = var.openai_consumer_role_definition_name
  principal_id         = module.containerapps[each.key].identity_principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "aks_agent_azure" {
  for_each = var.aks_agent_azure_role_definition_name == null ? {} : {
    for name, app in var.container_apps : name => app
    if contains(var.aks_agent_role_assignment_app_names, name) && app.identity.type == "SystemAssigned"
  }

  scope                = module.aks.id
  role_definition_name = var.aks_agent_azure_role_definition_name
  principal_id         = module.containerapps[each.key].identity_principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "aks_agent_kubernetes" {
  for_each = var.aks_agent_kubernetes_role_definition_name == null ? {} : {
    for name, app in var.container_apps : name => app
    if contains(var.aks_agent_role_assignment_app_names, name) && app.identity.type == "SystemAssigned"
  }

  scope                = module.aks.id
  role_definition_name = var.aks_agent_kubernetes_role_definition_name
  principal_id         = module.containerapps[each.key].identity_principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "aks_network" {
  count = var.aks_identity_type == "UserAssigned" ? 1 : 0

  scope                = data.azurerm_subnet.all_subnets[var.aks_subnet_name].id
  role_definition_name = "Network Contributor"
  principal_id         = module.aks.identity_principal_id
  principal_type       = "ServicePrincipal"
}

# Read access to only what the health checks query, including cluster-scoped nodes.
resource "azurerm_role_definition" "agent_reader" {
  count = var.aks_azure_rbac_enabled ? 1 : 0

  name              = "aks-upgrade-agent-reader"
  scope             = module.aks.id
  assignable_scopes = [module.aks.id]

  permissions {
    data_actions = [
      "Microsoft.ContainerService/managedClusters/nodes/read",
      "Microsoft.ContainerService/managedClusters/pods/read",
      "Microsoft.ContainerService/managedClusters/persistentvolumeclaims/read",
      "Microsoft.ContainerService/managedClusters/events/read",
      "Microsoft.ContainerService/managedClusters/policy/poddisruptionbudgets/read",
    ]
  }
}

resource "azurerm_role_assignment" "agent_reader" {
  count = var.aks_azure_rbac_enabled ? 1 : 0

  scope              = module.aks.id
  role_definition_id = azurerm_role_definition.agent_reader[0].role_definition_resource_id
  principal_id       = module.containerapps["background-worker"].identity_principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = data.azurerm_container_registry.this.id
  role_definition_name = "AcrPull"
  principal_id         = data.azurerm_user_assigned_identity.example.principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "keyvault" {
  scope                = data.azurerm_key_vault.example.id
  principal_id         = data.azuread_service_principal.example.object_id
  principal_type       = "ServicePrincipal"
  role_definition_name = "Key Vault Secrets User"
}
# Cognitive Services OpenAI User
# Contributor