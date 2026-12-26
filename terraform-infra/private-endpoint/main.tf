resource azurerm_private_endpoint "example" {
  name                = var.private_endpoint_name
  resource_group_name = var.resource_group_name
  location            = var.location
  subnet_id           = var.delegated_subnet_id

  private_service_connection {
    name                           = var.private_service_connection_name
    private_connection_resource_id = var.postgres_server_id
    is_manual_connection           = var.is_manual_connection
    subresource_names              = var.subresource_names
  }

  private_dns_zone_group {
    name = var.postgres_dns_zone_group_name
    private_dns_zone_ids = var.private_dns_zone_ids
  }
}