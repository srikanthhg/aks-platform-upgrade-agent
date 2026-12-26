resource "azurerm_private_dns_zone" "example" {
  name                = "${var.private_dns_zone_name}.postgres.database.azure.com"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone_virtual_network_link" "example" {
  name                = "exampleVnetZone.com"
  private_dns_zone_id = azurerm_private_dns_zone.example.id
  virtual_network_id  = var.virtual_network_id
}

resource "azurerm_postgresql_flexible_server" "example" {
  name                          = var.postgres_server_name
  resource_group_name           = var.resource_group_name
  location                      = var.location
  dynamic "identity" {
    for_each = var.identity.type == "None" ? [] : [var.identity]

    content {
      type         = identity.value.type
      identity_ids = contains(
        ["UserAssigned", "SystemAssigned, UserAssigned"],
        identity.value.type
      ) ? identity.value.identity_ids : null
    }
  }
  version                       = contains(["18", "19"], var.postgres_version) ? var.postgres_version : "18"
  delegated_subnet_id           = var.enable_private_endpoint ? null : var.delegated_subnet_id
  private_dns_zone_id           = var.enable_private_endpoint ? null: azurerm_private_dns_zone.example.id
  public_network_access_enabled = var.postgres_public_network_access_enabled
  authentication {
    
    active_directory_auth_enabled = var.postgres_active_directory_auth_enabled
  }
  administrator_login           = var.postgres_admin_username
  administrator_password        = var.postgres_admin_password
  storage_type                  = contains(["Premium_LRS", "PremiumV2_LRS"], var.postgres_storage_type) ? var.postgres_storage_type : "Premium_LRS"
  zone                          = var.postgres_zone
  storage_mb                    = min(max(var.postgres_storage_mb, 32768), 65535) # min(max(var.input, LOWER_LIMIT), UPPER_LIMIT)
  storage_tier                  = contains(["P4", "P6", "P10", "P15", "P20", "P30", "P40", "P50"], var.postgres_storage_tier) ? var.postgres_storage_tier : "P6"
  backup_retention_days         = min(max(var.postgres_backup_retention_days, 7), 35)
  sku_name   = contains(["GP_Standard_D2ds_v6", "GP_Standard_D4ds_v6"], var.postgres_sku_name) ? var.postgres_sku_name : "GP_Standard_D2s_v5"
  depends_on = [azurerm_private_dns_zone_virtual_network_link.example]

}

resource azurerm_private_endpoint "example" {
  count               = var.enable_private_endpoint ? 1 : 0
  name                = var.private_endpoint_name
  resource_group_name = var.resource_group_name
  location            = var.location
  subnet_id           = var.pe_subnet_id

  private_service_connection {
    name                           = var.private_service_connection_name
    private_connection_resource_id = var.postgres_server_id
    is_manual_connection           = var.is_manual_connection
    subresource_names              = var.subresource_names
  }

  private_dns_zone_group {
    name = var.postgres_dns_zone_group_name
    private_dns_zone_ids = [azurerm_private_dns_zone.example.id]
  }
}