# homelab-iac

Infrastructure as Code for my Proxmox + Kubernetes homelab. The goal is that the whole
cluster can be rebuilt from this repository, starting from a bare Proxmox host.

> **Status: work in progress.** Milestones are tracked in the [Roadmap](#roadmap).
> Only what is checked off there is implemented and tested.

## Overview

| Layer | Tool | What it does |
|---|---|---|
| Virtual machines | OpenTofu + `bpg/proxmox` provider | Downloads the Ubuntu cloud image, creates the VMs with cloud-init (user, SSH key, static IP) |
| Node configuration | Ansible | Container runtime, kubeadm, `nfs-common`, joining nodes, optional NVIDIA GPU setup |
| Applications | Kubernetes manifests / Helm | MetalLB, Traefik, NFS provisioner, Homepage, Uptime Kuma, Jellyfin, ... |

```
OpenTofu  ->  VMs exist and are sized correctly
Ansible   ->  VMs become Kubernetes nodes
kubectl / Helm  ->  apps run on the cluster
```

## Hardware and network

- **Host:** Intel i9-10900X, 64 GB DDR4, Proxmox VE 9
- **GPU:** NVIDIA Quadro P2200 (Pascal), passed through to one VM for Jellyfin transcoding
- **Storage:** local-lvm for VM disks, QNAP NAS over NFS for backups, media and PVCs
- **Router:** MikroTik (192.168.88.1), LAN 192.168.88.0/24
- **Kubernetes:** kubeadm, containerd, flannel, MetalLB (L2) + Traefik ingress

| Range | Use |
|---|---|
| 192.168.88.10 - .99 | DHCP pool |
| 192.168.88.100 - .110 | MetalLB pool (Traefik on .100) |
| 192.168.88.120 - .129 | Cluster nodes created by this repo (planned) |
| VM IDs 200 - 209 | Reserved for VMs created by this repo |

## Repository layout

```
homelab-iac/
├── tofu/       # OpenTofu: Proxmox VMs + cloud-init
├── ansible/    # inventory, roles and playbooks (planned)
├── k8s/        # Kubernetes manifests (planned)
└── README.md
```

## Prerequisites

On your workstation:
- [OpenTofu](https://opentofu.org/) (tested with 1.13)
- Git
- An SSH key pair for the VMs (for example `ed25519`)

On the Proxmox host (one-time preparation, done by hand):

1. **Storage content types.** The `local` storage must allow `import` (for cloud images)
   and `snippets` (for cloud-init files later):
   ```bash
   pvesm set local --content import,backup,vztmpl,iso,snippets
   ```
2. **A dedicated automation user and API token** (do not use `root`):
   ```bash
   pveum user add tofu@pve --comment "OpenTofu automation"
   pveum aclmod / -user tofu@pve -role PVEAdmin
   pveum user token add tofu@pve provider --privsep 0
   ```
   The token secret is printed **once**. Store it in a password manager.
3. **Permission to download images from a URL.** Proxmox requires
   `Datastore.AllocateTemplate` on the storage plus either `Sys.Modify` on `/` or the
   narrower `Sys.AccessNetwork` on the node. `PVEAdmin` does not include the latter, so
   grant it on the node only:
   ```bash
   pveum role add TofuNet -privs "Sys.AccessNetwork"
   pveum aclmod /nodes/<node-name> -user tofu@pve -role TofuNet
   ```

## Usage

```powershell
cd tofu

# The token is read from the environment, never from a file.
# Format: USER@REALM!TOKENID=SECRET
$env:PROXMOX_VE_API_TOKEN = Read-Host "Token"

# Copy the example variables and edit them (terraform.tfvars is gitignored)
#   proxmox_endpoint = "https://<proxmox-ip>:8006/"
#   node_name        = "<proxmox-node-name>"
#   ssh_public_key   = "ssh-ed25519 AAAA... comment"

tofu init
tofu validate
tofu plan
tofu apply

ssh -i ~/.ssh/<key> <user>@192.168.88.120

tofu destroy   # tear everything down again
```

## Secrets

Nothing secret is stored in this repository.

- The Proxmox API token comes from the `PROXMOX_VE_API_TOKEN` environment variable.
- `terraform.tfvars`, `*.tfstate*`, `.terraform/` and key files are listed in `.gitignore`.
  State files can contain secrets, so back them up privately instead of committing them.
- Commit `.terraform.lock.hcl`: it pins the provider version.
- Planned: `sops` + `age` (or Ansible Vault) for application secrets.

## Notes and lessons learned

- **Provider rename:** `proxmox_virtual_environment_download_file` is deprecated in favour of
  `proxmox_download_file` and will be removed in v1.0.
- **Cloud image import:** the file name must end in `.qcow2` so Proxmox recognises the
  format for import.
- **HTTP 403 "Permission check failed" on download:** missing `Sys.AccessNetwork` (see
  Prerequisites, step 3).
- **Guest agent:** disabled for the first test VM. If it is enabled but not installed, the
  provider can wait for it. The agent is installed by the Ansible base role later.
- **Pascal GPUs and drivers:** the NVIDIA 580 branch is the last one with Pascal support;
  590 and newer do not support these cards.
- **High availability:** a three-node control plane protects against VM or upgrade problems,
  not against failure of the single Proxmox host.

## Related

The Kubernetes manifests for the running applications (Homepage, Uptime Kuma, Jellyfin,
the etcd backup job, ...) are kept alongside the lab and will move into `k8s/`.