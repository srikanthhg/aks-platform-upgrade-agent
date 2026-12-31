variable "resource_group_name" {
  description = "Resource group for PostgreSQL and its private DNS zone."
  type        = string
}

variable "location" {
  description = "Azure region for PostgreSQL."
  type        = string
}

variable "postgres_version" {
  description = "Azure Database for PostgreSQL Flexible Server engine version."
  type        = string
  validation {
    condition     = contains(["12", "13", "14", "15", "16", "17", "18"], var.postgres_version)
    error_message = "Select a PostgreSQL major version supported by Azure Database for PostgreSQL Flexible Server."
  }
}

variable "delegated_subnet_id" {
  description = "Delegated subnet ID, required when using VNet-integrated private access instead of a private endpoint."
  type        = string
  default     = null
  nullable    = true
}

variable "private_dns_zone_name" {
  description = "Fully qualified private DNS zone name appropriate for the selected PostgreSQL networking mode."
  type        = string
  validation {
    condition     = endswith(var.private_dns_zone_name, ".postgres.database.azure.com")
    error_message = "The PostgreSQL private DNS zone must end with .postgres.database.azure.com."
  }
}

variable "private_dns_zone_virtual_network_link_name" {
  description = "Name of the private DNS zone VNet link."
  type        = string
}

variable "virtual_network_id" {
  description = "VNet resource ID linked to the PostgreSQL private DNS zone."
  type        = string
}

variable "postgres_admin_username" {
  description = "PostgreSQL administrator username. Required when password authentication is enabled."
  type        = string
  default     = null
  nullable    = true
}

variable "postgres_admin_password" {
  description = "PostgreSQL administrator password. Supply through a secure variable source, not a committed tfvars file."
  type        = string
  sensitive   = true
  default     = null
  nullable    = true
}

variable "postgres_active_directory_tenant_id" {
  description = "Microsoft Entra tenant ID used for PostgreSQL authentication."
  type        = string
  default     = null
  nullable    = true
}

variable "entra_administrator" {
  description = "Microsoft Entra user, group, or service principal configured as the PostgreSQL Entra administrator."
  type = object({
    object_id      = string
    principal_name = string
    principal_type = string
  })
  default  = null
  nullable = true
  validation {
    condition     = var.entra_administrator == null || contains(["Group", "ServicePrincipal", "User"], var.entra_administrator.principal_type)
    error_message = "PostgreSQL Entra administrator principal_type must be Group, ServicePrincipal, or User."
  }
}

variable "postgres_server_name" {
  description = "PostgreSQL Flexible Server name."
  type        = string
}

variable "postgres_storage_tier" {
  description = "PostgreSQL storage performance tier."
  type        = string
  default     = "P6"
  validation {
    condition     = contains(["P4", "P6", "P10", "P15", "P20", "P30", "P40", "P50"], var.postgres_storage_tier)
    error_message = "Unsupported PostgreSQL storage tier."
  }
}

variable "postgres_storage_type" {
  description = "PostgreSQL storage type."
  type        = string
  default     = "Premium_LRS"
  validation {
    condition     = contains(["Premium_LRS", "PremiumV2_LRS"], var.postgres_storage_type)
    error_message = "Allowed values are Premium_LRS or PremiumV2_LRS."
  }
}

variable "enable_private_endpoint" {
  description = "Create a private endpoint for PostgreSQL instead of delegated-subnet VNet integration."
  type        = bool
  default     = true
  validation {
    condition     = var.enable_private_endpoint || var.delegated_subnet_id != null
    error_message = "delegated_subnet_id is required when private endpoint mode is disabled."
  }
}

variable "postgres_backup_retention_days" {
  description = "Backup retention in days."
  type        = number
  default     = 7
  validation {
    condition     = var.postgres_backup_retention_days >= 7 && var.postgres_backup_retention_days <= 35
    error_message = "PostgreSQL backup retention must be between 7 and 35 days."
  }
}

variable "identity" {
  description = "PostgreSQL server managed identity configuration."
  type = object({
    type         = string
    identity_ids = optional(list(string), [])
  })
  default = {
    type         = "None"
    identity_ids = []
  }
  validation {
    condition = contains(["None", "SystemAssigned", "UserAssigned", "SystemAssigned, UserAssigned"], var.identity.type) && (
      contains(["None", "SystemAssigned"], var.identity.type) ? length(var.identity.identity_ids) == 0 : length(var.identity.identity_ids) > 0
    )
    error_message = "Use no identity_ids for None or SystemAssigned; provide identity_ids for UserAssigned identity modes."
  }
}

variable "postgres_active_directory_auth_enabled" {
  description = "Enable Microsoft Entra authentication for PostgreSQL."
  type        = bool
  default     = false
}

variable "postgres_password_auth_enabled" {
  description = "Enable password authentication for PostgreSQL."
  type        = bool
  default     = true
}

variable "postgres_sku_name" {
  description = "PostgreSQL Flexible Server compute SKU."
  type        = string
}

variable "postgres_zone" {
  description = "Availability zone. Null lets Azure select the zone."
  type        = string
  default     = null
  nullable    = true
}

variable "postgres_high_availability_mode" {
  description = "High availability mode for PostgreSQL Flexible Server."
  type        = string
  default     = "Disabled"
  validation {
    condition     = contains(["Disabled", "ZoneRedundant"], var.postgres_high_availability_mode)
    error_message = "PostgreSQL high availability mode must be Disabled or ZoneRedundant."
  }
}

variable "postgres_standby_availability_zone" {
  description = "Availability zone for the standby server in ZoneRedundant mode."
  type        = string
  default     = null
  nullable    = true
  validation {
    condition     = var.postgres_standby_availability_zone == null || contains(["1", "2", "3"], var.postgres_standby_availability_zone)
    error_message = "Standby availability zone must be null, 1, 2, or 3."
  }
}

variable "postgres_storage_mb" {
  description = "Allocated PostgreSQL storage in MB."
  type        = number
  default     = 32768
  validation {
    condition     = var.postgres_storage_mb >= 32768
    error_message = "PostgreSQL storage must be at least 32768 MB."
  }
}

variable "postgres_public_network_access_enabled" {
  description = "Whether public network access is enabled."
  type        = bool
  default     = false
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
  default     = ["postgresqlServer"]
}

variable "is_manual_connection" {
  description = "Whether the private service connection requires manual approval."
  type        = bool
  default     = false
}

variable "pe_subnet_id" {
  description = "Subnet ID for the PostgreSQL private endpoint."
  type        = string
}

variable "postgres_dns_zone_group_name" {
  description = "Private DNS zone group name."
  type        = string
}

variable "tags" {
  description = "Tags applied to PostgreSQL."
  type        = map(string)
  default     = {}
}

variable "application_database_name" {
  description = "Database created for the application."
  type        = string
}

variable "application_database_charset" {
  description = "Character set used by the application database."
  type        = string
  default     = "UTF8"
}

variable "private_endpoint_location" {
  description = "Region of the VNet that holds the private endpoint."
  type        = string
}

variable "application_database_collation" {
  description = "Collation used by the application database."
  type        = string
  default     = "en_US.utf8"
}
