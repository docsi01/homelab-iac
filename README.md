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
| Remote access | Ansible (`tailscale.yml`) | Tailscale subnet router on the control plane, advertising the LAN to my other devices |
| GPU node | Ansible (`gpu.yml`) | NVIDIA driver (580 branch) and container toolkit on the GPU worker, containerd `nvidia` runtime |
| Platform services | Ansible + Helm (`platform.yml`) | MetalLB, Traefik ingress, NFS dynamic provisioner, NVIDIA device plugin, cert-manager with a local CA |
| Applications | Ansible + kubectl (`apps.yml`) | Homepage, Uptime Kuma, Speedtest Tracker, Jellyfin, Vaultwarden, backup jobs |

## Environment

- **Host:** Intel i9-10900X, 64 GB RAM, Proxmox VE 9, NVIDIA Quadro P2200 (passed through to `k8s-w-3`)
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
| `k8s-w-3` | GPU worker (`workload=pdf`, `gpu=nvidia`, tainted `workload=pdf:NoSchedule`) | `192.168.88.123` | 4 | 8 GB | 60 GB |

Node sizes live in `tofu/nodes.tf`. The Ansible inventory is `ansible/inventory.yml`.

## Repository layout

```
homelab-iac/
├── tofu/                  # OpenTofu: image download + VMs
│   ├── providers.tf
│   ├── variables.tf
│   ├── nodes.tf           # the node map (name, VM ID, IP, size, role, gpu)
│   ├── main.tf
│   └── outputs.tf
├── ansible/
│   ├── ansible.cfg
│   ├── inventory.yml
│   ├── site.yml           # base role on all nodes
│   ├── bootstrap.yml      # kubeadm init / join / labels / taints
│   ├── gpu.yml            # NVIDIA driver + container toolkit on the gpu group
│   ├── tailscale.yml      # Tailscale subnet router
│   ├── platform.yml       # MetalLB, Traefik, NFS provisioner, NVIDIA device plugin, cert-manager
│   ├── apps.yml           # applications
│   └── roles/
│       ├── base/          # tasks, handlers, defaults
│       ├── nvidia/        # GPU driver and container runtime
│       └── tailscale/     # Tailscale install, forwarding, route settings
├── k8s/
│   ├── platform/          # MetalLB pool, Traefik, NFS, NVIDIA device plugin values, cert-manager issuers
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
4. Allow OpenTofu to change VM settings such as the startup order and the GPU mapping
   (`Sys.Modify` on `/`):
   ```bash
   pveum role add TofuSys -privs "Sys.Modify"
   pveum aclmod / -user tofu@pve -role TofuSys
   ```
5. GPU passthrough. Enable IOMMU in BIOS and on the kernel command line, bind both GPU functions
   to `vfio-pci`, and create a PCI resource mapping. The API refuses raw `hostpci` devices for
   non-root users, so the VM refers to the mapping by name:
   ```bash
   echo "options vfio-pci ids=10de:1c31,10de:10f1" > /etc/modprobe.d/vfio.conf
   update-initramfs -u -k all    # reboot afterwards
   pvesh create /cluster/mapping/pci --id p2200 \
     --map node=<node-name>,path=0000:65:00,id=10de:1c31,subsystem-id=103c:131b,iommugroup=1
   ```
   Check the PCI address and IDs with `lspci -nn | grep -i nvidia` first; they differ per machine.

**NAS:** an NFS export (`/Pve-x299`) open to `192.168.88.0/24` with the folders `k8s` and `backups`,
and a read-only export of the media share (`/jellyfin`, folders `Movies` and `Series`) for the same range.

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
   ansible-playbook gpu.yml          # NVIDIA driver + container toolkit (reboots the GPU node once)
   kubectl label node k8s-w-3 gpu=nvidia
   ansible-playbook platform.yml     # MetalLB, Traefik, NFS provisioner, NVIDIA device plugin, cert-manager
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
   Vaultwarden needs a one-time setup: its web vault only works over HTTPS (or `localhost`).
   Trust the local CA on your devices (see *Local CA and HTTPS*), open `https://vault.home.arpa`,
   create your account, then set `SIGNUPS_ALLOWED` to `"false"` in `k8s/apps/vaultwarden.yaml`
   and re-apply it.

   Then finish in the web UIs: create the Uptime Kuma admin user, monitors and a status page
   with the slug `homelab`, and create a Speedtest Tracker API token with the *Read Results*
   ability for Homepage.

## Remote access (Tailscale)

`k8s-cp-1` is a Tailscale subnet router for `192.168.88.0/24`, so phones and laptops on the
tailnet reach Jellyfin, Vaultwarden and the rest without opening any port on the router.

```bash
ansible-playbook tailscale.yml
```

- First login after a rebuild is manual: run the `tailscale up` command the playbook prints, or
  give the playbook a one-time auth key through the environment (never stored in the repo):
  ```bash
  read -rs -p "Tailscale auth key: " TS_AUTHKEY; echo
  export TS_AUTHKEY; ansible-playbook tailscale.yml; unset TS_AUTHKEY
  ```
- In the Tailscale admin console, approve the `192.168.88.0/24` route and disable key expiry for
  the machine.
- `--accept-dns=false` keeps Tailscale from taking over DNS on a cluster node.
- Optional: add split DNS for `home.arpa` pointing at the MikroTik (`192.168.88.1`) so the
  `*.home.arpa` names work remotely.
- Jellyfin needs *Allow remote connections to this server* (Dashboard, Networking), otherwise it
  rejects traffic that arrives through the tunnel.

## Applications

| App | Address | Notes |
|---|---|---|
| Homepage | `http://homepage.home.arpa` | Dashboard with groups for infrastructure, Kubernetes, apps and host status (Proxmox, Speedtest, Uptime Kuma and Glances widgets) |
| Uptime Kuma | `http://kuma.home.arpa` | Status page `homelab` feeds the Homepage widget. Data on local disk of `k8s-w-1` |
| Speedtest Tracker | NodePort `30088` | Data on local disk of `k8s-w-2` |
| Vaultwarden | `https://vault.home.arpa` | Password and API key vault. Data on local disk of `k8s-w-1`, TLS from the local CA. Signups disabled after the first account |
| Jellyfin | `http://jellyfin.home.arpa`, NodePort `30096` | Runs on `k8s-w-3` with NVENC hardware transcoding. Media mounted read-only from the NAS; config on local disk |
| etcd backup | CronJob `backups/etcd-backup` | Nightly 03:30 snapshot to the NAS, newest 14 kept |
| Vaultwarden backup | CronJob `vaultwarden/vaultwarden-backup` | Nightly 03:45 SQLite snapshot plus keys and attachments to the NAS, newest 14 kept |

`*.home.arpa` names resolve through a static DNS entry on the MikroTik that points to the
Traefik address `192.168.88.100`.

## Local CA and HTTPS

cert-manager runs a self-signed CA (`k8s/platform/cert-issuers.yaml`: issuer `selfsigned`, CA
certificate `homelab-ca`, issuer `homelab-ca`). An Ingress gets a certificate by adding the
annotation `cert-manager.io/cluster-issuer: homelab-ca` and a `tls:` block with a `secretName`;
cert-manager issues and renews the certificate on its own.

Browsers and phones only trust it after the CA certificate is installed once per device:

```bash
kubectl -n cert-manager get secret homelab-ca -o jsonpath='{.data.ca\.crt}' | base64 -d > homelab-ca.crt
```

A rebuild creates a **new CA**, so the certificate has to be trusted again on every device. The CA
private key exists only in the cluster Secret and must never be committed or shared.

## Backups

- **etcd:** nightly snapshot to `/Pve-x299/backups/etcd` on the NAS. Run one on demand with:
  ```bash
  kubectl -n backups create job --from=cronjob/etcd-backup etcd-test
  kubectl -n backups logs job/etcd-test --all-containers
  ```
  A snapshot contains every Secret in the cluster, so the folder must stay private.
- **Vaultwarden:** nightly snapshot (consistent SQLite `.backup`, RSA keys, attachments, config) to
  `/Pve-x299/backups/vaultwarden`. Test it with:
  ```bash
  kubectl -n vaultwarden create job --from=cronjob/vaultwarden-backup vw-test
  kubectl -n vaultwarden logs job/vw-test -f
  ```
  To restore, scale the deployment to 0, unpack the archive into `/var/lib/vaultwarden` on
  `k8s-w-1`, scale back to 1. An encrypted `.json` export from the web vault kept off the
  cluster is a good second copy.
- **VMs:** Proxmox backup jobs to the NAS (storage `qnap-backup`).

## Secrets

Nothing secret is stored in this repository.

- API keys and passwords live in Vaultwarden, never in the repository or in chat.
- The local CA private key is only in the cluster Secret `cert-manager/homelab-ca`.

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
- **Homepage and Glances:** Glances runs on the Proxmox host (`:61208`). Each Glances tile needs a
  `metric` (for example `sensor:Package id 0`, `fs:/`, `network:vmbr0`); list the real names with
  `curl http://<host>:61208/api/4/sensors`. Config only reaches the pod after a restart because an init
  container copies it from the ConfigMap.
- **Traefik tile 404:** Traefik answers 404 for requests without a hostname, so monitor a real
  route (`http://homepage.home.arpa`) instead of the bare IP.
- **Secure context:** the Vaultwarden web vault and the Bitwarden clients need HTTPS. Plain HTTP
  only works on `localhost`, for example through `kubectl port-forward`.
- **GPU driver branch:** the Quadro P2200 is a Pascal card. Driver branch 580 is the last one that
  supports it, so the `nvidia` role pins `nvidia-headless-580` and the matching utils/encode/decode
  libraries. The card has no AV1 support.
- **GPU passthrough:** the VM needs `machine = q35` and `pcie = true`, and uses the PCI mapping
  `p2200`. The host must bind both GPU functions to `vfio-pci`.
- **containerd and the nvidia runtime:** `nvidia-ctk runtime configure` writes a drop-in file
  (`/etc/containerd/conf.d/99-nvidia.toml`) instead of editing `config.toml`, so check the merged
  result with `containerd config dump | grep nvidia`.
- **Helm as root:** `sudo helm` has no kubeconfig; pass `--kubeconfig /etc/kubernetes/admin.conf`.
- **Jellyfin transcoding:** after the first start, enable NVENC under Dashboard, Playback,
  Transcoding. Pods that fetch metadata need the DNS fix below (`ndots: 1`) or the MikroTik regexp.
- **Single Proxmox host:** the control plane is one VM, so a rebuild fixes recovery time but not
  availability. Extra control-plane VMs would protect against VM and upgrade problems, not
  against failure of the Proxmox host.
- **Re-running OpenTofu after rebuilds:** a rebuilt VM at the same IP has a new SSH host key.
  Remove the old entry with `ssh-keygen -R <ip>`.