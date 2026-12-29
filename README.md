# **Docsi's homelab**

This homelab project is based on the concept of [Infrastructure as Code](https://en.wikipedia.org/wiki/Infrastructure_as_code), with [GitOps](https://about.gitlab.com/topics/gitops/) automation planned for provisioning, operating, and updating self-hosted services.
It can be used as a template for setting up your own and customizing it (_the IP addresses are there as a reference_).

## Overview

I just got into the homelabbing rabbit hole recently, so the project is still in its early stages. I'm planning on running way more services than I do now and switching some up in the process.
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

- [x] Applications: Jellyfin, Home Assistant, Vaultwarden, Homepage, TrguiNG, etc.
- [x] Automated VM provisioning on Proxmox with OpenTofu
- [x] Automated Kubernetes installation with Ansible and kubeadm
- [x] GPU passthrough and hardware transcoding (NVENC)
- [x] Automated certificate management with a local CA
- [x] Local DNS names (`*.home.arpa`) for exposed services
- [x] VPN (Tailscale)
- [x] Dynamic storage on the NAS over NFS
- [x] Metrics, dashboards and logs (Prometheus, Grafana, Loki)
- [x] Alerts to Discord
- [x] Nightly etcd and Vaultwarden backups to the NAS
- [x] Discord bot for cluster and backup status
- [x] Safe shutdown of the whole lab from a password-protected button

Planned features:

- [ ] Installing and managing applications using GitOps (Argo CD)
- [ ] CI/CD platform (GitHub Actions)
- [ ] Infrastructure testing
- [ ] Automated version update (with approval)
- [ ] Encrypted secrets in Git (SOPS)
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
        <td>Sets up the nodes, the cluster, the platform services and the apps</td>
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
        <td>Installs the platform services and the monitoring</td>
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
        <td><a href="ansible/apps.yml"><code>ansible/apps.yml</code></a></td>
        <td>Applications</td>
    </tr>
    <tr>
        <td><a href="ansible/roles/"><code>ansible/roles/</code></a></td>
        <td>Installing prerequisites for the specific roles</td>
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
        <td>Values for the charts (kube-prometheus-stack, Loki, Alloy)</td>
    </tr>
    <tr>
        <td><a href="k8s/archive/"><code>k8s/archive/</code></a></td>
        <td>Manifests that are no longer deployed</td>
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
        <td><picture><source media="(prefers-color-scheme: dark)" srcset="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/vaultwarden-light.svg"><img width="32" src="https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/vaultwarden.svg" alt="Vaultwarden"></picture></td>
        <td><a href="https://github.com/dani-garcia/vaultwarden">Vaultwarden</a></td>
        <td><a href="https://vault.home.arpa"><code>https://vault.home.arpa</code></a></td>
        <td>Self-hosted password manager that works with the Bitwarden apps</td>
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
        <td>Tracks Path of Exile 2 player's trade listings and sends a message when something sells</td>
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
</table>

_`*.home.arpa` names resolve through a static DNS entry on the MikroTik that points to the
Traefik address `192.168.88.100`_

## Some screenshots from deployed services

<div align="center">

|             Homepage dashboard             |
| :----------------------------------------: |
| ![homepage](docs/screenshots/homepage.png) |

| Grafana dashboard with vitals for nodes, pods and the cluster |
| :-----------------------------------------------------------: |
|    ![grafana-vitals](docs/screenshots/grafana-vitals.png)     |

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

- `proxmox_download_file` is the preferred way for installing cloud images, also it must end in `.qcow2`.
- If the image download fails with HTTP 403 "Permission check failed", the API token is missing
  `Sys.AccessNetwork` on the node.
- The QEMU guest agent only starts when the VM has the agent option enabled in Proxmox, so the Ansible
  task checks for the virtio channel first. Enabling the option is a hardware change and needs a full
  stop and start of the VM.
- Ansible handlers do not run when a play fails. Settings that must be live (such as
  `net.ipv4.ip_forward`) are applied directly with `ansible.posix.sysctl`.
- Ubuntu's containerd package does not create `/etc/containerd/`, so the role creates it before
  generating the default config.
- Helm repositories are per user and the playbooks run Helm as root, so on the control plane it is
  `sudo helm`. Root has no kubeconfig either, so it needs `--kubeconfig /etc/kubernetes/admin.conf`.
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
- `nvidia-ctk runtime configure` does not touch `config.toml` but writes a drop-in file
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
- My iPhone couldn't open `*.home.arpa` because it got the access point's address as its DNS server over Wi-Fi.
  I had to set it to `192.168.88.1` by hand.
- The first Transmission exporter I picked (`metalmatze/transmission-exporter`) is archived, and its image
  has no torrent size or peer metrics.
- Healthy downloads can show 0 speed for a moment, which is why the stalled alert waits 15 minutes.
- The HomeKit bridge in Home Assistant only looks for devices when it starts, so it needs a reload after
  adding new ones.
- Git on Windows can turn LF line endings into CRLF, which breaks shell scripts in bash. `.gitattributes`
  forces LF for `*.sh` and `power/`.
