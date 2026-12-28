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
`hdd` storage). Proxmox cannot shrink a disk, so `disk` can only stay the same or go up.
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

**Workstation** (I use Windows, with WSL1 or WSL2 for Ansible):

- [OpenTofu](https://opentofu.org/) (tested with 1.13), Git
- WSL with Ubuntu: `sudo apt install ansible git`, and `kubectl` (`sudo snap install kubectl --classic`)
- An SSH key pair for the VMs (`ed25519`), copied into WSL's own `~/.ssh` with `chmod 600`

**Proxmox host** (once, by hand):

1. The `local` storage has to allow these content types:
   ```bash
   pvesm set local --content import,backup,vztmpl,iso,snippets
   ```
2. OpenTofu needs its own user and API token. The secret is only printed once, so save it right away:
   ```bash
   pveum user add tofu@pve --comment "OpenTofu automation"
   pveum aclmod / -user tofu@pve -role PVEAdmin
   pveum user token add tofu@pve provider --privsep 0
   ```
3. To download images by URL, Proxmox needs `Datastore.AllocateTemplate` on the storage plus
   `Sys.Modify` on `/` or the narrower `Sys.AccessNetwork` on the node:
   ```bash
   pveum role add TofuNet -privs "Sys.AccessNetwork"
   pveum aclmod /nodes/<node-name> -user tofu@pve -role TofuNet
   ```
4. OpenTofu also needs `Sys.Modify` on `/` to change VM settings such as the startup order and the GPU
   mapping:
   ```bash
   pveum role add TofuSys -privs "Sys.Modify"
   pveum aclmod / -user tofu@pve -role TofuSys
   ```
5. GPU passthrough needs IOMMU enabled in BIOS and on the kernel command line, both GPU functions bound
   to `vfio-pci`, and a PCI resource mapping. The API refuses raw `hostpci` devices for
   non-root users, so the VM refers to the mapping by name:
   ```bash
   echo "options vfio-pci ids=10de:1c31,10de:10f1" > /etc/modprobe.d/vfio.conf
   update-initramfs -u -k all    # reboot afterwards
   pvesh create /cluster/mapping/pci --id p2200 \
     --map node=<node-name>,path=0000:65:00,id=10de:1c31,subsystem-id=103c:131b,iommugroup=1
   ```
   These are the PCI address and IDs of my card. Yours will differ: `lspci -nn | grep -i nvidia` shows them.
6. The scratch storage is a 1 TB HDD, wiped (node, Disks, Wipe Disk) and set up as a directory storage
   named `hdd` (Disks, Directory, ext4). OpenTofu attaches a virtual disk from it to the GPU node.

**NAS:** an NFS export (`/Pve-x299`) open to `192.168.88.0/24` with the folders `k8s` and `backups`,
and a read-only export of the media share (`/jellyfin`, folders `Movies` and `Series`) for the same range.
Extra movie folders on other shares (for example `Download`) need their own read-only NFS export and a
matching volume in `k8s/apps/jellyfin.yaml`. If Jellyfin can't see a folder, it is usually the permissions
or the export's squash option.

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
   without them. The Home Assistant token can only be made after HA's first start (HA profile, Security),
   so a fresh install starts with a placeholder and I replace the Secret later.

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

   Vaultwarden needs a one-time setup: its web vault only works over HTTPS (or `localhost`), so your
   devices have to trust the local CA first (see _Local CA and HTTPS_). After that you can create your
   account at `https://vault.home.arpa`, then turn signups off by setting `SIGNUPS_ALLOWED` to `"false"`
   in `k8s/apps/vaultwarden.yaml` and applying it again.

   The rest is done in the web UIs:

   - Home Assistant: the owner account, at `https://ha.home.arpa`
   - Uptime Kuma: the admin user, the monitors (I group them into Infrastructure, Kubernetes and Apps), a
     status page with the slug `homelab`, and the Discord notification (see _Alerts and the Discord bot_)
   - Speedtest Tracker: an API token with the _Read Results_ ability, for Homepage

## Adding a worker node

1. The new node goes into `tofu/nodes.tf` (next free VM ID and IP) and into the `workers` group in
   `ansible/inventory.yml`. After that, `tofu apply` creates the VM.
2. The rest runs in WSL, in `ansible/`:
   ```bash
   ansible <node> -m ping
   ansible-playbook site.yml --limit <node>
   ansible-playbook bootstrap.yml --limit k8s-cp-1,<node>   # the control plane creates the join command
   kubectl get nodes -o wide
   ```
   `kubeadm init` is skipped on a running cluster, and DaemonSets (flannel, MetalLB speaker) start on
   the new node by themselves.
3. The node also has to be in the tables above and in `WORKERS` in `shutdown-homelab.sh`. Running
   `bash power/install.sh` again tells the power button about it.

## Monitoring

`k8s/helm/kube-prometheus-stack-values.yaml` holds the values for kube-prometheus-stack (Helm release
`kps`, chart 94.x). I install it by hand, not with a playbook. Prometheus keeps 15 days (at most 15 GB) on a 20 Gi `nfs` volume.
Grafana is at `https://grafana.home.arpa` with a 2 Gi `nfs` volume. Alertmanager is off for now. The etcd,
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

The release name has to stay `kps`: every resource is named after it (`kps-grafana`,
`prometheus-kps-kube-prometheus-stack-prometheus-0`), and a different name would install a second stack.
Grafana comes with the Prometheus datasource and the chart's Kubernetes dashboards (folder _General_).
The login is in the `grafana-admin` Secret. To read the password back:
`kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d`.
No metrics-server is installed, so `kubectl top` does not work. I use the Grafana node dashboards instead.

![Grafana Homelab vitals dashboard](docs/screenshots/grafana-vitals.png)

### Logs (Loki)

Alloy runs on every node, including the control plane, and sends pod logs and the systemd journal to
Loki. Loki keeps 14 days on an `nfs` volume and is only reachable inside the cluster. Both come after
kube-prometheus-stack, whose values already contain the Loki data source.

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
seconds, plus the _Transmission_ dashboard. Torrent names end up in Prometheus for 15 days. I apply
it by hand, after kube-prometheus-stack. The Secret holds the Transmission login:

```bash
read -r  -p "Transmission user: " U
read -rs -p "Transmission password: " P; echo
kubectl -n monitoring create secret generic transmission-exporter \
  --from-literal=TRANSMISSION_USERNAME="$U" --from-literal=TRANSMISSION_PASSWORD="$P"
unset U P
kubectl apply -f k8s/apps/transmission-exporter.yaml
```

### Torrent alerts

Two Grafana alert rules send torrent messages to Discord. I made them in the Grafana UI, so they live on its volume and
not in this repo. Both run every minute, with _No data_ = Normal and _Error_ = Keep Last State, grouped by `name`.

| Rule              | Query                                                                                                  | Pending |
| ----------------- | ------------------------------------------------------------------------------------------------------ | ------- |
| Torrent finished  | `max by (name) (transmission_torrent_done_date) > time() - 600`                                        | none    |
| Stalled downloads | `max by (name) (transmission_torrent_status == 4 and on(id) transmission_torrent_download_bytes == 0)` | 15m     |

- The contact point `discord` holds the webhook URL.
- _Disable resolved message_ is on, otherwise every torrent sends a second message.
- The message text comes from each rule's summary, for example `Finished: {{ $labels.name }}`.
- `root_url` in the Helm values makes the links in the messages open `https://grafana.home.arpa`.

## Safe shutdown

`shutdown-homelab.sh` (WSL, needs `kubectl` and SSH access as `root` to the Proxmox host with
`~/.ssh/homelab_ed25519`) takes a fresh etcd snapshot, shuts down the workers, then the control plane,
then the Proxmox host. The NAS and the router are not touched.

```bash
./shutdown-homelab.sh                  # dry run: prints what it would do
./shutdown-homelab.sh --go             # shut everything down
./shutdown-homelab.sh --go --no-host   # VMs only, keep Proxmox running
```

The VM lists (`WORKERS`, `CONTROL_PLANE`) are at the top of the script and have to match
`nodes.tf`.

### Power button

The red button in the top left corner of Homepage opens `https://power.home.arpa`. With the password you
can do a test run or shut everything down. It runs `shutdown-homelab.sh --local --go`
on the Proxmox host, not in the cluster, because a pod would switch itself off halfway through.

```bash
bash power/install.sh              # from WSL, asks for a password the first time
bash power/install.sh --password   # change the password
```

- Password is in Vaultwarden. The host only stores a hash (`/etc/homelab-power/password`).
- The host has its own copy of the script, so you have to run `power/install.sh` again after adding a new worker.
- Log of the last run: `journalctl -u homelab-shutdown` on the Proxmox host.
- There is no remote power on, that is the button on the case.

## Remote access (Tailscale)

`k8s-cp-1` is a Tailscale subnet router for `192.168.88.0/24`, so phones and laptops on the
tailnet reach Jellyfin, Vaultwarden and the rest without opening any port on the router.

```bash
ansible-playbook tailscale.yml
```

- The first login after a rebuild is manual. Either run the `tailscale up` command the playbook prints, or
  give the playbook a one-time auth key through the environment (it is never stored in the repo):
  ```bash
  read -rs -p "Tailscale auth key: " TS_AUTHKEY; echo
  export TS_AUTHKEY; ansible-playbook tailscale.yml; unset TS_AUTHKEY
  ```
- The `192.168.88.0/24` route has to be approved in the Tailscale admin console, and key expiry
  should be off for the machine.
- `--accept-dns=false` keeps Tailscale from taking over DNS on a cluster node.
- Split DNS for `home.arpa` points at the MikroTik (`192.168.88.1`), so the `*.home.arpa` names work
  remotely too.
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

- **Uptime Kuma alerts:** they go to a Discord webhook, made under the Discord channel's Integrations and added in
  Kuma under Settings, Notifications. The webhook URL is a secret, I keep it in Vaultwarden. The
  notification is enabled on the individual monitors and not on the groups, so a message names the failed
  service. Setting Retries to 2 or 3 avoids noise. The Kuma deployment uses `ndots: 1` so `discord.com` is not caught by
  the `home.arpa` wildcard. You can test it with a throw-away TCP monitor on a closed port, or by scaling a
  harmless app to 0 and back.
- **Discord bot** (`bot/bot.py`, `k8s/apps/homelab-bot.yaml`): slash commands `/ping`, `/status` (nodes and
  unhealthy pods), `/backups` (last success of every CronJob, warning after 36 h) and optionally
  `/jellyfin` (needs an API key). Only the user IDs in `ALLOWED_USER_IDS` can use it, and every reply is
  ephemeral. It runs in the cluster from the stock `python` image with the code in the ConfigMap
  `bot-code`, under a ServiceAccount that can only `get` and `list` nodes, pods and CronJobs. After a
  change in `bot.py` the ConfigMap needs a refresh (`apps.yml` does it) and the pod a restart:
  ```bash
  kubectl -n homelab-bot create configmap bot-code --from-file=bot.py=bot/bot.py --dry-run=client -o yaml | kubectl apply -f -
  kubectl -n homelab-bot rollout restart deploy/homelab-bot
  ```
  It also runs on a PC with `pip install -r bot/requirements.txt`, `python bot/bot.py` and a local `.env`.
  Scale the deployment to 0 first, because two bots with one token answer twice. Opening
  `bot/` as the workspace in VS Code uses `bot/.venv` (see `bot/.vscode/settings.json`), so
  the repo root does not need a `.venv`.
- **PoE2 bot** (`bot_poe2/`, `k8s/apps/poe2-bot.yaml`): tracks Path of Exile 2 trade listings and messages
  me when an item sells. It has its own Discord application, which needs the _Presence Intent_ turned on
  (Developer Portal, Bot). Its JSON files are on the `nfs` volume `poe2-bot-data`. After a code
  change, `ansible-playbook apps.yml` refreshes the ConfigMap and restarts the bot.

![Discord bot /status reply](docs/screenshots/discord-status.png)

![Uptime Kuma alert in Discord](docs/screenshots/discord-alert.png)

## Local CA and HTTPS

cert-manager runs a self-signed CA (`k8s/platform/cert-issuers.yaml`: issuer `selfsigned`, CA
certificate `homelab-ca`, issuer `homelab-ca`). An Ingress gets a certificate by adding the
annotation `cert-manager.io/cluster-issuer: homelab-ca` and a `tls:` block with a `secretName`.
cert-manager issues and renews the certificate from there. It also needs
`cert-manager.io/usages: "digital signature,key encipherment,server auth"`, because iPhones refuse
certificates without _server auth_. If the Ingress already has a certificate, delete the Certificate
and then its Secret to get a new one.

Browsers and phones only trust it after you install the CA certificate, once per device. This exports it:

```bash
kubectl -n cert-manager get secret homelab-ca -o jsonpath='{.data.ca\.crt}' | base64 -d > homelab-ca.crt
```

A rebuild creates a new CA, so the certificate has to be trusted again on every device. The CA
private key exists only in the cluster Secret and must never be committed or shared.

## Backups

- **etcd:** nightly snapshot to `/Pve-x299/backups/etcd` on the NAS. You can also run one on demand:
  ```bash
  kubectl -n backups create job --from=cronjob/etcd-backup etcd-test
  kubectl -n backups logs job/etcd-test --all-containers
  ```
  A snapshot contains every Secret in the cluster, so the folder must stay private.
- **Vaultwarden:** nightly snapshot (consistent SQLite `.backup`, RSA keys, attachments, config) to
  `/Pve-x299/backups/vaultwarden`. You can test it with:
  ```bash
  kubectl -n vaultwarden create job --from=cronjob/vaultwarden-backup vw-test
  kubectl -n vaultwarden logs job/vw-test -f
  ```
  To restore it, scale the deployment to 0, unpack the archive into `/var/lib/vaultwarden` on
  `k8s-w-1`, then scale back to 1. An encrypted `.json` export from the web vault kept off the
  cluster is a good second copy.
- **VMs:** Proxmox backup jobs to the NAS (storage `qnap-backup`).

## Secrets

Nothing secret is stored in this repository.

- I keep API keys and passwords in Vaultwarden, never in the repository or in chat.
- The local CA private key is only in the cluster Secret `cert-manager/homelab-ca`.
- The Discord token and webhook URL are secrets too (cluster Secrets `homelab-bot/bot-secrets` and `poe2-bot/poe2-bot-secrets`, and the Uptime Kuma database).
- Two-factor (TOTP) is enabled on the Proxmox web login. API tokens bypass it, so they should be scoped.
- The Proxmox API token comes from the `PROXMOX_VE_API_TOKEN` environment variable. On a
  Windows workstation it can be kept encrypted with DPAPI and loaded on demand.
- `terraform.tfvars`, `*.tfstate*`, `.terraform/` and key files are in `.gitignore`.
  State can contain secrets, so its backup has to be private.
- `.terraform.lock.hcl` is committed because it pins the provider version.
- Application credentials live in Kubernetes Secrets created by hand (see above).
- I check every commit first: `git diff --cached | grep -iE "token|secret|password|base64:"` should
  show nothing sensitive.

## Notes and lessons learned

- `proxmox_virtual_environment_download_file` is deprecated in favour of `proxmox_download_file`.
- The file name of the downloaded cloud image must end in `.qcow2`.
- If the image download fails with HTTP 403 "Permission check failed", the API token is missing
  `Sys.AccessNetwork` on the node (see prerequisites).
- The QEMU guest agent only starts when the VM has the agent option enabled in Proxmox, so the Ansible
  task checks for the virtio channel first. Enabling the option is a hardware change and needs a full
  stop and start of the VM.
- Ansible handlers do not run when a play fails. Settings that must be live (such as
  `net.ipv4.ip_forward`) are applied directly with `ansible.posix.sysctl`.
- Ubuntu's containerd package does not create `/etc/containerd/`, so the role creates it before
  generating the default config.
- Helm repositories are per user and the playbooks run Helm as root, so on the control plane it is
  `sudo helm`. Root has no kubeconfig either, that needs `--kubeconfig /etc/kubernetes/admin.conf`.
- Unpinned charts can break a rebuild. The Traefik chart already moved its Service settings under
  `service.spec` once.
- Pods inherit `home.arpa` as a DNS search domain. A MikroTik wildcard such as `.*\.home\.arpa`
  therefore also answers `external-name.com.home.arpa`, which sends external lookups from pods to
  Traefik. The fix is to restrict the entry to single labels (`^[a-z0-9-]+\.home\.arpa$`) or lower
  `ndots` on the affected pods. In-cluster URLs in Homepage use a trailing dot
  (`...svc.cluster.local.`) for the same reason.
- With `ndots: 1`, short names such as `loki.monitoring` stop resolving in that pod. In Grafana it would
  break both the Prometheus and the Loki data source.
- SQLite does not belong on NFS. Uptime Kuma and Speedtest Tracker use it, so they keep their data in
  `hostPath` volumes, are pinned to one node with `nodeSelector` and use `strategy: Recreate`.
- Glances runs on the Proxmox host (`:61208`). Each Glances tile in Homepage needs a `metric` (for
  example `sensor:Package id 0`, `fs:/`, `network:vmbr0`), and
  `curl http://<host>:61208/api/4/sensors` lists the real names.
- Homepage only sees config changes after a restart, because an init container copies the config from
  the ConfigMap.
- Traefik answers 404 for requests without a hostname, so its Homepage tile monitors a real route
  (`http://homepage.home.arpa`) and not the bare IP.
- The Vaultwarden web vault and the Bitwarden clients need HTTPS. Plain HTTP only works on
  `localhost`, for example through `kubectl port-forward`.
- The Quadro P2200 is a Pascal card and driver branch 580 is the last one that supports it, so the
  `nvidia` role pins `nvidia-headless-580` and the matching utils/encode/decode libraries. The card has
  no AV1 support.
- For GPU passthrough the VM needs `machine = q35` and `pcie = true`, and uses the PCI mapping `p2200`.
  The host must bind both GPU functions to `vfio-pci`.
- `nvidia-ctk runtime configure` does not touch `config.toml`, it writes a drop-in file
  (`/etc/containerd/conf.d/99-nvidia.toml`). `containerd config dump | grep nvidia` shows the merged
  result.
- NVENC has to be enabled in Jellyfin after the first start (Dashboard, Playback, Transcoding).
- Pods that fetch metadata need `ndots: 1` or the MikroTik regexp from the DNS note above.
- An unbounded Jellyfin transcode cache once filled the 60 GB node disk. The kubelet evicted the pod
  for DiskPressure, and the replacement failed with `UnexpectedAdmissionError` because the single GPU
  was still held. Transcodes now live on a separate disk. This cleans up the failed pods:
  `kubectl -n jellyfin delete pod --field-selector=status.phase=Failed`
- An `emptyDir` is stored on the node's root disk, and the pod's `ephemeral-storage` limit must be higher
  than its `sizeLimit`.
- Trying to shrink a VM disk fails with `Cannot shrink ... it is not supported`. `local-lvm` is
  thin-provisioned, so a larger `disk` in `nodes.tf` costs nothing until it is used.
- Homepage's Kubernetes integration lists Ingresses, so its ClusterRole needs `get`/`list` on
  `ingresses` (and `metrics.k8s.io` for the cluster widget). Without it the log fills with `forbidden`
  errors.
- The control plane is one VM on one Proxmox host. A rebuild is quick to recover with, but it does not
  give availability. Extra control-plane VMs would help with VM and upgrade problems, but the host
  would still be a single point of failure.
- With `agent { enabled = true }`, `tofu apply` keeps waiting after the VMs are up (5 minutes by
  default). The provider wants the QEMU guest agent to report IPs, but the cloud image has no agent until
  `site.yml` installs it. The IPs are static, so `main.tf` sets a short `timeout` and nothing is lost. The
  agent still has to stay enabled, because the base role only starts it when the virtio channel exists.
- A rebuilt VM at the same IP has a new SSH host key. `ssh-keygen -R <ip>` removes the old one.
- Home Assistant stayed on an old version through restarts, because with `:latest` and
  `imagePullPolicy: IfNotPresent` the node keeps using the image it already has. Now the manifest has a
  version tag.
- Kubernetes does not move running pods to a new node. After `k8s-w-4` joined, `k8s-w-1` and `k8s-w-2` were
  still short on RAM until I restarted some deployments.
- My iPhone couldn't open `*.home.arpa` because it got the access point's address as DNS server over Wi-Fi.
  I had to set it to `192.168.88.1` by hand.
- The first Transmission exporter I picked (`metalmatze/transmission-exporter`) is archived, and its image
  has no torrent size or peer metrics.
- Healthy downloads can show 0 speed for a moment, that is why the stalled alert waits 15 minutes.
- The HomeKit bridge in Home Assistant only looks for devices when it starts, so it needs a reload after
  adding new ones.
- Git on Windows can turn LF line endings into CRLF, which breaks shell scripts in bash. `.gitattributes`
  forces LF for `*.sh` and `power/`.
