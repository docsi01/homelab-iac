resource "proxmox_download_file" "ubuntu_noble" {
  content_type = "import"
  datastore_id = "local"
  node_name    = var.node_name
  url          = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img"
  file_name    = "noble-server-cloudimg-amd64.qcow2" # must end in .qcow2 for import
}

resource "proxmox_virtual_environment_vm" "node" {
  for_each = local.nodes

  name            = each.key
  vm_id           = each.value.vm_id
  node_name       = var.node_name
  tags            = ["iac", each.value.role]
  on_boot         = true
  stop_on_destroy = true
  machine         = each.value.gpu ? "q35" : "pc"

  cpu {
    cores = each.value.cores
    type  = "host"
  }

  memory {
    dedicated = each.value.memory
  }

  startup {
    order    = each.value.role == "control-plane" ? 1 : 2
    up_delay = each.value.role == "control-plane" ? 30 : 10
  }

  # only new VMs need the shorter timeout
  lifecycle {
    ignore_changes = [agent[0].timeout]
  }

  agent {
    enabled = true
    timeout = "30s" # ansible installs the agent later and the IPs are static, no point in waiting longer
  }

  disk {
    datastore_id = "local-lvm"
    import_from  = proxmox_download_file.ubuntu_noble.id
    interface    = "virtio0"
    iothread     = true
    discard      = "on"
    size         = each.value.disk
  }

  dynamic "disk" {
    for_each = each.value.scratch_gb > 0 ? [1] : []
    content {
      datastore_id = "hdd"
      interface    = "virtio1"
      size         = each.value.scratch_gb
      file_format  = "raw"
      discard      = "on"
    }
  }

  network_device {
    bridge = "vmbr0"
  }

  initialization {
    datastore_id = "local-lvm"
    ip_config {
      ipv4 {
        address = "${each.value.ip}/24"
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

  dynamic "hostpci" {
    for_each = each.value.gpu ? [1] : []
    content {
      device  = "hostpci0"
      mapping = "p2200"
      pcie    = true
      rombar  = true
    }
  }
}