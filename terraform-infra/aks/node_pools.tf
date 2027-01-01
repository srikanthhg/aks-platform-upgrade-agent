variable "node_pools" {
  description = "All node pools. The map key is the pool name; mode is System or User."
  type = map(object({
    mode                      = optional(string, "User")
    vm_size                   = string
    node_count                = optional(number, 1)
    auto_scaling_enabled      = optional(bool, false)
    min_count                 = optional(number)
    max_count                 = optional(number)
    node_pool_max_pods        = optional(number, 60)
    node_pool_os_disk_size_gb = optional(number, 130)
    node_labels               = optional(map(string), {})
    node_taints               = optional(list(string), [])
  }))

  validation {
    condition     = alltrue([for p in values(var.node_pools) : contains(["System", "User"], p.mode)])
    error_message = "mode must be System or User."
  }
}

variable "default_pool_name" {
  description = "Key in node_pools that becomes the cluster's default_node_pool."
  type        = string
}

locals {
  default_pool = var.node_pools[var.default_pool_name]
}

# Every pool except the default one
resource "azurerm_kubernetes_cluster_node_pool" "additional" {
  for_each = { for name, pool in var.node_pools : name => pool if name != var.default_pool_name }

  name                  = each.key
  kubernetes_cluster_id = azurerm_kubernetes_cluster.this.id
  mode                  = each.value.mode
  vm_size               = each.value.vm_size
  node_count            = each.value.node_count
  auto_scaling_enabled  = each.value.auto_scaling_enabled
  min_count             = each.value.auto_scaling_enabled ? each.value.min_count : null
  max_count             = each.value.auto_scaling_enabled ? each.value.max_count : null
  max_pods              = each.value.node_pool_max_pods
  os_disk_size_gb       = each.value.node_pool_os_disk_size_gb   
  vnet_subnet_id        = var.vnet_subnet_id
  node_labels           = each.value.node_labels
  node_taints           = each.value.node_taints
  tags                  = var.tags
}
