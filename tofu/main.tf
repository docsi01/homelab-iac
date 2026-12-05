resource "proxmox_download_file" "ubuntu_noble" {
  content_type = "import"
  datastore_id = "local"
  node_name    = var.node_name
  url          = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img"
  file_name    = "noble-server-cloudimg-amd64.qcow2" # must end in .qcow2 for import
}

resource "proxmox_virtual_environment_vm" "test" {
  name            = "iac-test"
  vm_id           = 200
  node_name       = var.node_name
  stop_on_destroy = true # we have no guest agent yet

  cpu {
    cores = 2
    type  = "host"
  }

  memory {
    dedicated = 4096
  }

  agent {
    enabled = false # turned on once the agent is installed
  }

  disk {
    datastore_id = "local-lvm"
    import_from  = proxmox_download_file.ubuntu_noble.id
    interface    = "virtio0"
    iothread     = true
    discard      = "on"
    size         = 40
  }

  network_device {
    bridge = "vmbr0"
  }

  initialization {
    datastore_id = "local-lvm"
    ip_config {
      ipv4 {
        address = "192.168.88.120/24"
        gateway = "192.168.88.1"
      }
    }
    dns {
      servers = ["192.168.88.1"]
    }
    user_account {
      username = "docsi"
      keys     = [var.ssh_public_key]
    }
  }
}