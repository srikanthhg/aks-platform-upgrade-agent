variable "additional_node_pools" {
  description = "Extra node pools. The map key is the pool name; mode is System or User."
  type = map(object({
    mode                 = optional(string, "User")
    vm_size              = string
    node_count           = optional(number, 1)
    auto_scaling_enabled = optional(bool, false)
    min_count            = optional(number)
    max_count            = optional(number)
    node_labels          = optional(map(string), {})
    node_taints          = optional(list(string), [])
  }))
  default = {}

  validation {
    condition     = alltrue([for p in values(var.additional_node_pools) : contains(["System", "User"], p.mode)])
    error_message = "mode must be System or User."
  }
}

resource "azurerm_kubernetes_cluster_node_pool" "additional" {
  for_each = var.additional_node_pools

  name                  = each.key
  kubernetes_cluster_id = azurerm_kubernetes_cluster.this.id
  mode                  = each.value.mode
  vm_size               = each.value.vm_size
  node_count            = each.value.node_count
  auto_scaling_enabled  = each.value.auto_scaling_enabled
  min_count             = each.value.auto_scaling_enabled ? each.value.min_count : null
  max_count             = each.value.auto_scaling_enabled ? each.value.max_count : null
  vnet_subnet_id        = var.vnet_subnet_id
  node_labels           = each.value.node_labels
  node_taints           = each.value.node_taints
  tags                  = var.tags
}
