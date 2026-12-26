resource "azurerm_container_app" "module" {\n  dynamic "identity" {\n    for_each = var.identity.type == "None" ? [] : [var.identity]\n    content {\n      type         = identity.value.type\n      identity_ids = contains(["UserAssigned", "SystemAssigned, UserAssigned"], identity.value.type) ? identity.value.identity_ids : null\n    }\n  }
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
    username             = var.container_registry_username
    password_secret_name = var.container_registry_password_name
  }

  template {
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

  revision_mode = "Single"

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