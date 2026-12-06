
terraform {
  required_version = ">= 1.4.0"
}

resource "terraform_data" "k3s_cluster" {
  for_each = var.clusters

  input = {
    name      = each.key
    servers   = each.value.servers
    agents    = each.value.agents
    http_port = each.value.http_port
  }

  triggers_replace = [
    jsonencode(each.value)
  ]

  provisioner "local-exec" {
    command = <<-EOT
      k3d cluster create "${self.input.name}" \
        --servers ${self.input.servers} \
        --agents ${self.input.agents} \
        --port "${self.input.http_port}:80@loadbalancer" \
        --wait \
        --timeout 120s
    EOT
  }

  provisioner "local-exec" {
    when = destroy

    command = "k3d cluster delete ${self.input.name}"
  }
}
