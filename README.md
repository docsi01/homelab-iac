# homelab-iac

Infrastructure as Code for my Proxmox + Kubernetes homelab. The whole cluster is rebuilt
from this repository, starting from a bare Proxmox host:

```
OpenTofu  ->  creates the VMs
Ansible   ->  turns the VMs into a Kubernetes cluster and installs platform services and apps
```

![Homepage dashboard](docs/screenshots/homepage.png)

## Stack

| Layer             | Tool                              | What it does                                                                                                                   |
| ----------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Virtual machines  | OpenTofu + `bpg/proxmox` provider | Downloads the Ubuntu 24.04 cloud image and creates every VM from a single node map, with cloud-init (user, SSH key, static IP) |
| Node setup        | Ansible (`site.yml`)              | Kernel settings, containerd, kubeadm/kubelet/kubectl, `nfs-common`, QEMU guest agent                                           |
| Cluster bootstrap | Ansible (`bootstrap.yml`)         | `kubeadm init`, flannel CNI, worker join, node labels and taints                                                               |
| Scratch disk      | Ansible (`scratch.yml`)           | Formats and mounts the HDD-backed disk on the GPU worker for Jellyfin transcodes                                               |
| Remote access     | Ansible (`tailscale.yml`)         | Tailscale subnet router on the control plane, advertising the LAN to my other devices                                          |
| GPU node          | Ansible (`gpu.yml`)               | NVIDIA driver (580 branch) and container toolkit on the GPU worker, containerd `nvidia` runtime                                |
| Platform services | Ansible + Helm (`platform.yml`)   | MetalLB, Traefik ingress, NFS dynamic provisioner, NVIDIA device plugin, cert-manager with a local CA                          |
| Applications      | Ansible + kubectl (`apps.yml`)    | Homepage, Uptime Kuma, Speedtest Tracker, Jellyfin, Vaultwarden, Home Assistant, Discord bots, TrguiNG, backup jobs            |
| Monitoring        | Helm, by hand (`k8s/helm/`)       | kube-prometheus-stack (Prometheus and Grafana), Loki and Alloy for logs                                                        |
| Shutdown          | Bash (`shutdown-homelab.sh`)      | etcd snapshot, then workers, control plane and the Proxmox host in order                                                       |

## Environment

- **Host:** Intel i9-10900X, 64 GB RAM, Proxmox VE 9 at `192.168.88.43` (web UI `:8006`, Glances `:61208`), NVIDIA Quadro P2200 (passed through to `k8s-w-3`)
- **Storage:** `local-lvm` (SSD) for VM disks; a 1 TB HDD as the Proxmox directory storage `hdd` for scratch data; QNAP NAS (`192.168.88.21`) over NFS for backups and media
- **Router:** MikroTik RB5009UPr+S+IN with PoE (`192.168.88.1`), LAN `192.168.88.0/24`
- **Kubernetes:** kubeadm 1.32, containerd, flannel, MetalLB (L2), Traefik

| Range                     | Use                                |
| ------------------------- | ---------------------------------- |
| `192.168.88.10` - `.99`   | DHCP pool                          |
| `192.168.88.100` - `.110` | MetalLB pool (Traefik on `.100`)   |
| `192.168.88.120` - `.124` | Cluster nodes created by this repo |
| VM IDs `200` - `204`      | VMs created by this repo           |

### Nodes

| Name       | Role                                                                         | IP               | vCPU | RAM  | Disk                            |
| ---------- | ---------------------------------------------------------------------------- | ---------------- | ---- | ---- | ------------------------------- |
| `k8s-cp-1` | control plane                                                                | `192.168.88.120` | 2    | 4 GB | 40 GB                           |
| `k8s-w-1`  | worker                                                                       | `192.168.88.121` | 2    | 4 GB | 40 GB                           |
| `k8s-w-2`  | worker                                                                       | `192.168.88.122` | 2    | 4 GB | 40 GB                           |
| `k8s-w-3`  | GPU worker (`workload=pdf`, `gpu=nvidia`, tainted `workload=pdf:NoSchedule`) | `192.168.88.123` | 4    | 8 GB | 100 GB + 400 GB scratch (`hdd`) |
| `k8s-w-4`  | worker                                                                       | `192.168.88.124` | 2    | 4 GB | 40 GB                           |

Node sizes live in `tofu/nodes.tf` (`disk` is the OS disk, `scratch_gb` an optional extra disk on the
`hdd` storage). Proxmox cannot shrink a disk, so never lower `disk` below what the VM already has.
The Ansible inventory is `ansible/inventory.yml`.

![Proxmox with the cluster VMs](docs/screenshots/proxmox-vms.png)

![kubectl get nodes](docs/screenshots/kubectl-nodes.png)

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
│   ├── scratch.yml        # format + mount the scratch disk on the gpu group
│   ├── tailscale.yml      # Tailscale subnet router
│   ├── platform.yml       # MetalLB, Traefik, NFS provisioner, NVIDIA device plugin, cert-manager
│   ├── apps.yml           # applications
│   └── roles/
│       ├── base/          # tasks, handlers, defaults
│       ├── nvidia/        # GPU driver and container runtime
│       ├── scratch/       # filesystem, mount and nightly transcode cleanup
│       └── tailscale/     # Tailscale install, forwarding, route settings
├── k8s/
│   ├── platform/          # MetalLB pool, Traefik, NFS, NVIDIA device plugin values, cert-manager issuers
│   ├── apps/              # application manifests
│   ├── helm/              # values for charts installed by hand (kube-prometheus-stack, loki, alloy)
│   └── archive/           # manifests no longer deployed
├── bot/                   # Discord bot: bot.py, requirements.txt, .vscode/ (local venv settings);
│                          # .env and .venv stay local and gitignored
├── bot_poe2/              # PoE2 trade bot (Discord): tracks listings, reports sales
├── power/                 # power button page for Homepage, runs on the Proxmox host
├── shutdown-homelab.sh    # safe shutdown of the whole lab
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
6. Scratch storage. Wipe the 1 TB HDD (node, Disks, Wipe Disk) and create a directory storage named
   `hdd` on it (Disks, Directory, ext4). OpenTofu attaches a virtual disk from it to the GPU node.

**NAS:** an NFS export (`/Pve-x299`) open to `192.168.88.0/24` with the folders `k8s` and `backups`,
and a read-only export of the media share (`/jellyfin`, folders `Movies` and `Series`) for the same range.
Extra movie folders on other shares (for example `Download`) need their own read-only NFS export and a
matching volume in `k8s/apps/jellyfin.yaml`. If a folder is invisible to Jellyfin, check its permissions
and the export's squash option.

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
   ansible-playbook scratch.yml      # format + mount the scratch disk (check `lsblk` first: it formats /dev/vdb)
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
   read -rs -p "Home Assistant long-lived token: " HA; echo
   kubectl -n homepage create secret generic homepage-secrets \
     --from-literal=proxmox-secret="$PVE" --from-literal=speedtest-key="$ST" \
     --from-literal=HOMEPAGE_VAR_HA_TOKEN="$HA"
   unset PVE ST HA
   ```

   `speedtest-key` and `HOMEPAGE_VAR_HA_TOKEN` are required: the Homepage pod does not start
   without them. Create the Home Assistant token under your HA profile, Security, after HA's first
   start; until then put a placeholder in and replace the Secret later.

   ```bash
   # Discord bot
   kubectl create namespace homelab-bot --dry-run=client -o yaml | kubectl apply -f -
   read -rs -p "Discord token: " T; echo
   read -rs -p "Jellyfin API key (optional): " J; echo
   read -r  -p "Guild ID: " G
   read -r  -p "Allowed user IDs (comma-separated): " U
   kubectl -n homelab-bot create secret generic bot-secrets \
     --from-literal=DISCORD_TOKEN="$T" --from-literal=JELLYFIN_API_KEY="$J" \
     --from-literal=GUILD_ID="$G" --from-literal=ALLOWED_USER_IDS="$U"
   unset T J G U

   # PoE2 bot
   kubectl create namespace poe2-bot --dry-run=client -o yaml | kubectl apply -f -
   read -rs -p "PoE2 bot Discord token: " T; echo
   read -r  -p "Your Discord user ID: " A
   kubectl -n poe2-bot create secret generic poe2-bot-secrets \
     --from-literal=DISCORD_TOKEN="$T" --from-literal=ADMIN_ID="$A"
   unset T A
   ```

   Homepage's Proxmox widget uses a read-only token (`homepage@pve!homepage`) with the
   `PVEAuditor` role granted on `/` to both the user and the token.

4. **Deploy the applications:**

   ```bash
   ansible-playbook apps.yml
   ```

   Vaultwarden needs a one-time setup: its web vault only works over HTTPS (or `localhost`).
   Trust the local CA on your devices (see _Local CA and HTTPS_), open `https://vault.home.arpa`,
   create your account, then set `SIGNUPS_ALLOWED` to `"false"` in `k8s/apps/vaultwarden.yaml`
   and re-apply it.

   Then finish in the web UIs: create the Home Assistant owner account at `https://ha.home.arpa`,
   the Uptime Kuma admin user, monitors (in the groups
   Infrastructure, Kubernetes and Apps) and a status page with the slug `homelab`, add the Discord
   notification (see _Alerts and the Discord bot_), and create a Speedtest Tracker API token with the
   _Read Results_ ability for Homepage.

## Adding a worker node

1. Add the node to `tofu/nodes.tf` (next free VM ID and IP) and to the `workers` group in
   `ansible/inventory.yml`, then `tofu apply`.
2. In WSL, in `ansible/`:
   ```bash
   ansible <node> -m ping
   ansible-playbook site.yml --limit <node>
   ansible-playbook bootstrap.yml --limit k8s-cp-1,<node>   # the control plane creates the join command
   kubectl get nodes -o wide
   ```
   `kubeadm init` is skipped on a running cluster, and DaemonSets (flannel, MetalLB speaker) start on
   the new node by themselves.
3. Add the node to the tables above and to `WORKERS` in `shutdown-homelab.sh`, then run
   `bash power/install.sh` so the power button knows about it too.

## Monitoring

`k8s/helm/kube-prometheus-stack-values.yaml` holds the values for kube-prometheus-stack (Helm release
`kps`, chart 94.x). It is installed by hand, not by a playbook. Prometheus keeps 15 days (at most 15 GB) on a 20 Gi `nfs` volume; Grafana is at
`https://grafana.home.arpa` with a 2 Gi `nfs` volume; Alertmanager is off for now. The etcd,
scheduler, controller-manager and kube-proxy monitors are disabled.

```bash
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
read -rs -p "Grafana admin password: " GP; echo
kubectl -n monitoring create secret generic grafana-admin \
  --from-literal=admin-user=admin --from-literal=admin-password="$GP"
unset GP
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm upgrade --install kps prometheus-community/kube-prometheus-stack \
  -n monitoring -f k8s/helm/kube-prometheus-stack-values.yaml
```

Keep the release name `kps`: every resource is named after it (`kps-grafana`,
`prometheus-kps-kube-prometheus-stack-prometheus-0`), and a different name would install a second stack.
Grafana comes with the Prometheus datasource and the chart's Kubernetes dashboards (folder _General_).
Log in with the `grafana-admin` Secret; read it back with
`kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d`.
No metrics-server is installed, so `kubectl top` does not work; use the Grafana node dashboards instead.

![Grafana Homelab vitals dashboard](docs/screenshots/grafana-vitals.png)

### Logs (Loki)

Alloy runs on every node, including the control plane, and sends pod logs and the systemd journal to
Loki. Loki keeps 14 days on an `nfs` volume and is only reachable inside the cluster. Install both after
kube-prometheus-stack; its values already contain the Loki data source.

```bash
helm repo add grafana-community https://grafana-community.github.io/helm-charts   # Loki
helm repo add grafana https://grafana.github.io/helm-charts                       # Alloy
helm upgrade --install loki grafana-community/loki --version 22.8.0 \
  -n monitoring -f k8s/helm/loki-values.yaml
helm upgrade --install alloy grafana/alloy --version 1.17.0 \
  -n monitoring -f k8s/helm/alloy-values.yaml
```

### Transmission stats

`k8s/apps/transmission-exporter.yaml` runs an exporter (the maintained fork `khayyamsaleem/transmission-exporter`)
that reads the Transmission on the NAS every 30
seconds, plus the _Transmission_ dashboard. Torrent names end up in Prometheus for 15 days. Apply it by
hand after kube-prometheus-stack; the Secret holds the Transmission login:

```bash
read -r  -p "Transmission user: " U
read -rs -p "Transmission password: " P; echo
kubectl -n monitoring create secret generic transmission-exporter \
  --from-literal=TRANSMISSION_USERNAME="$U" --from-literal=TRANSMISSION_PASSWORD="$P"
unset U P
kubectl apply -f k8s/apps/transmission-exporter.yaml
```

## Safe shutdown

`shutdown-homelab.sh` (WSL, needs `kubectl` and SSH access as `root` to the Proxmox host with
`~/.ssh/homelab_ed25519`) takes a fresh etcd snapshot, shuts down the workers, then the control plane,
then the Proxmox host. The NAS and the router are not touched.

```bash
./shutdown-homelab.sh                  # dry run: prints what it would do
./shutdown-homelab.sh --go             # shut everything down
./shutdown-homelab.sh --go --no-host   # VMs only, keep Proxmox running
```

The VM lists (`WORKERS`, `CONTROL_PLANE`) are at the top of the script; keep them in step with
`nodes.tf`.

### Power button

The red button in the top left corner of Homepage opens `https://power.home.arpa`: type the password and
either do a test run (changes nothing) or shut everything down. It runs `shutdown-homelab.sh --local --go`
on the Proxmox host, not in the cluster, because a pod would switch itself off halfway through.

```bash
bash power/install.sh              # from WSL, asks for a password the first time
bash power/install.sh --password   # change the password
```

- Keep the password in Vaultwarden. The host only stores a hash (`/etc/homelab-power/password`).
- The host has its own copy of the script, so run `power/install.sh` again after changing it (new worker!).
- Log of the last run: `journalctl -u homelab-shutdown` on the Proxmox host.
- There is no remote power on, that is the button on the case.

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
- Jellyfin needs _Allow remote connections to this server_ (Dashboard, Networking), otherwise it
  rejects traffic that arrives through the tunnel.

## Applications

| App                | Address                                        | Notes                                                                                                                                             |
| ------------------ | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Homepage           | `http://homepage.home.arpa`, NodePort `30085`  | Dashboard with groups for infrastructure, Kubernetes, apps and host status (Proxmox, Speedtest, Uptime Kuma, Home Assistant and Glances widgets)  |
| Uptime Kuma        | `http://kuma.home.arpa`                        | Status page `homelab` feeds the Homepage widget. Data on local disk of `k8s-w-1`                                                                  |
| Speedtest Tracker  | `http://speedtest.home.arpa`, NodePort `30088` | Test every 6 hours. Data on local disk of `k8s-w-1`                                                                                               |
| Home Assistant     | `https://ha.home.arpa`                         | Runs on `k8s-w-2` with `hostNetwork` (port 8123, for device discovery). Config on local disk (`/var/lib/homeassistant`), TLS from the local CA    |
| Grafana            | `https://grafana.home.arpa`                    | Dashboards for nodes, pods and the cluster, fed by Prometheus (see _Monitoring_). Data on NFS                                                     |
| Vaultwarden        | `https://vault.home.arpa`                      | Password and API key vault. Data on local disk of `k8s-w-1`, TLS from the local CA. Signups disabled after the first account                      |
| Jellyfin           | `http://jellyfin.home.arpa`, NodePort `30096`  | Runs on `k8s-w-3` with NVENC hardware transcoding. Media mounted read-only from the NAS; config on local disk; transcodes on the HDD scratch disk |
| TrguiNG            | `https://torrent.home.arpa`                    | Web GUI for the Transmission on the NAS (`192.168.88.21:9092`). Log in with the Transmission user; nothing is stored in the cluster               |
| Discord bot        | namespace `homelab-bot`                        | Read-only status commands for the allowlisted users (see below)                                                                                   |
| PoE2 bot           | namespace `poe2-bot`                           | Discord bot that tracks PoE2 trade listings and messages when something sells (see below). Data on NFS                                            |
| etcd backup        | CronJob `backups/etcd-backup`                  | Nightly 03:30 snapshot to the NAS, newest 14 kept                                                                                                 |
| Vaultwarden backup | CronJob `vaultwarden/vaultwarden-backup`       | Nightly 03:45 SQLite snapshot plus keys and attachments to the NAS, newest 14 kept                                                                |

`*.home.arpa` names resolve through a static DNS entry on the MikroTik that points to the
Traefik address `192.168.88.100`.

![Uptime Kuma status page](docs/screenshots/uptime-kuma.png)

## Jellyfin storage layout

| Path in the pod           | Where it lives                                                                     | Notes                                                                                                                                                                            |
| ------------------------- | ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/config`                 | `hostPath` `/var/lib/jellyfin/config` on `k8s-w-3` (SSD-backed VM disk)            | Database, users, watch history and downloaded metadata. Not backed up by the cluster jobs                                                                                        |
| `/cache`                  | `emptyDir`, `sizeLimit: 10Gi`                                                      | Image cache. Lives on the node's root disk, so the container also has `ephemeral-storage: 12Gi`                                                                                  |
| `/transcodes`             | `hostPath` `/var/lib/scratch/jellyfin-transcodes` (400 GB virtual disk on the HDD) | Set as the transcode path in Dashboard, Playback, Transcoding. **Throttle transcodes** and **Delete segments** stay on; a nightly cron job removes leftovers older than 12 hours |
| `/media` and `/downloads` | NFS from the NAS, read-only                                                        | Libraries are added in the Jellyfin UI                                                                                                                                           |

Because the transcode disk is a separate filesystem, a full cache can no longer cause DiskPressure on the node.

![Jellyfin transcoding on the GPU](docs/screenshots/jellyfin-nvenc.png)

## Alerts and the Discord bot

- **Uptime Kuma alerts:** Settings, Notifications, Discord webhook (created under the Discord channel's
  Integrations). The webhook URL is a secret: keep it in Vaultwarden, never in the repository. Enable it
  on the individual monitors, not on the group monitors, so a message names the failed service. Set
  Retries to 2 or 3 to avoid noise. The Kuma deployment uses `ndots: 1` so `discord.com` is not caught by
  the `home.arpa` wildcard. Test with a throw-away TCP monitor on a closed port, or by scaling a harmless
  app to 0 and back.
- **Discord bot** (`bot/bot.py`, `k8s/apps/homelab-bot.yaml`): slash commands `/ping`, `/status` (nodes and
  unhealthy pods), `/backups` (last success of every CronJob, warning after 36 h) and optionally
  `/jellyfin` (needs an API key). Only the user IDs in `ALLOWED_USER_IDS` can use it, and every reply is
  ephemeral. It runs in the cluster from the stock `python` image with the code in the ConfigMap
  `bot-code`, under a ServiceAccount that can only `get` and `list` nodes, pods and CronJobs. After
  changing `bot.py`, refresh the ConfigMap (`apps.yml` does it) and restart the pod:
  ```bash
  kubectl -n homelab-bot create configmap bot-code --from-file=bot.py=bot/bot.py --dry-run=client -o yaml | kubectl apply -f -
  kubectl -n homelab-bot rollout restart deploy/homelab-bot
  ```
  To run it on a PC instead, scale the deployment to 0 first (two bots with one token answer twice),
  then `pip install -r bot/requirements.txt` and `python bot/bot.py` with a local `.env`. Opening
  `bot/` as the workspace in VS Code uses `bot/.venv` (see `bot/.vscode/settings.json`); a `.venv` in
  the repo root is not needed.
- **PoE2 bot** (`bot_poe2/`, `k8s/apps/poe2-bot.yaml`): tracks Path of Exile 2 trade listings and messages
  you when an item sells. It has its own Discord application, which needs the _Presence Intent_ turned on
  (Developer Portal, Bot). Its JSON files are on the `nfs` volume `poe2-bot-data`. After changing the code,
  run `ansible-playbook apps.yml`: it refreshes the ConfigMap and restarts the bot.

![Discord bot /status reply](docs/screenshots/discord-status.png)

![Uptime Kuma alert in Discord](docs/screenshots/discord-alert.png)

## Local CA and HTTPS

cert-manager runs a self-signed CA (`k8s/platform/cert-issuers.yaml`: issuer `selfsigned`, CA
certificate `homelab-ca`, issuer `homelab-ca`). An Ingress gets a certificate by adding the
annotation `cert-manager.io/cluster-issuer: homelab-ca` and a `tls:` block with a `secretName`;
cert-manager issues and renews the certificate on its own. Also add
`cert-manager.io/usages: "digital signature,key encipherment,server auth"`, because iPhones refuse
certificates without _server auth_. On an Ingress that already has a certificate, delete the Certificate
and then its Secret so a new one is issued.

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
- The Discord token and webhook URL are secrets too (cluster Secrets `homelab-bot/bot-secrets` and `poe2-bot/poe2-bot-secrets`, and the Uptime Kuma database).
- Two-factor (TOTP) is enabled on the Proxmox web login. API tokens bypass it, so keep them scoped.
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
  Transcoding. Pods that fetch metadata need `ndots: 1` or the MikroTik regexp (see the wildcard DNS note).
- **Jellyfin remote access:** enable _Allow remote connections to this server_, otherwise traffic that arrives
  through Tailscale is rejected.
- **DiskPressure evictions:** an unbounded transcode cache filled the 60 GB node disk, the kubelet evicted
  the pod, and the replacement failed with `UnexpectedAdmissionError` (the single GPU was still held).
  Transcodes now live on a separate disk. Clean up leftovers with
  `kubectl -n jellyfin delete pod --field-selector=status.phase=Failed`. An `emptyDir` is stored on the node's
  root disk, and the pod's `ephemeral-storage` limit must be higher than its `sizeLimit`.
- **Disks cannot shrink:** Proxmox refuses to shrink a virtual disk (`Cannot shrink ... it is not supported`).
  Keep `disk` in `nodes.tf` equal to or larger than the existing disk; `local-lvm` is thin-provisioned, so a
  larger value costs nothing until it is used.
- **Homepage RBAC:** the Kubernetes integration lists Ingresses, so its ClusterRole needs `get`/`list` on
  `ingresses` (and `metrics.k8s.io` for the cluster widget); otherwise the log fills with `forbidden` errors.
- **Single Proxmox host:** the control plane is one VM, so a rebuild fixes recovery time but not
  availability. Extra control-plane VMs would protect against VM and upgrade problems, not
  against failure of the Proxmox host.
- **`tofu apply` waits after the VMs are up:** with `agent { enabled = true }` the provider waits for the
  QEMU guest agent to report IPs (5 minutes by default), but the cloud image has no agent until
  `site.yml` installs it. `main.tf` sets a short `timeout`; the IPs are static, so nothing is lost. Keep the
  agent enabled: the base role only starts it when the virtio channel exists.
- **Re-running OpenTofu after rebuilds:** a rebuilt VM at the same IP has a new SSH host key.
  Remove the old entry with `ssh-keygen -R <ip>`.
