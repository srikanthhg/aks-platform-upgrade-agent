resource "azurerm_container_app" "module" {
  dynamic "identity" {
    for_each = var.identity.type == "None" ? [] : [var.identity]
    content {
      type         = identity.value.type
      identity_ids = contains(["UserAssigned", "SystemAssigned, UserAssigned"], identity.value.type) ? identity.value.identity_ids : null
    }
  }
  resource_group_name          = var.resource_group_name
  name                         = var.container_app_name
  container_app_environment_id = var.container_app_environment_id

  dynamic "secret" {
    for_each = var.secrets
    content {
      name  = secret.key
      value = secret.value
    }
  }
  registry {
    server               = var.container_registry_server
    identity             = var.container_registry_identity
    username             = var.container_registry_identity == null ? var.container_registry_username : null
    password_secret_name = var.container_registry_identity == null ? var.container_registry_password_name : null
  }

  template {
    min_replicas = var.app.min_replicas
    max_replicas = var.app.max_replicas

    container {
      name    = var.container_app_name
      image   = var.app.image
      command = var.app.command
      memory  = var.app.memory
      cpu     = var.app.cpu

      dynamic "env" {
        for_each = var.app.environment_variables
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = var.app.secret_environment_variables
        content {
          name        = env.key
          secret_name = env.value
        }
      }
    }
  }

  revision_mode = var.app.revision_mode

  lifecycle {
    precondition {
      condition = (\n        var.container_registry_identity == null && var.container_registry_username != null && var.container_registry_password_name != null\n      ) || (\n        var.container_registry_identity == "system" && contains(["SystemAssigned", "SystemAssigned, UserAssigned"], var.identity.type)\n      ) || (\n        var.container_registry_identity != null && var.container_registry_identity != "system" && contains(var.identity.identity_ids, var.container_registry_identity)\n      )
      error_message = "Provide either a registry managed identity or registry username and password secret name."
    }
  }

  dynamic "ingress" {
    for_each = var.app.ingress == null ? [] : [var.app.ingress]
    content {
      target_port      = ingress.value.target_port
      exposed_port     = ingress.value.exposed_port
      external_enabled = ingress.value.external_enabled
      transport        = ingress.value.transport

      traffic_weight {
        percentage      = ingress.value.traffic_weight
        latest_revision = true
      }
    }
  }
}