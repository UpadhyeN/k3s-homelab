
variable "clusters" {
  description = "Local K3s clusters"

  type = map(object({
    servers   = number
    agents    = number
    http_port = number
  }))

  default = {
    dev = {
      servers   = 1
      agents    = 1
      http_port = 8081
    }
  }
}
