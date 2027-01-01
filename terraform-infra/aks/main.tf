resource "azurerm_kubernetes_cluster" "this" {
  name                = var.name
  location            = var.location
  resource_group_name = var.resource_group_name
  dns_prefix          = var.dns_prefix

  kubernetes_version        = var.kubernetes_version
  sku_tier                  = var.sku_tier
  private_cluster_enabled   = var.private_cluster_enabled
  local_account_disabled    = var.local_account_disabled
  automatic_upgrade_channel = var.automatic_upgrade_channel

  node_provisioning_profile {
    mode               = var.node_provisioning_mode
    default_node_pools = var.node_provisioning_default_node_pools
  }

  default_node_pool {
    name                        = var.default_pool_name
    vm_size                     = local.default_pool.vm_size
    node_count                  = local.default_pool.node_count
    auto_scaling_enabled        = local.default_pool.auto_scaling_enabled
    min_count                   = local.default_pool.auto_scaling_enabled ? local.default_pool.min_count : null
    max_count                   = local.default_pool.auto_scaling_enabled ? local.default_pool.max_count : null
    node_labels                 = local.default_pool.node_labels
    max_pods                    = local.default_pool.node_pool_max_pods
    os_disk_size_gb             = local.default_pool.node_pool_os_disk_size_gb
    type                        = var.default_node_pool_type
    vnet_subnet_id              = var.vnet_subnet_id
    temporary_name_for_rotation = var.temporary_name_for_rotation
  }

  identity {
    type         = var.identity_type
    identity_ids = contains(["UserAssigned", "SystemAssigned, UserAssigned"], var.identity_type) ? var.identity_ids : null
  }

  role_based_access_control_enabled = var.role_based_access_control_enabled

  dynamic "azure_active_directory_role_based_access_control" {
    for_each = var.azure_active_directory_role_based_access_control_enabled ? [true] : []

    content {
      azure_rbac_enabled     = var.azure_rbac_enabled
      admin_group_object_ids = var.azure_active_directory_role_based_access_control_admin_group_object_ids
      tenant_id              = var.azure_active_directory_role_based_access_control_tenant_id
    }
  }

  network_profile {
    network_plugin    = var.network_plugin
    network_policy    = var.network_policy
    load_balancer_sku = var.load_balancer_sku
    outbound_type     = var.outbound_type
  }

  oidc_issuer_enabled       = var.oidc_issuer_enabled
  workload_identity_enabled = var.workload_identity_enabled
  azure_policy_enabled      = var.azure_policy_enabled

  tags = var.tags

  lifecycle {
    precondition {
      condition     = local.default_pool.mode == "System"
      error_message = "The default node pool must have mode System."
    }

    precondition {
      condition = !local.default_pool.auto_scaling_enabled || (
        local.default_pool.min_count <= local.default_pool.node_count &&
        local.default_pool.node_count <= local.default_pool.max_count
      )
      error_message = "When autoscaling is enabled, node_count must be between min_count and max_count."
    }

    precondition {
      condition     = !local.default_pool.auto_scaling_enabled || var.default_node_pool_type == "VirtualMachineScaleSets"
      error_message = "AKS autoscaling requires the default node pool type to be VirtualMachineScaleSets."
    }

    precondition {
      condition = (
        var.identity_type == "SystemAssigned" && length(var.identity_ids) == 0
        ) || (
        var.identity_type == "UserAssigned" && length(var.identity_ids) > 0
        ) || (
        var.identity_type == "SystemAssigned, UserAssigned" && length(var.identity_ids) > 0
      )
      error_message = "Provide identity_ids only for UserAssigned or SystemAssigned, UserAssigned identity modes."
    }

    precondition {
      condition     = !var.azure_rbac_enabled || (var.role_based_access_control_enabled && var.azure_active_directory_role_based_access_control_enabled)
      error_message = "Azure RBAC requires Kubernetes RBAC and the Microsoft Entra RBAC integration block to be enabled."
    }

    precondition {
      condition     = !var.local_account_disabled || (var.role_based_access_control_enabled && var.azure_active_directory_role_based_access_control_enabled)
      error_message = "Disabling local accounts requires Kubernetes RBAC and Microsoft Entra integration."
    }

    precondition {
      condition     = !var.workload_identity_enabled || var.oidc_issuer_enabled
      error_message = "Workload Identity requires the OIDC issuer to be enabled."
    }
  }
}
