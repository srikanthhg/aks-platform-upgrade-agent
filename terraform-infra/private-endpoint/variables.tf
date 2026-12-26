variable "enabled" {
  description = "Whether to create the private endpoint."
  type        = bool
  default     = true
}

variable "resource_group_name" {
  description = "Resource group for the private endpoint."
  type        = string
}

variable "location" {
  description = "Azure region for the private endpoint."
  type        = string
}

variable "subnet_id" {
  description = "Subnet resource ID for the private endpoint."
  type        = string
}

variable "private_connection_resource_id" {
  description = "Target Azure resource ID for the private connection."
  type        = string
}

variable "private_endpoint_name" {
  description = "Private endpoint name."
  type        = string
}

variable "private_service_connection_name" {
  description = "Private service connection name."
  type        = string
}

variable "subresource_names" {
  description = "Private Link subresource names."
  type        = list(string)
}

variable "is_manual_connection" {
  description = "Whether the connection requires manual approval."
  type        = bool
  default     = false
}

variable "private_dns_zone_group_name" {
  description = "Private DNS zone group name."
  type        = string
  default     = "default"
}

variable "private_dns_zone_ids" {
  description = "Private DNS zone IDs to associate with the endpoint."
  type        = list(string)
  default     = []
}
