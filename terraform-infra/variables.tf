variable "resource_group_name" {
  description = "The name of the resource group in which to create the container app."
  type        = string
}

variable "location" {
  description = "The Azure region in which to create the Container Apps environment."
  type        = string
  default     = "eastus"
}

variable "container_app_environment_name" {
  description = "The shared Container Apps environment name."
  type        = string
  default     = "my-container-agent-env"
}

variable "container_registry_server" {
  description = "The container registry server."
  type        = string
  default     = "docker.io"
}

variable "container_registry_username" {
  description = "The container registry username."
  type        = string
  default     = "srikanthhg"
}

variable "container_registry_password_name" {
  description = "The secret name containing the registry password."
  type        = string
  default     = "docker-hub-password"
}

variable "container_secrets" {
  description = "Secret values to add to each Container App."
  type        = map(string)
  sensitive   = true
}

variable "container_apps" {
  description = "Container Apps keyed by app name, with independent image, sizing, environment, and ingress settings."
  type = map(object({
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
  }))

  validation {
    condition = alltrue([
      for app in values(var.container_apps) :
      app.ingress == null || (
        contains(["auto", "http", "http2", "tcp"], app.ingress.transport) &&
        (app.ingress.transport != "tcp" || app.ingress.exposed_port != null)
      )
    ])
    error_message = "Ingress transport must be auto, http, http2, or tcp. For tcp transport, set exposed_port."
  }
}

variable "aks_subnet_id" {
  description = "Resource ID of an existing subnet dedicated to AKS nodes."
  type        = string
}

variable "aks_identity_type" {
  description = "Managed identity mode for AKS: SystemAssigned or UserAssigned."
  type        = string
  default     = "SystemAssigned"

  validation {
    condition     = contains(["SystemAssigned", "UserAssigned"], var.aks_identity_type)
    error_message = "aks_identity_type must be either SystemAssigned or UserAssigned."
  }
}

variable "aks_user_assigned_identity_ids" {
  description = "User-assigned managed identity resource IDs for AKS. Required when aks_identity_type is UserAssigned."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for id in var.aks_user_assigned_identity_ids : can(regex("^/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\\.ManagedIdentity/userAssignedIdentities/[^/]+$", id))])
    error_message = "Each AKS user-assigned identity ID must be a valid user-assigned managed identity resource ID."
  }
}
