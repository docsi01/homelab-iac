# **Docsi's homelab**

My homelab project is set up as [Infrastructure as Code](https://en.wikipedia.org/wiki/Infrastructure_as_code) with [GitOps](https://about.gitlab.com/topics/gitops/). [OpenTofu](https://opentofu.org) creates the VMs on Proxmox, [Ansible](https://docs.ansible.com/) sets up the Kubernetes cluster on them, and [Argo CD](https://argoproj.github.io/cd/) deploys the applications from this repository.
It can be used as a template for setting up your own and customizing it (_the IP addresses are there as a reference_).

## Overview

I just got into the homelabbing rabbit hole recently, so the project is still in its early stages. I'm planning on running way more services than I do now and switching some up in the process.
I'm interested in DevOps and Kubernetes, so I chose kubeadm over k3s to learn how a cluster is put together from the ground up. Ansible handles the setup, and I also wanted to try OpenTofu for provisioning the VMs on Proxmox, which has worked well so far.
If you encounter any issues or have any suggestions, please feel free to open an [issue](https://github.com/docsi01/homelab-iac/issues/new) or [PR](https://github.com/docsi01/homelab-iac/pulls).

## Environment

- Proxmox Host:
  - CPU: Intel Core i9-10900X @ 3.70GHz (10 cores, 20 threads)
  - RAM: 64 GB DDR4 3200 MHz
  - Motherboard: MSI X299 Creator
  - GPU: 1 x NVIDIA Quadro P2200
  - Storage:
    - 512 GB NVMe SSD (Proxmox OS, VMs)
    - 1 TB HDD (scratch disk for Jellyfin transcodes)
- Network:
  - Router: MikroTik RB5009UPr+S+IN
  - NAS: QNAP TS-453mini

## Features

- [x] Applications: Jellyfin, Home Assistant, Vaultwarden, Forgejo, Homepage, TrguiNG, etc.
- [x] Automated VM provisioning on Proxmox with OpenTofu
- [x] Automated Kubernetes installation with Ansible and kubeadm
- [x] Installing and managing applications using GitOps (Argo CD)
- [x] Encrypted secrets in Git (SOPS)
- [x] GPU passthrough and hardware transcoding (NVENC)
- [x] Automated certificate management with a local CA
- [x] Local DNS names (`*.home.arpa`) for exposed services
- [x] VPN (Tailscale)
- [x] Dynamic storage on the NAS over NFS
- [x] Metrics, dashboards and logs (Prometheus, Grafana, Loki)
- [x] Alerts to Discord
- [x] Nightly etcd, Vaultwarden and Forgejo backups to the NAS
- [x] Discord bot for cluster and backup status
- [x] Safe shutdown of the whole lab from a password-protected button
- [x] CI/CD platform (GitHub Actions)
- [x] Automated version updates with approval (Renovate)

Planned features:

- [ ] Infrastructure testing
- [ ] Single sign-on
- [ ] Private container registry
- [ ] Automatic OS rolling upgrade
- [ ] Automated backup and restore
- [ ] Support multiple environments (staging, production)

## Stack

<table>
    <tr>
        <th>Logo</th>
        <th>Name</th>
        <th>Description</th>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/proxmox.svg" alt="Proxmox VE"></td>
        <td><a href="https://www.proxmox.com/en/products/proxmox-virtual-environment/overview">Proxmox VE</a></td>
        <td>Hypervisor that runs all the VMs</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/opentofu.svg" alt="OpenTofu"></td>
        <td><a href="https://opentofu.org">OpenTofu</a></td>
        <td>Creates the VMs from a node map, with cloud-init</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/ansible.svg" alt="Ansible"></td>
        <td><a href="https://docs.ansible.com/">Ansible</a></td>
        <td>Sets up the nodes, the cluster, the platform services and Argo CD</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/ubuntu-linux.svg" alt="Ubuntu Server"></td>
        <td><a href="https://ubuntu.com/server">Ubuntu Server</a></td>
        <td>OS of the nodes (24.04)</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/kubernetes.svg" alt="Kubernetes"></td>
        <td><a href="https://kubernetes.io">Kubernetes</a></td>
        <td>Runs all of the services, installed with kubeadm</td>
    </tr>
    <tr>
        <td><picture><source media="(prefers-color-scheme: dark)" srcset="https://cdn.jsdelivr.net/gh/cncf/artwork/projects/containerd/icon/white/containerd-icon-white.svg"><img width="22" src="https://cdn.jsdelivr.net/gh/cncf/artwork/projects/containerd/icon/color/containerd-icon-color.svg" alt="containerd"></picture></td>
        <td><a href="https://containerd.io">containerd</a></td>
        <td>Container runtime</td>
    </tr>
    <tr>
        <td><img width="18" src="https://cdn.jsdelivr.net/gh/flannel-io/flannel/logos/flannel-glyph-color.svg" alt="flannel"></td>
        <td><a href="https://github.com/flannel-io/flannel">flannel</a></td>
        <td>Pod network</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/helm.svg" alt="Helm"></td>
        <td><a href="https://helm.sh">Helm</a></td>
        <td>Charts for the platform services, Argo CD and the monitoring</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/argo-cd.svg" alt="Argo CD"></td>
        <td><a href="https://argoproj.github.io/cd/">Argo CD</a></td>
        <td>Deploys the apps and the monitoring from the repository</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/cncf/artwork/projects/sops/icon/color/sops-icon-color.svg" alt="SOPS"></td>
        <td><a href="https://getsops.io">SOPS</a></td>
        <td>Encrypts the secrets in Git, <a href="https://github.com/isindir/sops-secrets-operator">sops-secrets-operator</a> decrypts them in the cluster</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/metallb.svg" alt="MetalLB"></td>
        <td><a href="https://metallb.io">MetalLB</a></td>
        <td>Gives services an IP address on the LAN</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/traefik.svg" alt="Traefik"></td>
        <td><a href="https://traefik.io/traefik">Traefik</a></td>
        <td>Ingress for the <code>*.home.arpa</code> addresses</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/cert-manager.svg" alt="cert-manager"></td>
        <td><a href="https://cert-manager.io">cert-manager</a></td>
        <td>HTTPS certificates from a local CA</td>
    </tr>
    <tr>
        <td><picture><source media="(prefers-color-scheme: dark)" srcset="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/tailscale-light.svg"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/tailscale.svg" alt="Tailscale"></picture></td>
        <td><a href="https://tailscale.com">Tailscale</a></td>
        <td>VPN for remote access to the LAN</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/nvidia.svg" alt="NVIDIA device plugin"></td>
        <td><a href="https://github.com/NVIDIA/k8s-device-plugin">NVIDIA device plugin</a></td>
        <td>Makes the Quadro P2200 available to Jellyfin</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/prometheus.svg" alt="Prometheus"></td>
        <td><a href="https://prometheus.io">Prometheus</a></td>
        <td>Collects metrics</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/grafana.svg" alt="Grafana"></td>
        <td><a href="https://grafana.com/oss/grafana/">Grafana</a></td>
        <td>Dashboards and alerts</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/loki.svg" alt="Loki"></td>
        <td><a href="https://grafana.com/oss/loki/">Loki</a></td>
        <td>Stores the logs for 14 days</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/alloy.svg" alt="Alloy"></td>
        <td><a href="https://grafana.com/docs/alloy/latest/">Alloy</a></td>
        <td>Sends the pod and system logs to Loki</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/python.svg" alt="Python"></td>
        <td><a href="https://www.python.org">Python</a></td>
        <td>Discord bots and the power button page</td>
    </tr>
</table>

### Nodes

<table>
    <tr>
        <th>Icon</th>
        <th>Name</th>
        <th>Role</th>
        <th>IP</th>
        <th>vCPU</th>
        <th>RAM</th>
        <th>Disk</th>
    </tr>
    <tr>
        <td><img width="32" src="https://raw.githubusercontent.com/kubernetes/community/main/icons/svg/infrastructure_components/unlabeled/control-plane.svg" alt="Control plane"></td>
        <td><code>k8s-cp-1</code></td>
        <td>Control plane</td>
        <td><code>192.168.88.120</code></td>
        <td>2</td>
        <td>4 GB</td>
        <td>40 GB</td>
    </tr>
    <tr>
        <td><img width="32" src="https://raw.githubusercontent.com/kubernetes/community/main/icons/svg/infrastructure_components/unlabeled/node.svg" alt="Worker node"></td>
        <td><code>k8s-w-1</code></td>
        <td>Worker</td>
        <td><code>192.168.88.121</code></td>
        <td>2</td>
        <td>4 GB</td>
        <td>40 GB</td>
    </tr>
    <tr>
        <td><img width="32" src="https://raw.githubusercontent.com/kubernetes/community/main/icons/svg/infrastructure_components/unlabeled/node.svg" alt="Worker node"></td>
        <td><code>k8s-w-2</code></td>
        <td>Worker</td>
        <td><code>192.168.88.122</code></td>
        <td>2</td>
        <td>4 GB</td>
        <td>40 GB</td>
    </tr>
    <tr>
        <td><img width="32" src="https://raw.githubusercontent.com/kubernetes/community/main/icons/svg/infrastructure_components/unlabeled/node.svg" alt="Worker node"></td>
        <td><code>k8s-w-3</code></td>
        <td>GPU worker (<code>gpu=nvidia</code>)</td>
        <td><code>192.168.88.123</code></td>
        <td>4</td>
        <td>8 GB</td>
        <td>100 GB + 400 GB scratch (<code>hdd</code>)</td>
    </tr>
    <tr>
        <td><img width="32" src="https://raw.githubusercontent.com/kubernetes/community/main/icons/svg/infrastructure_components/unlabeled/node.svg" alt="Worker node"></td>
        <td><code>k8s-w-4</code></td>
        <td>Worker</td>
        <td><code>192.168.88.124</code></td>
        <td>2</td>
        <td>4 GB</td>
        <td>40 GB</td>
    </tr>
</table>

## Repository layout

<table>
    <tr>
        <th>Logo</th>
        <th>Path</th>
        <th>Description</th>
    </tr>
    <tr>
        <td rowspan="2"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/opentofu.svg" alt="OpenTofu"></td>
        <td><a href="tofu/"><code>tofu/</code></a></td>
        <td>OpenTofu code that downloads the image and creates the VMs</td>
    </tr>
    <tr>
        <td><a href="tofu/nodes.tf"><code>tofu/nodes.tf</code></a></td>
        <td>Node map: name, VM ID, IP, size, role, GPU</td>
    </tr>
    <tr>
        <td rowspan="9"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/ansible.svg" alt="Ansible"></td>
        <td><a href="ansible/inventory.yml"><code>ansible/inventory.yml</code></a></td>
        <td>The nodes and their groups</td>
    </tr>
    <tr>
        <td><a href="ansible/site.yml"><code>ansible/site.yml</code></a></td>
        <td>Base role on all nodes</td>
    </tr>
    <tr>
        <td><a href="ansible/bootstrap.yml"><code>ansible/bootstrap.yml</code></a></td>
        <td><code>kubeadm init</code>, worker join, labels and taints</td>
    </tr>
    <tr>
        <td><a href="ansible/gpu.yml"><code>ansible/gpu.yml</code></a></td>
        <td>NVIDIA driver and container toolkit for the GPU node</td>
    </tr>
    <tr>
        <td><a href="ansible/scratch.yml"><code>ansible/scratch.yml</code></a></td>
        <td>Formats and mounts the scratch disk on the GPU node</td>
    </tr>
    <tr>
        <td><a href="ansible/tailscale.yml"><code>ansible/tailscale.yml</code></a></td>
        <td>Tailscale subnet router</td>
    </tr>
    <tr>
        <td><a href="ansible/platform.yml"><code>ansible/platform.yml</code></a></td>
        <td>MetalLB, Traefik, NFS provisioner, NVIDIA device plugin, cert-manager</td>
    </tr>
    <tr>
        <td><a href="ansible/argocd.yml"><code>ansible/argocd.yml</code></a></td>
        <td>Argo CD and its root Application</td>
    </tr>
    <tr>
        <td><a href="ansible/roles/"><code>ansible/roles/</code></a></td>
        <td>Installing prerequisites for the specific roles</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/argo-cd.svg" alt="Argo CD"></td>
        <td><a href="k8s/argocd/"><code>k8s/argocd/</code></a></td>
        <td>Values for Argo CD, and one Application file per app</td>
    </tr>
    <tr>
        <td rowspan="4"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/kubernetes.svg" alt="Kubernetes"></td>
        <td><a href="k8s/platform/"><code>k8s/platform/</code></a></td>
        <td>MetalLB pool, cert-manager issuers, values for Traefik, NFS and the NVIDIA device plugin</td>
    </tr>
    <tr>
        <td><a href="k8s/apps/"><code>k8s/apps/</code></a></td>
        <td>Application manifests</td>
    </tr>
    <tr>
        <td><a href="k8s/helm/"><code>k8s/helm/</code></a></td>
        <td>Values for the charts (kube-prometheus-stack, Loki, Alloy) and dashboards</td>
    </tr>
    <tr>
        <td><a href="k8s/archive/"><code>k8s/archive/</code></a></td>
        <td>Manifests that are no longer deployed</td>
    </tr>
    <tr>
        <td rowspan="2"><img width="32" src="https://cdn.jsdelivr.net/gh/cncf/artwork/projects/sops/icon/color/sops-icon-color.svg" alt="SOPS"></td>
        <td><a href=".sops.yaml"><code>.sops.yaml</code></a></td>
        <td>Which files and fields get encrypted, and the public key</td>
    </tr>
    <tr>
        <td><a href="k8s/secret-to-sops.sh"><code>k8s/secret-to-sops.sh</code></a></td>
        <td>Copies a Secret from the cluster into an encrypted file</td>
    </tr>
    <tr>
        <td rowspan="2"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/discord.svg" alt="Discord"></td>
        <td><a href="bot/"><code>bot/</code></a></td>
        <td>Discord bot for cluster and backup status. <code>.env</code> and <code>.venv</code> stay local</td>
    </tr>
    <tr>
        <td><a href="bot_poe2/"><code>bot_poe2/</code></a></td>
        <td>PoE2 trade bot that tracks listings and reports sales</td>
    </tr>
    <tr>
        <td rowspan="2"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/proxmox.svg" alt="Proxmox VE"></td>
        <td><a href="power/"><code>power/</code></a></td>
        <td>Power button page for Homepage, runs on the Proxmox host</td>
    </tr>
    <tr>
        <td><a href="shutdown-homelab.sh"><code>shutdown-homelab.sh</code></a></td>
        <td>Safe shutdown of the whole lab</td>
    </tr>
</table>

## Applications

<table>
    <tr>
        <th>Logo</th>
        <th>App</th>
        <th>Address</th>
        <th>Description</th>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/homepage.png" alt="Homepage"></td>
        <td><a href="https://gethomepage.dev">Homepage</a></td>
        <td><a href="http://homepage.home.arpa"><code>http://homepage.home.arpa</code></a>, NodePort <code>30085</code></td>
        <td>Home page with links to all applications and live stats</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/uptime-kuma.svg" alt="Uptime Kuma"></td>
        <td><a href="https://uptime.kuma.pet">Uptime Kuma</a></td>
        <td><a href="http://kuma.home.arpa"><code>http://kuma.home.arpa</code></a></td>
        <td>Monitors the services and sends a Discord message when one goes down</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/speedtest-tracker.png" alt="Speedtest Tracker"></td>
        <td><a href="https://docs.speedtest-tracker.dev">Speedtest Tracker</a></td>
        <td><a href="http://speedtest.home.arpa"><code>http://speedtest.home.arpa</code></a>, NodePort <code>30088</code></td>
        <td>Measures internet speed every 6 hours, keeps a history of the results</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/home-assistant.svg" alt="Home Assistant"></td>
        <td><a href="https://www.home-assistant.io">Home Assistant</a></td>
        <td><a href="https://ha.home.arpa"><code>https://ha.home.arpa</code></a></td>
        <td>Controls smart home devices and automations (including a bridge to the iPhone's Home app)</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/grafana.svg" alt="Grafana"></td>
        <td><a href="https://grafana.com/oss/grafana/">Grafana</a></td>
        <td><a href="https://grafana.home.arpa"><code>https://grafana.home.arpa</code></a></td>
        <td>Dashboards for nodes, pods and the cluster, with torrent alerts to Discord</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/argo-cd.svg" alt="Argo CD"></td>
        <td><a href="https://argoproj.github.io/cd/">Argo CD</a></td>
        <td><a href="https://argocd.home.arpa"><code>https://argocd.home.arpa</code></a></td>
        <td>Deploys the apps and shows when something is different in the cluster</td>
    </tr>
    <tr>
        <td><picture><source media="(prefers-color-scheme: dark)" srcset="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/vaultwarden-light.svg"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/vaultwarden.svg" alt="Vaultwarden"></picture></td>
        <td><a href="https://github.com/dani-garcia/vaultwarden">Vaultwarden</a></td>
        <td><a href="https://vault.home.arpa"><code>https://vault.home.arpa</code></a></td>
        <td>Self-hosted password manager that works with the Bitwarden apps</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/forgejo.svg" alt="Forgejo"></td>
        <td><a href="https://forgejo.org">Forgejo</a></td>
        <td><a href="https://git.home.arpa"><code>https://git.home.arpa</code></a>, SSH on <code>192.168.88.101</code></td>
        <td>Self-hosted Git server for private repositories</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/jellyfin.svg" alt="Jellyfin"></td>
        <td><a href="https://jellyfin.org">Jellyfin</a></td>
        <td><a href="http://jellyfin.home.arpa"><code>http://jellyfin.home.arpa</code></a>, NodePort <code>30096</code></td>
        <td>Streams movies and series from the NAS, with transcoding on the GPU</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/transmission.svg" alt="TrguiNG"></td>
        <td><a href="https://github.com/openscopeproject/TrguiNG">TrguiNG</a></td>
        <td><a href="https://torrent.home.arpa"><code>https://torrent.home.arpa</code></a></td>
        <td>Web GUI for Transmission on the NAS</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/discord.svg" alt="Discord bot"></td>
        <td>Discord bot</td>
        <td>namespace <code>homelab-bot</code></td>
        <td>Slash commands for the status of the nodes, pods, backups and alerts</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/discord.svg" alt="PoE2 bot"></td>
        <td>PoE2 bot</td>
        <td>namespace <code>poe2-bot</code></td>
        <td>Tracks a Path of Exile 2 player's trade listings and sends a message when something sells</td>
    </tr>
    <tr>
        <td><img width="32" src="https://raw.githubusercontent.com/kubernetes/community/main/icons/svg/infrastructure_components/unlabeled/etcd.svg" alt="etcd backup"></td>
        <td>etcd backup</td>
        <td>CronJob <code>backups/etcd-backup</code></td>
        <td>Saves a snapshot of the cluster state to the NAS every night</td>
    </tr>
    <tr>
        <td><picture><source media="(prefers-color-scheme: dark)" srcset="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/vaultwarden-light.svg"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/vaultwarden.svg" alt="Vaultwarden backup"></picture></td>
        <td>Vaultwarden backup</td>
        <td>CronJob <code>vaultwarden/vaultwarden-backup</code></td>
        <td>Saves the password database, keys and attachments to the NAS every night</td>
    </tr>
    <tr>
        <td><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/forgejo.svg" alt="Forgejo backup"></td>
        <td>Forgejo backup</td>
        <td>CronJob <code>forgejo/forgejo-backup</code></td>
        <td>Saves the repositories, database and keys to the NAS every night</td>
    </tr>
</table>

_`*.home.arpa` names resolve through a static DNS entry on the MikroTik that points to the
Traefik address `192.168.88.100`_

## Secrets

The app secrets are in the repository as `*.enc.yaml` files, encrypted with SOPS and an [age](https://github.com/FiloSottile/age) key. Argo CD applies them the other manifests, then `sops-secrets-operator` decrypts them and creates the normal Kubernetes Secrets. GitHub Actions fails if a secret in `k8s/` isn't encrypted.

The private key isn't in the repository. It's in `~/.config/sops/age/keys.txt` on my PC and in the `sops-age-key` Secret in the cluster, and it has a backup outside the homelab too, because nothing can be decrypted without it.

To change a secret, open it with `sops`, which encrypts it again on save:

```bash
sops k8s/apps/homepage/secrets.enc.yaml
```

After it's merged, the app needs a restart to pick up the new value:

```bash
kubectl -n homepage rollout restart deployment homepage
```

On a new cluster, the key has to be added by hand before the operator can start:

```bash
kubectl create namespace sops
kubectl -n sops create secret generic sops-age-key --from-file=keys.txt=$HOME/.config/sops/age/keys.txt
```

## Some screenshots from deployed services

<div align="center">

|             Homepage dashboard             |
| :----------------------------------------: |
| ![homepage](docs/screenshots/homepage.png) |

| Grafana dashboard with vitals for nodes, pods and the cluster |
| :-----------------------------------------------------------: |
|    ![grafana-vitals](docs/screenshots/grafana-vitals.png)     |

|       Grafana dashboard with pod memory and suggestions        |
| :------------------------------------------------------------: |
| ![grafana-pod-memory](docs/screenshots/grafana-pod-memory.png) |

|    ArgoCD for continuous deployment    |
| :------------------------------------: |
| ![argocd](docs/screenshots/argocd.png) |

|             Uptime Kuma status page              |
| :----------------------------------------------: |
| ![uptime-kuma](docs/screenshots/uptime-kuma.png) |

|                   Proxmox VMs                    |
| :----------------------------------------------: |
| ![proxmox-vms](docs/screenshots/proxmox-vms.png) |

|                   Kubernetes nodes                   |
| :--------------------------------------------------: |
| ![kubectl-nodes](docs/screenshots/kubectl-nodes.png) |

|        Jellyfin transcoding on the GPU (NVENC)         |
| :----------------------------------------------------: |
| ![jellyfin-nvenc](docs/screenshots/jellyfin-nvenc.png) |

|             Uptime Kuma alert in Discord             |             Discord bot `/status` command              |
| :--------------------------------------------------: | :----------------------------------------------------: |
| ![discord-alert](docs/screenshots/discord-alert.png) | ![discord-status](docs/screenshots/discord-status.png) |

</div>

## Notes and lessons learned

A few things that needed some head scratching to figure out:

### Proxmox & VMs

- Provisioning VMs with OpenTofu was a bit of a pain at first. The first problem was getting the Ubuntu cloud image downloaded. `proxmox_virtual_environment_download_file` is no longer maintained, so I had to switch to `proxmox_download_file`, and the filename had to end in `.qcow2` or it would fail again. Even after switching to that, downloads failed with HTTP 403 because the `tofu@pve` API token was missing `Sys.AccessNetwork` on the node.

- The QEMU guest agent only starts when the option is turned on in the VM's Proxmox settings first, and turning it on later counts as a hardware change that needs a full stop and start. With `agent { enabled = true }`, `tofu apply` also sat there waiting up to 5 minutes after the VMs boot because the cloud image didn't actually have the agent until `site.yml` installed it. Now since all the IPs are static anyway, `main.tf` just sets a short `timeout` and moves on, while keeping the option enabled so the base role sees the virtio channel and starts the agent later.

- Proxmox refuses to shrink VM disks (`Cannot shrink ... it is not supported`), so `disk` in `nodes.tf` can only stay the same or go up. Luckily `local-lvm` is thin-provisioned, so bumping the size doesn't take up space until it's actually used.

- Rebuilding a VM at the same IP gives it a new SSH host key, so run `ssh-keygen -R <ip>` to clear the old one.

### Kubernetes & Helm

- During node setup, Ubuntu's `containerd` package didn't create `/etc/containerd/` on its own, so the base role has to make that folder first before generating the default config. Then Helm repos are per user and the playbooks run Helm as root, running it on the control plane means using `sudo helm`. Root doesn't have a kubeconfig configured either, so it also needs `--kubeconfig /etc/kubernetes/admin.conf`. Leaving Helm charts unpinned can also break a rebuild later on, which already happened once with Traefik, when the chart moved its Service settings under `service.spec`.

- An `emptyDir` volume sits on the node's root disk, so the pod's `ephemeral-storage` limit has to be higher than its `sizeLimit`. And when `k8s-w-4` joined the cluster, nothing shifted over on its own because Kubernetes doesn't move pods that are already running. `k8s-w-1` and `k8s-w-2` just stayed short on RAM until I restarted some deployments and let them reschedule onto the new node. It's also still just a single control plane VM (`k8s-cp-1`) on one Proxmox host, so it doesn't give real availability, just a quick rebuild when I need to recover from something.

- Argo CD ignores `EndpointSlice` objects by default, so I had to set my own `resource.exclusions` for it to manage the one behind the power button. The kube-prometheus-stack chart also makes a new token for the Grafana image renderer on every render, so it would never be in sync without a secret. Deleting an Application on the Argo CD page deletes the running app too, unless you pick Non-cascading.

- The SOPS operator doesn't touch a Secret that it didn't create, so the ones I made manually needed the `sopssecret/managed=true` annotation before it took them over.

### Networking & DNS

- Pods inherit `home.arpa` as a DNS search domain, so a MikroTik wildcard like `.*\.home\.arpa` also matches `external-name.com.home.arpa` and sends external lookups (like metadata fetches) to Traefik. Restricting the regex to single labels (`^[a-z0-9-]+\.home\.arpa$`) fixes it. Setting `ndots: 1` on a pod also works around it, though that breaks short names like `loki.monitoring`.
- Traefik returns 404 if you hit it without a hostname.

### GPU & Jellyfin

- The Quadro P2200 is a Pascal card, and branch 580 is the last driver that supports it, so the `nvidia` role pins `nvidia-headless-580` with the matching utils/encode/decode packages (and no AV1 support).
- For GPU passthrough, the VM needs `machine = q35`, `pcie = true`, and the `p2200` PCI mapping, and the host has to bind both GPU functions to `vfio-pci`.
- Don't forget to enable NVENC in Jellyfin after the first start, otherwise hardware transcoding won't work.
- An unbounded Jellyfin transcode cache filled up the 60 GB node disk once, so I increased its size to 100 GB which didn't help, kubelet evicted the pod for DiskPressure and the new one failed with `UnexpectedAdmissionError` because the GPU was still held, so transcodes live on the `hdd` now.

### Apps

- Uptime Kuma and Speedtest Tracker use SQLite, so I keep their data on `hostPath` volumes instead of NFS.
- Homepage copies its config from the ConfigMap with an init container, so changes don't show up until you restart it.
- Vaultwarden's web vault and the Bitwarden clients need HTTPS. Plain HTTP only works on `localhost`.
- Home Assistant stayed on an old version through restarts because `:latest` with `imagePullPolicy: IfNotPresent` just keeps reusing the image already on the node.
- Home Assistant's HomeKit bridge only checks for devices on startup, so you have to reload it after adding new ones.
- Healthy downloads can show 0 speed for a bit, so the stalled alert waits 15 minutes before firing.

### Ansible & Git

- Ansible handlers don't run when a play fails, so anything that needs to be active right away (like `net.ipv4.ip_forward`) gets applied directly with `ansible.posix.sysctl`.
- Git on Windows can turn LF line endings into CRLF and break bash scripts, so `.gitattributes` forces LF for `*.sh`, `*.enc.yaml`, `power/` and the code of the bots. Git in WSL doesn't convert them by default, so `git add .` from there once committed 19 files I never touched. Setting `core.autocrlf` to `true` in the repository fixed it.
