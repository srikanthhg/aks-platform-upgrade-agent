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

resource "azurerm_postgresql_flexible_server" "this" {
  name                = var.postgres_server_name
  resource_group_name = var.resource_group_name
  location            = var.location

  dynamic "identity" {
    for_each = var.identity.type == "None" ? [] : [var.identity]

    content {
      type         = identity.value.type
      identity_ids = contains(["UserAssigned", "SystemAssigned, UserAssigned"], identity.value.type) ? identity.value.identity_ids : null
    }
  }

  version                       = var.postgres_version
  delegated_subnet_id           = var.enable_private_endpoint ? null : var.delegated_subnet_id
  private_dns_zone_id           = var.enable_private_endpoint ? null : azurerm_private_dns_zone.this.id
  public_network_access_enabled = var.postgres_public_network_access_enabled

  authentication {
    active_directory_auth_enabled = var.postgres_active_directory_auth_enabled
    password_auth_enabled         = var.postgres_password_auth_enabled
    tenant_id                     = var.postgres_active_directory_auth_enabled ? var.postgres_active_directory_tenant_id : null
  }

  administrator_login    = var.postgres_password_auth_enabled ? var.postgres_admin_username : null
  administrator_password = var.postgres_password_auth_enabled ? var.postgres_admin_password : null
  storage_type           = var.postgres_storage_type
  zone                   = var.postgres_zone
  dynamic "high_availability" {
    for_each = var.postgres_high_availability_mode != "Disabled" ? [1] : []
    content {
      mode                      = var.postgres_high_availability_mode
      standby_availability_zone = var.postgres_standby_availability_zone
    }
  }
  storage_mb             = var.postgres_storage_mb
  storage_tier           = var.postgres_storage_tier
  backup_retention_days  = var.postgres_backup_retention_days
  sku_name               = var.postgres_sku_name
  tags                   = var.tags

  lifecycle {
    precondition {
      condition     = !var.postgres_password_auth_enabled || (var.postgres_admin_username != null && var.postgres_admin_password != null)
      error_message = "PostgreSQL administrator username and password are required when password authentication is enabled."
    }

    ignore_changes = [
      zone,
    ]

    precondition {
      condition     = !var.postgres_active_directory_auth_enabled || (var.postgres_active_directory_tenant_id != null && var.entra_administrator != null)
      error_message = "Microsoft Entra authentication requires a tenant ID and an Entra administrator object."
    }

    precondition {
      condition     = !var.enable_private_endpoint || var.pe_subnet_id != var.delegated_subnet_id
      error_message = "The private endpoint subnet must not be the PostgreSQL delegated subnet."
    }
  }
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

resource "azurerm_postgresql_flexible_server_database" "application" {
  name      = var.application_database_name
  server_id = azurerm_postgresql_flexible_server.this.id
  charset   = var.application_database_charset
  collation = var.application_database_collation
}

resource "azurerm_postgresql_flexible_server_active_directory_administrator" "this" {
  count = var.postgres_active_directory_auth_enabled ? 1 : 0

  server_name         = azurerm_postgresql_flexible_server.this.name
  resource_group_name = var.resource_group_name
  tenant_id           = var.postgres_active_directory_tenant_id
  object_id           = try(var.entra_administrator.object_id, null)
  principal_name      = try(var.entra_administrator.principal_name, null)
  principal_type      = try(var.entra_administrator.principal_type, null)

  depends_on = [azurerm_postgresql_flexible_server.this]
}
