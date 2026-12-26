locals {
  backend_api_host = trimprefix(module.container_apps["backend-api"].container_app_endpoint, "https://")
}