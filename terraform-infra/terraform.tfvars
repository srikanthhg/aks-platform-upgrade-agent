resource_group_name = "myRG"
container_apps = {
  frontend-ui = {
    image  = "srikanthhg/aks-upgrade-agent-frontend:latest"
    cpu    = "0.5"
    memory = "1Gi"
    secret_names = [
      "docker-hub-password",
      "tenant-id",
      "frontend-client-id",
      "backend-api-scope",
    ]
    secret_environment_variables = {
      "ENTRA_TENANT_ID"  = "tenant-id"
      "ENTRA_CLIENT_ID"  = "frontend-client-id"
      "API_SCOPE"        = "backend-api-scope"
      "BACKEND_API_HOST" = "backend-api-host"
    }
    ingress = {
      target_port      = 8080
      external_enabled = true
      transport        = "auto"
    }
  }

  backend-api = {
    image        = "srikanthhg/aks-upgrade-agent-backend:latest"
    cpu          = "0.5"
    memory       = "1Gi"
    secret_names = ["docker-hub-password", "backend-api-scope", "postgres-hostname"]
    environment_variables = {
      "APP_ENVIRONMENT"      = "production"
      "AUTH_MODE"            = "entra_id"
      "CORS_ALLOWED_ORIGINS" = "module.container_apps[\"frontend-ui\"].container_app_endpoint"
      "ENTRA_REQUIRED_ROLE"  = "AKS.Upgrade.Operator"
    }
    secret_environment_variables = {

      "ENTRA_TENANT_ID" = "tenant-id"
      "ENTRA_AUDIENCE"  = "backend-api-scop"
      "DATABASE_URL"    = "postgres-hostname"
    }
    ingress = {
      target_port      = 8000
      external_enabled = false
    }
  }

  background-worker = {
    image        = "srikanthhg/aks-upgrade-agent-worker:latest"
    cpu          = "0.5"
    memory       = "1Gi"
    secret_names = ["docker-hub-password"]
    environment_variables = {
      "APP_ENVIRONMENT" = "production"
      "AUTH_MODE"       = "entra_id"
    }
    secret_environment_variables = {

      "ENTRA_TENANT_ID" = "tenant-id"
      "ENTRA_AUDIENCE"  = "backend-api-scope"
      "POSTGRES_HOST"   = "module.postgres.postgres_host_name"
    }
  }
}

container_secrets = {
  "docker-hub-password" = "",
  "tenant-id"           = "",
  "frontend-client-id"  = "",
  "backend-api-scope"   = "",
  "backend-api-host"    = ""

  # backend secrets
  "backend-api-scop" = ""
  "postgres-hostname" = ""

}