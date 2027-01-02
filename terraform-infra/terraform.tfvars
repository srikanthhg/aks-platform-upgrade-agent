resource_group_name   = "myRG"
location              = "eastus"
azure_subscription_id = "2cab150b-4433-4b0e-95a8-fabb980b3485"

container_app_environment_name = "my-container-agent-env"
acr_name                       = "upgradeagent" # name only, without .azurecr.io

container_apps = {
  frontend-ui = {
    image        = "aks-upgrade-agent-frontend:latest"
    cpu          = "0.5"
    memory       = "1Gi"
    min_replicas = 0
    max_replicas = 5

    secret_names = [
      "tenant-id",
      "frontend-client-id",
      "backend-api-scope",
    ]

    secret_environment_variables = {
      ENTRA_TENANT_ID = "tenant-id"
      ENTRA_CLIENT_ID = "frontend-client-id"
      API_SCOPE       = "backend-api-scope"
    }

    ingress = {
      target_port      = 8080
      external_enabled = true
      transport        = "auto"
    }
  }

  backend-api = {
    image        = "aks-upgrade-agent-backend:latest"
    cpu          = "0.5"
    memory       = "1Gi"
    min_replicas = 1
    max_replicas = 5

    environment_variables = {
      APP_ENVIRONMENT     = "production"
      AUTH_MODE           = "entra_id"
      ENTRA_REQUIRED_ROLE = "AKS.Upgrade.Operator"
    }

    secret_environment_variables = {
      ENTRA_TENANT_ID = "tenant-id"
      ENTRA_AUDIENCE  = "api-audience"
    }

    secret_names = ["tenant-id", "api-audience"]

    ingress = {
      target_port      = 8000
      external_enabled = false
    }
  }

  background-worker = {
    image        = "aks-upgrade-agent-worker:latest"
    cpu          = "0.5"
    memory       = "1Gi"
    min_replicas = 1
    max_replicas = 3

    environment_variables = {
      APP_ENVIRONMENT     = "production"
      AUTH_MODE           = "entra_id"
      ENTRA_REQUIRED_ROLE = "AKS.Upgrade.Operator"
    }

    secret_environment_variables = {
      ENTRA_TENANT_ID = "tenant-id"
      ENTRA_AUDIENCE  = "api-audience"
    }

    secret_names = ["tenant-id", "api-audience"]
  }
}

# PostgreSQL private endpoint mode. The endpoint subnet must be separate from
# the delegated subnet used by VNet-integrated PostgreSQL (not used in this mode).
postgres_server_name                     = "myaksupgrade"
postgres_version                         = "18"
postgres_delegated_subnet_id             = null
postgres_private_dns_zone_name           = "privatelink.postgres.database.azure.com"
postgres_private_dns_link_name           = "aks-upgrade-agent-postgres-link"
postgres_admin_username                  = "postgres"
postgres_storage_mb                      = 32768
postgres_storage_tier                    = "P6"
postgres_storage_type                    = "Premium_LRS"
postgres_backup_retention_days           = 7
postgres_sku_name                        = "GP_Standard_D2ds_v6"
postgres_zone                            = null
postgres_public_network_access_enabled   = false
postgres_password_auth_enabled           = true
postgres_app_auth_mode                   = "password"
postgres_enable_private_endpoint         = true
postgres_private_endpoint_name           = "myPostgresEndpoint"
postgres_private_service_connection_name = "myPostgresConnection"
postgres_private_subresource_names       = ["postgresqlServer"]
postgres_dns_zone_group_name             = "aksupgradeagent"
postgres_private_connection_manual       = false

postgres_active_directory_auth_enabled = true

postgres_tags = {
  environment = "dev"
  managed_by  = "terraform"
}

postgres_app_database = "aks_upgrade_agent"
postgres_app_username = "postgres"

openai_name                  = "aksupgradeagent"
openai_kind                  = "OpenAI"
openai_sku_name              = "S0"
openai_custom_subdomain_name = "aksupgradeagent"
openai_rai_policy_name       = "Microsoft.Default"
openai_public_network_access_enabled      = false
openai_local_auth_enabled                 = false
openai_auth_mode                          = "managed_identity"
openai_outbound_network_access_restricted = true
openai_deployment_name                    = "gpt-4-1"
openai_deployments = {
  "gpt-4-1" = {
    model_format  = "OpenAI"
    model_name    = "gpt-4.1"
    model_version = "2025-04-14"
    sku_name      = "Standard"
    capacity      = 10
  }
}
openai_tags = {
  environment = "dev"
  managed_by  = "terraform"
}

# Required network inputs are supplied after confirming the dedicated subnets.
aks_identity_type = "UserAssigned"
aks_subnet_name   = "Subnet-4" # a myvnet subnet other than Subnet-1 and subnet-pep

# Lets the worker read the cluster and run upgrades.
aks_agent_azure_role_definition_name = "Contributor"
# aks_user_assigned_identity_ids = []
aks_tags = {
  environment = "dev"
  managed_by  = "terraform"
  workload    = "aks-platform-upgrade-agent"
}

aks_kubernetes_version = "1.35"

# AKS node pools. default_pool_name selects the cluster's default_node_pool.
default_pool_name = "system"
node_pools = {
  system = {
    mode                      = "System"
    vm_size                   = "Standard_D2ps_v6"
    auto_scaling_enabled      = true
    node_count                = 1
    min_count                 = 1
    max_count                 = 3
    node_pool_max_pods        = 60
    node_pool_os_disk_size_gb = 130
  }
  # system2 = {
  #   mode                      = "System"
  #   vm_size                   = "Standard_D2ps_v6"
  #   auto_scaling_enabled      = true
  #   node_count                = 1
  #   min_count                 = 1
  #   max_count                 = 3
  #   node_pool_max_pods        = 60
  #   node_pool_os_disk_size_gb = 130
  # }
  # userpool = {
  #   mode                 = "User"
  #   vm_size              = "Standard_D2ps_v6"
  #   auto_scaling_enabled = true
  #   node_count           = 1
  #   min_count            = 1
  #   max_count            = 3
  #   node_pool_max_pods        = 60
  #   node_pool_os_disk_size_gb = 130
  # }
  # userpool2 = {
  #   mode                 = "User"
  #   vm_size              = "Standard_D2as_v7"
  #   auto_scaling_enabled = true
  #   node_count           = 1
  #   min_count            = 1
  #   max_count            = 3
  #   node_pool_max_pods        = 60
  #   node_pool_os_disk_size_gb = 130
  # }
}

# data.tf variables
postgres_virtual_network_name = "myRG-vnet"
common_managed_identity_name  = "myManagedIdentity-eastus"
key_vault_name                = "myAksUpgradeKv"
private_endpoint_subnet_name  = "subnet-pep"
container_secrets = {
  "tenant-id"          = ""
  "frontend-client-id" = ""
  "backend-api-scope"  = ""
  "api-audience"       = ""
}
cors_allowed_origins = ""
