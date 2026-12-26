variable "resource_group_name" {
  description = "Resource group in which to create the AKS cluster."
  type        = string
}

variable "location" {
  description = "Azure region for the AKS cluster."
  type        = string
}

variable "name" {
  description = "AKS cluster name."
  type        = string
}

variable "dns_prefix" {
  description = "DNS prefix for the AKS cluster."
  type        = string
}

variable "kubernetes_version" {
  description = "Kubernetes version. Null uses the Azure-supported default."
  type        = string
  default     = null
  nullable    = true
}

variable "sku_tier" {
  description = "AKS management tier."
  type        = string
  default     = "Free"
  validation {
    condition     = contains(["Free", "Standard", "Premium"], var.sku_tier)
    error_message = "sku_tier must be Free, Standard, or Premium."
  }
}

variable "private_cluster_enabled" {
  description = "Whether the AKS API server uses a private endpoint."
  type        = bool
  default     = true
}

variable "local_account_disabled" {
  description = "Disable local cluster accounts and require Microsoft Entra authentication."
  type        = bool
  default     = true
}

variable "automatic_upgrade_channel" {
  description = "AKS automatic upgrade channel."
  type        = string
  default     = "patch"
  validation {
    condition     = contains(["patch", "stable", "rapid", "node-image"], var.automatic_upgrade_channel)
    error_message = "automatic_upgrade_channel must patch, stable, rapid, node-image, or none."
  }
}

variable "vnet_subnet_id" {
  description = "Existing VNet subnet ID for AKS nodes."
  type        = string
}

variable "identity_type" {
  description = "AKS control-plane identity type."
  type        = string
  default     = "SystemAssigned"
  validation {
    condition     = contains(["SystemAssigned", "UserAssigned", "SystemAssigned, UserAssigned"], var.identity_type)
    error_message = "identity_type must be SystemAssigned, UserAssigned, or SystemAssigned, UserAssigned."
  }
}

variable "identity_ids" {
  description = "User-assigned managed identity resource IDs; required for UserAssigned identity modes."
  type        = list(string)
  default     = []
  validation {
    condition = alltrue([
      for id in var.identity_ids : can(regex("^/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\\.ManagedIdentity/userAssignedIdentities/[^/]+$", id))
    ])
    error_message = "Each identity_ids entry must be a valid user-assigned managed identity resource ID."
  }
}

variable "role_based_access_control_enabled" {
  description = "Enable Kubernetes role-based access control."
  type        = bool
  default     = true
}

variable "azure_active_directory_role_based_access_control_enabled" {
  description = "Configure Microsoft Entra integration for Kubernetes RBAC."
  type        = bool
  default     = true
}

variable "azure_rbac_enabled" {
  description = "Use Azure RBAC for Kubernetes authorization when Entra integration is enabled."
  type        = bool
  default     = true
}

variable "default_node_pool_name" {
  description = "Name of the system node pool."
  type        = string
  default     = "system"
}

variable "default_node_pool_vm_size" {
  description = "VM size for the system node pool."
  type        = string
  default     = "Standard_D2s_v5"
}

variable "default_node_pool_node_count" {
  description = "Initial node count for the system node pool."
  type        = number
  default     = 2
}

variable "default_node_pool_enable_auto_scaling" {
  description = "Enable cluster autoscaler on the system node pool."
  type        = bool
  default     = true
}

variable "default_node_pool_min_count" {
  description = "Minimum autoscaled system node count."
  type        = number
  default     = 2
}

variable "default_node_pool_max_count" {
  description = "Maximum autoscaled system node count."
  type        = number
  default     = 5
}

variable "default_node_pool_max_pods" {
  description = "Maximum pods per node."
  type        = number
  default     = 30
}

variable "default_node_pool_os_disk_size_gb" {
  description = "OS disk size for system nodes."
  type        = number
  default     = 128
}

variable "default_node_pool_type" {
  description = "AKS node pool management type."
  type        = string
  default     = "VirtualMachineScaleSets"
  validation {
    condition     = contains(["VirtualMachineScaleSets", "AvailabilitySet"], var.default_node_pool_type)
    error_message = "default_node_pool_type must be VirtualMachineScaleSets or AvailabilitySet."
  }
}

variable "temporary_name_for_rotation" {
  description = "Temporary node pool name used by Azure during node pool rotation."
  type        = string
  default     = "sysrotate"
}

variable "network_plugin" {
  description = "AKS network plugin."
  type        = string
  default     = "azure"
  validation {
    condition     = contains(["azure", "kubenet"], var.network_plugin)
    error_message = "network_plugin must be azure or kubenet."
  }
}

variable "network_policy" {
  description = "Network policy implementation."
  type        = string
  default     = "azure"
  nullable    = true
}

variable "load_balancer_sku" {
  description = "Load balancer SKU used by the AKS network profile."
  type        = string
  default     = "standard"
  validation {
    condition     = contains(["standard"], lower(var.load_balancer_sku))
    error_message = "AKS supports the Standard load balancer SKU."
  }
}

variable "outbound_type" {
  description = "AKS outbound routing type."
  type        = string
  default     = "loadBalancer"
}

variable "oidc_issuer_enabled" {
  description = "Enable the OIDC issuer for workload identity federation."
  type        = bool
  default     = true
}

variable "workload_identity_enabled" {
  description = "Enable Microsoft Entra Workload ID."
  type        = bool
  default     = true
}

variable "azure_policy_enabled" {
  description = "Enable Azure Policy for AKS."
  type        = bool
  default     = true
}

variable "tags" {
  description = "Tags applied to the AKS cluster."
  type        = map(string)
  default     = {}
}

variable "azure_active_directory_role_based_access_control_admin_group_object_ids" {
  description = "Microsoft Entra group object IDs granted AKS cluster administrator access."
  type        = list(string)
  default     = []
}

variable "azure_active_directory_role_based_access_control_tenant_id" {
  description = "Microsoft Entra tenant ID; null uses the subscription tenant."
  type        = string
  default     = null
  nullable    = true
}

variable "node_provisioning_mode" {
  description = "AKS node provisioning mode."
  type        = string
  default     = "Manual"
  validation {
    condition     = contains(["Auto", "Manual"], var.node_provisioning_mode)
    error_message = "node_provisioning_mode must be Auto or Manual."
  }
}

variable "node_provisioning_default_node_pools" {
  description = "Whether AKS should automatically provision default node pools."
  type        = string
  default     = "None"
  validation {
    condition     = contains(["Auto", "None"], var.node_provisioning_default_node_pools)
    error_message = "node_provisioning_default_node_pools must be Auto or None."
  }
}
