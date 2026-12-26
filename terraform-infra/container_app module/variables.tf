variable "resource_group_name" {
  description = "The name of the resource group in which to create the container app."
  type        = string
}

variable "container_app_environment_id" {
  description = "The ID of the shared Container Apps environment."
  type        = string
}

variable "container_app_name" {
  description = "The name of the container app."
  type        = string
}

variable "app" {
  description = "Configuration for this Container App."
  type = object({
    image                        = string
    revision_mode                = optional(string, "Single")
    min_replicas                 = optional(number, 0)
    max_replicas                 = optional(number, 10)
    cpu                          = string
    memory                       = string
    command                      = optional(list(string), [])
    environment_variables        = optional(map(string), {})
    secret_environment_variables = optional(map(string), {})
    secret_names                 = optional(set(string), [])
    ingress = optional(object({
      target_port      = number
      external_enabled = bool
      transport        = optional(string, "auto") # Valid values: auto, http, http2, tcp.
      exposed_port     = optional(number)
      traffic_weight   = optional(number, 100)
    }))
  })

  validation {
    condition = (
      var.app.ingress == null || (
        contains(["auto", "http", "http2", "tcp"], var.app.ingress.transport) &&
        (var.app.ingress.transport != "tcp" || var.app.ingress.exposed_port != null)
      )
      ) && contains(["Single", "Multiple"], var.app.revision_mode) && (
      var.app.min_replicas >= 0 && var.app.max_replicas >= var.app.min_replicas
    )
    error_message = "Ingress, revision mode, or replica settings are invalid."
  }
}

variable "secrets" {
  description = "A map of secret values to set in the Container App."
  type        = map(string)
  sensitive   = true
}

variable "container_registry_server" {
  description = "The container registry server."
  type        = string
}

variable "container_registry_username" {
  description = "The username for the container registry when using username/password authentication."
  type        = string
  default     = null
  nullable    = true
}

variable "container_registry_password_name" {
  description = "The name of the secret containing the container registry password."
  type        = string
  default     = null
  nullable    = true
}

variable "container_registry_identity" {
  description = "System identity or user-assigned identity resource ID used for registry authentication. Null selects username/password authentication."
  type        = string
  default     = null
  nullable    = true
}
variable "identity" {
  description = "Container App managed identity configuration."
  type = object({
    type         = string
    identity_ids = optional(list(string), [])
  })
  default = {
    type         = "SystemAssigned"
    identity_ids = []
  }
  validation {
    condition = contains(["None", "SystemAssigned", "UserAssigned", "SystemAssigned, UserAssigned"], var.identity.type) && (
      contains(["None", "SystemAssigned"], var.identity.type) ? length(var.identity.identity_ids) == 0 : length(var.identity.identity_ids) > 0
    )
    error_message = "Use no identity_ids for None or SystemAssigned; provide identity_ids for UserAssigned identity modes."
  }
}
