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
    condition = var.app.ingress == null || (
      contains(["auto", "http", "http2", "tcp"], var.app.ingress.transport) &&
      (var.app.ingress.transport != "tcp" || var.app.ingress.exposed_port != null)
    )
    error_message = "Ingress transport must be auto, http, http2, or tcp. For tcp transport, set exposed_port."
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
  description = "The username for the container registry."
  type        = string
}

variable "container_registry_password_name" {
  description = "The name of the secret containing the container registry password."
  type        = string
}