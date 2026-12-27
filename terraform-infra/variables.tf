variable "resource_group_name" {
  description = "Resource group in which to create the platform resources."
  type        = string
}

variable "location" {
  description = "Azure region for platform resources."
  type        = string
}

variable "container_app_environment_name" {
  description = "Shared Container Apps environment name."
  type        = string
}

variable "container_registry_server" {
  description = "Container registry server."
  type        = string
}

variable "container_registry_username" {
  description = "Container registry username."
  type        = string
  default     = null
  nullable    = true
}

variable "container_registry_password_name" {
  description = "Container App secret name containing the registry password."
  type        = string
  default     = null
  nullable    = true
}
variable "container_registry_identity" {
  description = "System identity or user-assigned identity resource ID for registry authentication."
  type        = string
  default     = null
  nullable    = true
}

variable "container_secrets" {
  description = "Secret values to add to Container Apps. Supply values through a secure variable source."
  type        = map(string)
  sensitive   = true
}

variable "container_apps" {
  description = "Container Apps keyed by app name."
  type = map(object({
    identity = optional(object({
      type         = string
      identity_ids = optional(list(string), [])
    }), { type = "SystemAssigned", identity_ids = [] })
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
      transport        = optional(string, "auto")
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
    error_message = "Ingress transport must be auto, http, http2, or tcp. For TCP, set exposed_port."
  }
}

variable "postgres_server_name" {
  description = "PostgreSQL Flexible Server name."
  type        = string
}
variable "postgres_version" {
  description = "PostgreSQL engine major version."
  type        = string
}
variable "postgres_delegated_subnet_id" {
  description = "Delegated subnet ID for VNet-integrated PostgreSQL; use null when private endpoint mode is selected."
  type        = string
  default     = null
  nullable    = true
}
variable "postgres_private_dns_zone_name" {
  description = "Fully qualified private DNS zone name for PostgreSQL networking."
  type        = string
}
variable "postgres_private_dns_link_name" {
  description = "Name of the PostgreSQL private DNS zone VNet link."
  type        = string
}
variable "virtual_network_id" {
  description = "VNet resource ID linked to the PostgreSQL private DNS zone."
  type        = string
}
variable "postgres_admin_username" {
  description = "PostgreSQL administrator username. Required when password authentication is enabled."
  type        = string
  default     = null
  nullable    = true
}
variable "postgres_admin_password" {
  description = "PostgreSQL administrator password; pass securely and do not commit it."
  type        = string
  sensitive   = true
  default     = null
  nullable    = true
}
variable "postgres_storage_mb" {
  description = "PostgreSQL allocated storage in MB."
  type        = number
  default     = 32768
}
variable "postgres_storage_tier" {
  description = "PostgreSQL storage tier."
  type        = string
  default     = "P6"
}
variable "postgres_storage_type" {
  description = "PostgreSQL storage type."
  type        = string
  default     = "Premium_LRS"
}
variable "postgres_backup_retention_days" {
  description = "PostgreSQL backup retention days."
  type        = number
  default     = 7
}
variable "postgres_sku_name" {
  description = "PostgreSQL Flexible Server SKU."
  type        = string
}
variable "postgres_zone" {
  description = "PostgreSQL availability zone; null allows Azure to select."
  type        = string
  default     = null
  nullable    = true
}
variable "postgres_public_network_access_enabled" {
  description = "Enable public network access to PostgreSQL."
  type        = bool
  default     = false
}
variable "postgres_active_directory_auth_enabled" {
  description = "Enable Microsoft Entra authentication for PostgreSQL."
  type        = bool
  default     = false
}
variable "postgres_active_directory_tenant_id" {
  description = "Microsoft Entra tenant ID for PostgreSQL authentication."
  type        = string
  default     = null
  nullable    = true
}
variable "postgres_entra_administrator" {
  description = "Microsoft Entra user, group, or service principal configured as PostgreSQL administrator."
  type = object({
    object_id      = string
    principal_name = string
    principal_type = string
  })
  default  = null
  nullable = true
}
variable "postgres_password_auth_enabled" {
  description = "Enable PostgreSQL password authentication."
  type        = bool
  default     = true
}
variable "postgres_identity" {
  description = "PostgreSQL server managed identity selection."
  type = object({
    type         = string
    identity_ids = optional(list(string), [])
  })
  default = {
    type         = "SystemAssigned"
    identity_ids = []
  }
}
variable "postgres_enable_private_endpoint" {
  description = "Create a PostgreSQL private endpoint."
  type        = bool
  default     = true
}
variable "postgres_private_endpoint_name" {
  description = "PostgreSQL private endpoint name."
  type        = string
}
variable "private_endpoint_subnet_id" {
  description = "Subnet ID dedicated to private endpoints."
  type        = string
}
variable "postgres_private_service_connection_name" {
  description = "PostgreSQL private service connection name."
  type        = string
}
variable "postgres_private_subresource_names" {
  description = "PostgreSQL Private Link subresource names."
  type        = list(string)
  default     = ["postgresqlServer"]
}
variable "postgres_dns_zone_group_name" {
  description = "PostgreSQL private DNS zone group name."
  type        = string
  default     = "default"
}
variable "postgres_private_connection_manual" {
  description = "Require manual approval for PostgreSQL private connection."
  type        = bool
  default     = false
}
variable "postgres_tags" {
  description = "Tags applied to PostgreSQL."
  type        = map(string)
  default     = {}
}

variable "openai_name" {
  description = "Azure OpenAI/Cognitive Services account name."
  type        = string
}
variable "openai_kind" {
  description = "Cognitive Services account kind."
  type        = string
  default     = "OpenAI"
}
variable "openai_sku_name" {
  description = "Cognitive Services account SKU."
  type        = string
  default     = "S0"
}
variable "openai_custom_subdomain_name" {
  description = "Azure OpenAI custom subdomain."
  type        = string
}
variable "openai_rai_policy_name" {
  description = "Responsible AI policy for model deployments."
  type        = string
  default     = "Microsoft.Default"
}
variable "openai_identity" {
  description = "Azure OpenAI managed identity configuration."
  type = object({
    type         = string
    identity_ids = optional(list(string), [])
  })
  default = {
    type         = "SystemAssigned"
    identity_ids = []
  }
}
variable "openai_public_network_access_enabled" {
  description = "Enable public network access to Azure OpenAI."
  type        = bool
  default     = true
}
variable "openai_local_auth_enabled" {
  description = "Enable key-based local authentication to Azure OpenAI."
  type        = bool
  default     = true
}
variable "openai_outbound_network_access_restricted" {
  description = "Restrict outbound network access from Azure OpenAI."
  type        = bool
  default     = false
}
variable "openai_deployments" {
  description = "Azure OpenAI model deployments."
  type = map(object({
    model_format  = string
    model_name    = string
    model_version = string
    sku_name      = string
    capacity      = number
  }))
  default = {}
}
variable "openai_tags" {
  description = "Tags applied to Azure OpenAI."
  type        = map(string)
  default     = {}
}

variable "aks_subnet_id" {
  description = "Resource ID of an existing dedicated AKS node subnet."
  type        = string
}
variable "aks_identity_type" {
  description = "AKS managed identity mode."
  type        = string
  default     = "SystemAssigned"
  validation {
    condition     = contains(["SystemAssigned", "UserAssigned"], var.aks_identity_type)
    error_message = "aks_identity_type must be SystemAssigned or UserAssigned."
  }
}
variable "aks_user_assigned_identity_ids" {
  description = "User-assigned managed identity resource IDs for AKS."
  type        = list(string)
  default     = []
}

variable "aks_name" {
  description = "AKS cluster name."
  type        = string
  default     = "aks-upgrade-agent"
}
variable "aks_dns_prefix" {
  description = "AKS DNS prefix."
  type        = string
  default     = "aks-upgrade-agent"
}
variable "aks_kubernetes_version" {
  description = "Kubernetes version; null uses the Azure-supported default."
  type        = string
  default     = null
  nullable    = true
}
variable "aks_sku_tier" {
  description = "AKS management tier."
  type        = string
  default     = "Standard"
}
variable "aks_private_cluster_enabled" {
  description = "Whether the AKS API server is private."
  type        = bool
  default     = true
}
variable "aks_local_account_disabled" {
  description = "Disable local Kubernetes accounts."
  type        = bool
  default     = true
}
variable "aks_automatic_upgrade_channel" {
  description = "AKS automatic upgrade channel."
  type        = string
  default     = "patch"
}
variable "aks_role_based_access_control_enabled" {
  description = "Enable Kubernetes RBAC."
  type        = bool
  default     = true
}
variable "aks_entra_rbac_enabled" {
  description = "Enable Microsoft Entra integration for Kubernetes RBAC."
  type        = bool
  default     = true
}
variable "aks_azure_rbac_enabled" {
  description = "Use Azure RBAC for Kubernetes authorization."
  type        = bool
  default     = true
}
variable "aks_default_node_pool_name" {
  description = "System node pool name."
  type        = string
  default     = "system"
}
variable "aks_default_node_pool_vm_size" {
  description = "System node pool VM size."
  type        = string
  default     = "Standard_D2s_v5"
}
variable "aks_default_node_pool_node_count" {
  description = "Initial system node count."
  type        = number
  default     = 2
}
variable "aks_default_node_pool_enable_auto_scaling" {
  description = "Enable system node pool autoscaling."
  type        = bool
  default     = true
}
variable "aks_default_node_pool_min_count" {
  description = "Minimum system node count."
  type        = number
  default     = 2
}
variable "aks_default_node_pool_max_count" {
  description = "Maximum system node count."
  type        = number
  default     = 5
}
variable "aks_default_node_pool_max_pods" {
  description = "Maximum pods per system node."
  type        = number
  default     = 30
}
variable "aks_default_node_pool_os_disk_size_gb" {
  description = "System node OS disk size in GB."
  type        = number
  default     = 128
}
variable "aks_default_node_pool_type" {
  description = "AKS node pool management type."
  type        = string
  default     = "VirtualMachineScaleSets"
}
variable "aks_temporary_name_for_rotation" {
  description = "Temporary system node pool name for rotation."
  type        = string
  default     = "sysrotate"
}
variable "aks_network_plugin" {
  description = "AKS network plugin."
  type        = string
  default     = "azure"
}
variable "aks_network_policy" {
  description = "AKS network policy."
  type        = string
  default     = "azure"
}
variable "aks_load_balancer_sku" {
  description = "AKS load balancer SKU."
  type        = string
  default     = "standard"
}
variable "aks_outbound_type" {
  description = "AKS outbound routing type."
  type        = string
  default     = "loadBalancer"
}
variable "aks_oidc_issuer_enabled" {
  description = "Enable the AKS OIDC issuer."
  type        = bool
  default     = true
}
variable "aks_workload_identity_enabled" {
  description = "Enable Microsoft Entra Workload Identity."
  type        = bool
  default     = true
}
variable "aks_azure_policy_enabled" {
  description = "Enable Azure Policy for AKS."
  type        = bool
  default     = true
}
variable "aks_tags" {
  description = "Tags applied to AKS."
  type        = map(string)
  default     = {}
}

variable "postgres_app_database" {
  description = "Database name used by the backend and worker."
  type        = string
  default     = "aks_upgrade_agent"
}
variable "postgres_app_username" {
  description = "Database username used by the backend and worker."
  type        = string
  default     = "postgres"
}
variable "postgres_app_password" {
  description = "Optional dedicated application database password. When null, the configured PostgreSQL administrator password is used; prefer a separately provisioned least-privilege application role."
  type        = string
  sensitive   = true
  default     = null
  nullable    = true
}
variable "cors_allowed_origins" {
  description = "Comma-separated browser origins allowed by the backend API."
  type        = string
}
variable "openai_deployment_name" {
  description = "Azure OpenAI deployment name consumed by the application."
  type        = string
}

variable "openai_consumer_role_definition_name" {
  description = "Azure role assigned to Container App system identities for model inference."
  type        = string
  default     = "Cognitive Services OpenAI User"
}

variable "azure_subscription_id" {
  description = "Azure subscription ID selected by the backend and worker managed identities."
  type        = string
}

variable "aks_entra_admin_group_object_ids" {
  description = "Microsoft Entra group object IDs granted AKS administrator access."
  type        = list(string)
  default     = []
}
variable "aks_entra_tenant_id" {
  description = "Microsoft Entra tenant ID for AKS; null uses the provider tenant."
  type        = string
  default     = null
  nullable    = true
}
variable "aks_agent_azure_role_definition_name" {
  description = "Optional Azure control-plane role for agent identities at the AKS resource scope. Null disables automatic assignment."
  type        = string
  default     = null
  nullable    = true
}
variable "aks_agent_kubernetes_role_definition_name" {
  description = "Optional Azure RBAC for Kubernetes role for agent identities at the AKS scope. Null disables automatic assignment."
  type        = string
  default     = null
  nullable    = true
}
variable "aks_agent_role_assignment_app_names" {
  description = "Container App names whose system identities may receive the optional AKS roles."
  type        = set(string)
  default     = ["background-worker"]
}

variable "aks_node_provisioning_mode" {
  description = "AKS node provisioning mode."
  type        = string
  default     = "Manual"
}
variable "aks_node_provisioning_default_node_pools" {
  description = "Whether AKS automatically provisions default node pools."
  type        = string
  default     = "None"
}

variable "container_app_environment_infrastructure_subnet_id" {
  description = "Dedicated delegated subnet ID in the VNet used to reach private PostgreSQL and AKS endpoints."
  type        = string
}
variable "container_app_environment_internal_load_balancer_enabled" {
  description = "Whether the Container Apps environment has only an internal load balancer. Keep false when the frontend must be internet-facing."
  type        = bool
  default     = false
}
variable "container_app_environment_zone_redundancy_enabled" {
  description = "Enable zone redundancy for the Container Apps environment where supported."
  type        = bool
  default     = false
}

variable "container_app_environment_workload_profile_name" {
  description = "Name of the Container Apps workload profile."
  type        = string
  default     = "Consumption"
}
variable "container_app_environment_workload_profile_type" {
  description = "Container Apps workload profile type."
  type        = string
  default     = "Consumption"
  validation {
    condition     = contains(["Consumption", "Consumption-GPU-NC24-A100", "Consumption-GPU-NC8as-T4", "D4", "D8", "D16", "D32", "E4", "E8", "E16", "E32", "NC24-A100", "NC48-A100", "NC96-A100"], var.container_app_environment_workload_profile_type)
    error_message = "Unsupported Container Apps workload profile type."
  }
}

variable "postgres_app_auth_mode" {
  description = "Application PostgreSQL authentication mode."
  type        = string
  default     = "password"
  validation {
    condition = contains(["password", "managed_identity"], var.postgres_app_auth_mode) && (
      var.postgres_app_auth_mode == "password" ? (var.postgres_password_auth_enabled && var.postgres_admin_password != null) : var.postgres_active_directory_auth_enabled
    )
    error_message = "Use password mode only when PostgreSQL password auth is enabled, or managed_identity only when Entra auth is enabled."
  }
}
variable "openai_auth_mode" {
  description = "Azure OpenAI application authentication mode."
  type        = string
  default     = "managed_identity"
  validation {
    condition     = contains(["managed_identity", "api_key"], var.openai_auth_mode) && (var.openai_auth_mode != "api_key" || var.openai_local_auth_enabled)
    error_message = "Use managed_identity or enable local authentication before selecting api_key."
  }
}

variable "azure_managed_identity_client_id" {
  description = "Optional client ID for a user-assigned identity used by the backend and worker. Leave null for system-assigned identity."
  type        = string
  default     = null
  nullable    = true
}

variable "postgres_app_database_charset" {
  description = "Character set for the application PostgreSQL database."
  type        = string
  default     = "UTF8"
}
variable "postgres_app_database_collation" {
  description = "Collation for the application PostgreSQL database."
  type        = string
  default     = "en_US.utf8"
}

# data.tf variables
variable "postgres_virtual_network_name" {
  description = "Name of the existing virtual network."
  type        = string
}

variable "common_managed_identity_name" {
  description = "Name of the existing managed identity."
  type        = string
}

variable "postgres_delegated_subnet_name" {
  description = "Name of the delegated subnet for PostgreSQL."
  type        = string
}

variable "key_vault_name" {
  description = "Name of the existing Azure Key Vault."
  type        = string
}

variable "private_endpoint_subnet_name" {
  description = "Name of the subnet dedicated to private endpoints."
  type        = string
}