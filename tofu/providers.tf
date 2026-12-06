terraform {
  required_providers {
    proxmox = {
      source = "bpg/proxmox"
    }
  }
}

provider "proxmox" {
  endpoint = var.proxmox_endpoint
  insecure = true # self-signed Proxmox cert; we can add the CA later
  # API token comes from the PROXMOX_VE_API_TOKEN environment variable
}