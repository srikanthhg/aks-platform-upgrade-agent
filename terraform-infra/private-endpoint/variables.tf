variable "resource_group_name" {
  description = "The name of the resource group in which to create the PostgreSQL server."
  type        = string
}
variable "location" {
  description = "The Azure region in which to create the PostgreSQL server."
  type        = string
  default     = "eastus"
}
variable "delegated_subnet_id" {
  description = "The ID of the subnet for the PostgreSQL server."
  type        = string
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
variable "postgres_dns_zone_group_name" {
  type  = string
}
variable "private_dns_zone_ids" {
  type = list(string) 
}
variable "enable_private_endpoint" {
  type = string
}