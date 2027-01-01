variable "additional_node_pools" {
  description = "Extra AKS node pools. The map key is the pool name; mode is System or User."
  type = map(object({
    mode                 = optional(string, "User")
    vm_size              = string
    node_count           = optional(number, 1)
    auto_scaling_enabled = optional(bool, true)
    min_count            = optional(number, 1)
    max_count            = optional(number, 2)
    node_labels          = optional(map(string), {})
    node_taints          = optional(list(string), [])
  }))
  default = {}
}
