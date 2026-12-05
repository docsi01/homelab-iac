# homelab-iac

Infrastructure as Code for my Proxmox + Kubernetes homelab. The whole cluster is rebuilt
from this repository, starting from a bare Proxmox host:

```
OpenTofu  ->  creates the VMs
Ansible   ->  turns the VMs into a Kubernetes cluster and installs platform services and apps
```

## Stack

| Layer | Tool | What it does |
|---|---|---|
| Virtual machines | OpenTofu + `bpg/proxmox` provider | Downloads the Ubuntu 24.04 cloud image and creates every VM from a single node map, with cloud-init (user, SSH key, static IP) |
| Node setup | Ansible (`site.yml`) | Kernel settings, containerd, kubeadm/kubelet/kubectl, `nfs-common`, QEMU guest agent |
| Cluster bootstrap | Ansible (`bootstrap.yml`) | `kubeadm init`, flannel CNI, worker join, node labels and taints |
| Platform services | Ansible + Helm (`platform.yml`) | MetalLB, Traefik ingress, NFS dynamic provisioner |
| Applications | Ansible + kubectl (`apps.yml`) | Homepage, Uptime Kuma, Speedtest Tracker, etcd backup job |

## Environment

- **Host:** Intel i9-10900X, 64 GB RAM, Proxmox VE 9
- **Storage:** `local-lvm` for VM disks; QNAP NAS (`192.168.88.21`) over NFS for backups and persistent volumes
- **Router:** MikroTik (`192.168.88.1`), LAN `192.168.88.0/24`
- **Kubernetes:** kubeadm 1.32, containerd, flannel, MetalLB (L2), Traefik

| Range | Use |
|---|---|
| `192.168.88.10` - `.99` | DHCP pool |
| `192.168.88.100` - `.110` | MetalLB pool (Traefik on `.100`) |
| `192.168.88.120` - `.123` | Cluster nodes created by this repo |
| VM IDs `200` - `203` | VMs created by this repo |

### Nodes

| Name | Role | IP | vCPU | RAM | Disk |
|---|---|---|---|---|---|
| `k8s-cp-1` | control plane | `192.168.88.120` | 2 | 4 GB | 40 GB |
| `k8s-w-1` | worker | `192.168.88.121` | 2 | 4 GB | 40 GB |
| `k8s-w-2` | worker | `192.168.88.122` | 2 | 4 GB | 40 GB |
| `k8s-w-3` | worker (`workload=pdf`, tainted `workload=pdf:NoSchedule`) | `192.168.88.123` | 4 | 8 GB | 60 GB |

Node sizes live in `tofu/nodes.tf`. The Ansible inventory is `ansible/inventory.yml`.

## Repository layout

```
homelab-iac/
├── tofu/                  # OpenTofu: image download + VMs
│   ├── providers.tf
│   ├── variables.tf
│   ├── nodes.tf           # the node map (name, VM ID, IP, size, role)
│   ├── main.tf
│   └── outputs.tf
├── ansible/
│   ├── ansible.cfg
│   ├── inventory.yml
│   ├── site.yml           # base role on all nodes
│   ├── bootstrap.yml      # kubeadm init / join / labels / taints
│   ├── platform.yml       # MetalLB, Traefik, NFS provisioner
│   ├── apps.yml           # applications
│   └── roles/base/        # tasks, handlers, defaults
├── k8s/
│   ├── platform/          # MetalLB pool, Traefik and NFS Helm values
│   ├── apps/              # application manifests
│   └── archive/           # manifests no longer deployed
└── README.md
```

## Prerequisites

**Workstation** (Windows with WSL2 or WSL1 for Ansible):
- [OpenTofu](https://opentofu.org/) (tested with 1.13), Git
- WSL with Ubuntu: `sudo apt install ansible git`, and `kubectl` (`sudo snap install kubectl --classic`)
- An SSH key pair for the VMs (`ed25519`), copied into WSL's own `~/.ssh` with `chmod 600`

**Proxmox host** (one-time, by hand):

1. Allow the content types on the `local` storage:
   ```bash
   pvesm set local --content import,backup,vztmpl,iso,snippets
   ```
2. Create an automation user and API token. The secret is printed once:
   ```bash
   pveum user add tofu@pve --comment "OpenTofu automation"
   pveum aclmod / -user tofu@pve -role PVEAdmin
   pveum user token add tofu@pve provider --privsep 0
   ```
3. Allow image downloads by URL. Proxmox needs `Datastore.AllocateTemplate` on the storage plus
   `Sys.Modify` on `/` or the narrower `Sys.AccessNetwork` on the node:
   ```bash
   pveum role add TofuNet -privs "Sys.AccessNetwork"
   pveum aclmod /nodes/<node-name> -user tofu@pve -role TofuNet
   ```

**NAS:** an NFS export (`/Pve-x299`) open to `192.168.88.0/24` with the folders `k8s` and `backups`.

## Rebuilding the lab

1. **Create the VMs** (PowerShell, in `tofu/`). The token is read from the environment, never from a file:
   ```powershell
   $env:PROXMOX_VE_API_TOKEN = Read-Host "Token (tofu@pve!provider=SECRET)"
   tofu init
   tofu plan
   tofu apply
   ```
   Variables go in `tofu/terraform.tfvars` (gitignored): `proxmox_endpoint`, `node_name`, `ssh_public_key`.

2. **Configure the cluster** (WSL, in `ansible/`):
   ```bash
   export ANSIBLE_CONFIG=$PWD/ansible.cfg
   ansible all -m ping
   ansible-playbook site.yml         # base role on every node
   ansible-playbook bootstrap.yml    # kubeadm init, join, labels, taints
   ansible-playbook platform.yml     # MetalLB, Traefik, NFS provisioner
   ```
   `bootstrap.yml` copies the admin kubeconfig to `~/.kube/homelab-config` (outside the repo):
   ```bash
   export KUBECONFIG=~/.kube/homelab-config
   kubectl get nodes
   ```

3. **Create the secrets** (not stored in Git):
   ```bash
   # Speedtest Tracker application key (generated, never printed)
   kubectl create namespace speedtest-tracker --dry-run=client -o yaml | kubectl apply -f -
   kubectl -n speedtest-tracker create secret generic speedtest-secrets \
     --from-literal=app-key="base64:$(openssl rand -base64 32)"

   # Homepage widget credentials
   kubectl create namespace homepage --dry-run=client -o yaml | kubectl apply -f -
   read -rs -p "Proxmox token secret: " PVE; echo
   read -rs -p "Speedtest API token: " ST; echo
   kubectl -n homepage create secret generic homepage-secrets \
     --from-literal=proxmox-secret="$PVE" --from-literal=speedtest-key="$ST"
   unset PVE ST
   ```
   Homepage's Proxmox widget uses a read-only token (`homepage@pve!homepage`) with the
   `PVEAuditor` role granted on `/` to both the user and the token.

4. **Deploy the applications:**
   ```bash
   ansible-playbook apps.yml
   ```
   Then finish in the web UIs: create the Uptime Kuma admin user, monitors and a status page
   with the slug `homelab`, and create a Speedtest Tracker API token with the *Read Results*
   ability for Homepage.

## Applications

| App | Address | Notes |
|---|---|---|
| Homepage | `http://homepage.home.arpa` | Dashboard with Proxmox, Speedtest and Uptime Kuma widgets |
| Uptime Kuma | `http://kuma.home.arpa` | Status page `homelab` feeds the Homepage widget. Data on local disk of `k8s-w-1` |
| Speedtest Tracker | NodePort `30088` | Data on local disk of `k8s-w-2` |
| etcd backup | CronJob `backups/etcd-backup` | Nightly 03:30 snapshot to the NAS, newest 14 kept |

`*.home.arpa` names resolve through a static DNS entry on the MikroTik that points to the
Traefik address `192.168.88.100`.

## Backups

- **etcd:** nightly snapshot to `/Pve-x299/backups/etcd` on the NAS. Run one on demand with:
  ```bash
  kubectl -n backups create job --from=cronjob/etcd-backup etcd-test
  kubectl -n backups logs job/etcd-test --all-containers
  ```
  A snapshot contains every Secret in the cluster, so the folder must stay private.
- **VMs:** Proxmox backup jobs to the NAS (storage `qnap-backup`).

## Secrets

Nothing secret is stored in this repository.

- The Proxmox API token comes from the `PROXMOX_VE_API_TOKEN` environment variable. On a
  Windows workstation it can be kept encrypted with DPAPI and loaded on demand.
- `terraform.tfvars`, `*.tfstate*`, `.terraform/` and key files are in `.gitignore`.
  State can contain secrets, so back it up privately.
- `.terraform.lock.hcl` is committed because it pins the provider version.
- Application credentials live in Kubernetes Secrets created by hand (see above).
- Before every commit: `git diff --cached | grep -iE "token|secret|password|base64:"` should
  show nothing sensitive.

## Notes and lessons learned

- **Provider rename:** `proxmox_virtual_environment_download_file` is deprecated in favour of
  `proxmox_download_file`.
- **Cloud image import:** the downloaded file name must end in `.qcow2`.
- **HTTP 403 "Permission check failed" on image download:** the API token needs
  `Sys.AccessNetwork` on the node (see prerequisites).
- **QEMU guest agent:** the service only starts when the VM has the agent option enabled in
  Proxmox. The Ansible task starts it only if the virtio channel exists. Enabling the option is
  a hardware change, so the VM needs a full stop and start.
- **Handlers and failed runs:** Ansible handlers do not run when a play fails. Settings that
  must be live (such as `net.ipv4.ip_forward`) are applied directly with `ansible.posix.sysctl`.
- **containerd:** Ubuntu's package does not create `/etc/containerd/`, so the role creates it
  before generating the default config.
- **Helm:** Helm repositories are per user. The playbooks run Helm as root, so use `sudo helm`
  on the control plane.
- **Chart schema changes:** the Traefik chart moved Service settings under `service.spec`, so
  unpinned charts can break a rebuild.
- **Wildcard DNS and pods:** pods inherit `home.arpa` as a DNS search domain. A MikroTik wildcard
  such as `.*\.home\.arpa` therefore also answers `external-name.com.home.arpa`, which sends
  external lookups from pods to Traefik. Restrict the entry to single labels
  (`^[a-z0-9-]+\.home\.arpa$`) or lower `ndots` on the affected pods. In-cluster URLs in
  Homepage use a trailing dot (`...svc.cluster.local.`) for the same reason.
- **Local-disk apps:** SQLite-based apps (Uptime Kuma, Speedtest Tracker) keep data in
  `hostPath` volumes, so they are pinned to one node with `nodeSelector` and use
  `strategy: Recreate`. SQLite does not belong on NFS.
- **Single Proxmox host:** the control plane is one VM, so a rebuild fixes recovery time but not
  availability. Extra control-plane VMs would protect against VM and upgrade problems, not
  against failure of the Proxmox host.
- **Re-running OpenTofu after rebuilds:** a rebuilt VM at the same IP has a new SSH host key.
  Remove the old entry with `ssh-keygen -R <ip>`.