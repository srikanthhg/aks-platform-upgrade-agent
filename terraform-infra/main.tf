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

module "postgres" {
  source = "./postgres"

  resource_group_name = var.resource_group_name
  location            = var.location

  postgres_server_name                    = var.postgres_server_name
  postgres_version                        = var.postgres_version
  delegated_subnet_id                     = var.postgres_delegated_subnet_id
  private_dns_zone_name                   = var.postgres_private_dns_zone_name
  private_dns_zone_virtual_network_link_name = var.postgres_private_dns_link_name
  virtual_network_id                      = var.virtual_network_id
  postgres_admin_username                 = var.postgres_admin_username
  postgres_admin_password                 = var.postgres_admin_password
  postgres_storage_mb                     = var.postgres_storage_mb
  postgres_storage_tier                    = var.postgres_storage_tier
  postgres_storage_type                    = var.postgres_storage_type
  postgres_backup_retention_days           = var.postgres_backup_retention_days
  postgres_sku_name                        = var.postgres_sku_name
  postgres_zone                            = var.postgres_zone
  postgres_public_network_access_enabled   = var.postgres_public_network_access_enabled
  postgres_active_directory_auth_enabled  = var.postgres_active_directory_auth_enabled
  postgres_password_auth_enabled           = var.postgres_password_auth_enabled
  identity                                = var.postgres_identity

  enable_private_endpoint          = var.postgres_enable_private_endpoint
  private_endpoint_name            = var.postgres_private_endpoint_name
  pe_subnet_id                     = var.private_endpoint_subnet_id
  private_service_connection_name  = var.postgres_private_service_connection_name
  subresource_names                = var.postgres_private_subresource_names
  postgres_dns_zone_group_name     = var.postgres_dns_zone_group_name
  is_manual_connection             = var.postgres_private_connection_manual
  tags                             = var.postgres_tags
}

module "openai" {
  source = "./openai"

  resource_group_name                  = var.resource_group_name
  location                             = var.location
  name                                 = var.openai_name
  kind                                 = var.openai_kind
  sku_name                             = var.openai_sku_name
  custom_subdomain_name                = var.openai_custom_subdomain_name
  rai_policy_name                      = var.openai_rai_policy_name
  identity                             = var.openai_identity
  public_network_access_enabled        = var.openai_public_network_access_enabled
  local_auth_enabled                   = var.openai_local_auth_enabled
  outbound_network_access_restricted   = var.openai_outbound_network_access_restricted
  deployments                          = var.openai_deployments
  tags                                 = var.openai_tags
}
