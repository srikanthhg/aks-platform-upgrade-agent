output "container_app_endpoint" {
  description = "The endpoint for each Container App with ingress enabled."
  value = {
    for name, app in module.container_apps : name => app.container_app_endpoint
  }
}

output "postgres_serverid" {
  value = module.postgres.postgres_server_id
}

output "postgres_host_name" {
  value = module.postgres.postgres_host_name
}