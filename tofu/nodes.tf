locals {
  nodes = {
    "k8s-cp-1" = { vm_id = 200, ip = "192.168.88.120", cores = 2, memory = 4096, disk = 40, role = "control-plane", gpu = false, scratch_gb = 0 }
    "k8s-w-1"  = { vm_id = 201, ip = "192.168.88.121", cores = 2, memory = 4096, disk = 40, role = "worker", gpu = false, scratch_gb = 0 }
    "k8s-w-2"  = { vm_id = 202, ip = "192.168.88.122", cores = 2, memory = 4096, disk = 40, role = "worker", gpu = false, scratch_gb = 0 }
    "k8s-w-3"  = { vm_id = 203, ip = "192.168.88.123", cores = 4, memory = 8192, disk = 100, role = "worker", gpu = true, scratch_gb = 400} # GPU + Jellyfin node
    "k8s-w-4"  = { vm_id = 204, ip = "192.168.88.124", cores = 2, memory = 4096, disk = 40, role = "worker", gpu = false, scratch_gb = 0}
  }
}