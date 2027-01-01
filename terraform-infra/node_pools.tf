variable "node_pools" {
  description = "All AKS node pools. The map key is the pool name; mode is System or User."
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
}

variable "default_pool_name" {
  description = "Key in node_pools that becomes the AKS default (system) node pool."
  type        = string
  default     = "system"
}
