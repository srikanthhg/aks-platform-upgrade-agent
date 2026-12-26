variable "resource_group_name" {
  description = "The name of the resource group containing the virtual network."
  type        = string
}
variable "location" {
  description = "The Azure region in which to create the PostgreSQL server."
  type        = string
  default     = "eastus"
}
variable "postgres_version" {
  description = "The version of PostgreSQL to use."
  type        = string
  default     = "18"
}
variable "delegated_subnet_id" {
  description = "The ID of the subnet for the PostgreSQL server."
  type        = string
}
variable "virtual_network_name" {
  description = "The name of the virtual network containing the subnet."
  type        = string
}
variable "private_dns_zone_name" {
  description = "The name of the private DNS zone for the PostgreSQL server."
  type        = string
}
variable "virtual_network_id" {
  description = "The ID of the virtual network to link to the private DNS zone."
  type        = string
}
variable "postgres_admin_username" {
  description = "The administrator username for the PostgreSQL server."
  type        = string
}
variable "postgres_admin_password" {
  description = "The administrator password for the PostgreSQL server."
  type        = string
  sensitive   = true
}
variable "postgres_storage_mb" {
  description = "The storage size in MB for the PostgreSQL server."
  type        = number
  default     = 32000
}
variable "postgres_server_name" {
  type        = string  
}
variable "postgres_storage_tier" {
  description = "The storage tier for the PostgreSQL server."
  type        = string
  default     = "P6"
}
variable "postgres_storage_type" {
  type    = string
  default = "Premium_LRS"

  validation {
    condition     = contains(["Premium_LRS", "PremiumV2_LRS"], var.postgres_storage_type)
    error_message = "Allowed values are Premium_LRS or PremiumV2_LRS."
  }
}
variable "enable_private_endpoint" {
  type = bool
}
variable "postgres_backup_retention_days" {
  description = "The number of days to retain backups for the PostgreSQL server."
  type        = number
  default     = 7
}

variable "identity" {
  description = "The identity configuration for the PostgreSQL server."
  type = object({
    type         = string
    identity_ids = optional(list(string))
  })
  default = {
    type         = "None"
    identity_ids = []
  }
}
variable "postgres_active_directory_auth_enabled" {
  description = "Whether Active Directory authentication is enabled for the PostgreSQL server."
  type        = bool
  default     = false
}
variable "postgres_sku_name" {
  description = "The SKU name for the PostgreSQL server."
  type        = string
  default     = "B_Standard_B1ms"
}
variable "postgres_zone" {
  description = "The availability zone for the PostgreSQL server."
  type        = string
  default     = ""
}
variable "postgres_public_network_access_enabled" {
  description = "Whether public network access is enabled for the PostgreSQL server."
  type        = bool
  default     = false
}
variable "postgres_server_id" {
  description = "The ID of the PostgreSQL server for the private endpoint."
  type        = string
}
variable "private_endpoint_name" {
  description = "Name of the private endpoint"
  type        = string
}
variable "private_service_connection_name" {
  description = "Name of the private service connection"
  type        = string
}
variable "subresource_names" {
  description = "List of subresource names for the private service connection"
  type        = list(string)
}
variable "is_manual_connection" {
  description = "Indicates whether the private service connection is manual"
  type        = bool
  default     = false
}
variable "pe_subnet_id" {
  type = string  
}
variable "postgres_dns_zone_group_name" {
  type  = string
}
