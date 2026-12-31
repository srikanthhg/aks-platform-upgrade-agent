resource "azurerm_cognitive_account" "this" {
  name                = var.name
  resource_group_name = var.resource_group_name
  location            = var.location

  kind     = var.kind
  sku_name = var.sku_name

  custom_subdomain_name = var.custom_subdomain_name

  public_network_access_enabled      = var.public_network_access_enabled
  local_auth_enabled                 = var.local_auth_enabled
  outbound_network_access_restricted = var.outbound_network_access_restricted

  dynamic "identity" {
    for_each = var.identity.type == "None" ? [] : [var.identity]
    content {
      type         = identity.value.type
      identity_ids = contains(["UserAssigned", "SystemAssigned, UserAssigned"], identity.value.type) ? identity.value.identity_ids : null
    }
  }

  tags = var.tags
}

resource "azurerm_cognitive_deployment" "this" {
  for_each = var.deployments

  name                 = each.key
  cognitive_account_id = azurerm_cognitive_account.this.id
  rai_policy_name      = var.rai_policy_name

  model {
    format  = each.value.model_format
    name    = each.value.model_name
    version = each.value.model_version
  }

  sku {
    name     = each.value.sku_name
    capacity = each.value.capacity
  }
}

resource "azurerm_private_dns_zone" "this" {
  name                = var.private_dns_zone_name
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone_virtual_network_link" "this" {
  name                 = var.private_dns_zone_virtual_network_link_name
  private_dns_zone_id  = azurerm_private_dns_zone.this.id
  virtual_network_id   = var.virtual_network_id
  registration_enabled = false
}

module "private_endpoint" {
  source = "../private-endpoint"

  enabled                         = var.enable_private_endpoint
  resource_group_name             = var.resource_group_name
  location                        = var.private_endpoint_location
  subnet_id                       = var.pe_subnet_id
  private_connection_resource_id  = azurerm_postgresql_flexible_server.this.id
  private_endpoint_name           = var.private_endpoint_name
  private_service_connection_name = var.private_service_connection_name
  subresource_names               = var.subresource_names
  is_manual_connection            = var.is_manual_connection
  private_dns_zone_group_name     = var.postgres_dns_zone_group_name
  private_dns_zone_ids            = [azurerm_private_dns_zone.this.id]
}