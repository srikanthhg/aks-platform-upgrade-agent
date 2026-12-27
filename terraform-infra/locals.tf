locals {
  backend_api_host = trimprefix(module.containerapps["backend-api"].container_app_endpoint, "https://")
}