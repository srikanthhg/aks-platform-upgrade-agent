
resource "azurerm_cognitive_account" "this" {
  name                = var.name
  resource_group_name = var.resource_group_name
  location            = var.location

  kind     = var.kind
  sku_name = var.sku_name

  custom_subdomain_name = var.custom_subdomain_name

  public_network_access_enabled     = var.public_network_access_enabled
  local_auth_enabled                = var.local_auth_enabled
  outbound_network_access_restricted = var.outbound_network_access_restricted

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

  tags = var.tags
}

# Optional model deployments
resource "azurerm_cognitive_deployment" "this" {
  for_each = var.deployments

  name                 = each.key
  cognitive_account_id = azurerm_cognitive_account.this.id
  rai_policy_name = var.rai_policy_name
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
