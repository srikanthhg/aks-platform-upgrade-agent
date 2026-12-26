resource "azurerm_kubernetes_cluster" "this" {
  name                = var.name
  location            = var.location
  resource_group_name = var.resource_group_name
  dns_prefix          = var.dns_prefix

  kubernetes_version        = var.kubernetes_version
  sku_tier                  = var.sku_tier
  private_cluster_enabled   = var.private_cluster_enabled
  local_account_disabled    = var.local_account_disabled
  automatic_channel_upgrade = var.automatic_channel_upgrade

  default_node_pool {
    name                         = var.default_node_pool_name
    vm_size                      = var.default_node_pool_vm_size
    node_count                   = var.default_node_pool_node_count
    enable_auto_scaling          = true
    min_count                    = var.default_node_pool_min_count
    max_count                    = var.default_node_pool_max_count
    max_pods                     = var.default_node_pool_max_pods
    os_disk_size_gb              = var.default_node_pool_os_disk_size_gb
    type                         = "VirtualMachineScaleSets"
    vnet_subnet_id               = var.vnet_subnet_id
    temporary_name_for_rotation = var.temporary_name_for_rotation
  }

  identity {
    type         = var.identity_type
    identity_ids = var.identity_type == "UserAssigned" ? var.identity_ids : null
  }

  role_based_access_control_enabled = true

  azure_active_directory_role_based_access_control {
    azure_rbac_enabled = true
  }

  network_profile {
    network_plugin    = var.network_plugin
    network_policy    = var.network_policy
    load_balancer_sku = "standard"
    outbound_type     = var.outbound_type
  }

  oidc_issuer_enabled       = var.oidc_issuer_enabled
  workload_identity_enabled = var.workload_identity_enabled
  azure_policy_enabled      = var.azure_policy_enabled

  tags = var.tags

  lifecycle {
    precondition {
      condition     = var.default_node_pool_min_count <= var.default_node_pool_node_count && var.default_node_pool_node_count <= var.default_node_pool_max_count
      error_message = "The default node pool node_count must be between min_count and max_count."
    }

    precondition {
      condition     = (var.identity_type == "SystemAssigned" && length(var.identity_ids) == 0) || (var.identity_type == "UserAssigned" && length(var.identity_ids) > 0)
      error_message = "Use no identity_ids with SystemAssigned, and provide at least one user-assigned identity ID with UserAssigned."
    }
  }
}
