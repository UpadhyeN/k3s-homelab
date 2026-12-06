
output "clusters" {
  description = "Created Kubernetes contexts"

  value = {
    for name in keys(var.clusters) :
    name => "k3d-${name}"
  }
}

output "application_endpoints" {
  description = "Local HTTP endpoints"

  value = {
    for name, config in var.clusters :
    name => "http://localhost:${config.http_port}"
  }
}
