#!/usr/bin/env bash
# Safe shutdown of the homelab: etcd snapshot -> workers -> control plane -> Proxmox host.
# Usage:
#   ./shutdown-homelab.sh            # dry run: only prints what it would do
#   ./shutdown-homelab.sh --go       # really shuts everything down
#   ./shutdown-homelab.sh --go --no-host   # shut down the VMs but keep the Proxmox host on
#
# --local is for running on the Proxmox host itself (the power button on Homepage does this, see power/)

set -euo pipefail

# ---- settings (edit these) --------------------------------------------------
PVE_HOST="192.168.88.43"
PVE_USER="root"
SSH_KEY="${HOME}/.ssh/homelab_ed25519"      # key that is allowed to log in to the Proxmox host
KUBECONFIG="${KUBECONFIG:-$HOME/.kube/homelab-config}"
# VM names as they appear in `qm list`. Workers first, control plane LAST.
WORKERS=(k8s-w-4 k8s-w-3 k8s-w-2 k8s-w-1)   # add new workers here too
CONTROL_PLANE=(k8s-cp-1)
VM_TIMEOUT=180                              # seconds to wait for each VM to power off
# -----------------------------------------------------------------------------

GO=0; SHUT_HOST=1; LOCAL=0
for a in "$@"; do
  case "$a" in
    --go) GO=1 ;;
    --no-host) SHUT_HOST=0 ;;
    --local) LOCAL=1 ;;
    *) echo "Unknown option: $a" >&2; exit 2 ;;
  esac
done

export KUBECONFIG
SSH=(ssh -i "$SSH_KEY" -o BatchMode=yes -o ConnectTimeout=10 "${PVE_USER}@${PVE_HOST}")
if [ "$LOCAL" -eq 1 ]; then
  # already on the Proxmox host: no ssh, and kubectl runs inside the control plane VM through the guest agent
  SSH=(bash -c)
  kubectl() {
    local id
    id="$(vmid_of "${CONTROL_PLANE[0]}")"
    [ -n "$id" ] || return 1
    qm guest exec "$id" --timeout 200 -- kubectl --kubeconfig /etc/kubernetes/admin.conf "$@" | python3 -c '
import json, sys
r = json.load(sys.stdin)
sys.stdout.write(r.get("out-data", ""))
sys.stderr.write(r.get("err-data", ""))
sys.exit(r.get("exitcode", 1))'
  }
fi

say()  { printf '\n==> %s\n' "$*"; }
run()  { if [ "$GO" -eq 1 ]; then "$@"; else printf '[dry-run] %s\n' "$*"; fi; }
pve()  { if [ "$GO" -eq 1 ]; then "${SSH[@]}" "$@"; else printf '[dry-run] ssh %s@%s %s\n' "$PVE_USER" "$PVE_HOST" "$*"; fi; }

# Look up a VM id by name on the Proxmox host (read-only, runs even in dry-run mode).
vmid_of() { "${SSH[@]}" "qm list" | awk -v n="$1" '$2==n {print $1}'; }

[ "$GO" -eq 1 ] || echo "DRY RUN - nothing will be changed. Re-run with --go to shut down."

# 0. Preflight: make sure we can reach the Proxmox host before touching anything
say "Checking SSH access to ${PVE_USER}@${PVE_HOST}"
if ! "${SSH[@]}" "qm list" >/dev/null 2>&1; then
  echo "Cannot run 'qm list' on ${PVE_HOST}. Fix this first, then re-run:" >&2
  echo "  ssh -i ${SSH_KEY} ${PVE_USER}@${PVE_HOST} hostname   # accept the host key once" >&2
  echo "  (if that says 'Permission denied', run ssh-copy-id for the key)" >&2
  exit 1
fi
echo "OK"

# 1. Fresh etcd snapshot (skipped quietly if the cluster is already down or the CronJob has another name)
say "Taking a final etcd backup"
if kubectl -n backups get cronjob etcd-backup >/dev/null 2>&1; then
  JOB="etcd-backup-preshutdown-$(date +%s)"
  run kubectl -n backups create job "$JOB" --from=cronjob/etcd-backup
  if [ "$GO" -eq 1 ]; then
    kubectl -n backups wait --for=condition=complete "job/$JOB" --timeout=180s \
      || { echo "etcd backup did not finish. Aborting so you can check it."; exit 1; }
    kubectl -n backups delete job "$JOB" >/dev/null
  fi
else
  echo "No cronjob 'etcd-backup' in namespace 'backups' (or cluster unreachable) - skipping."
fi

# 2. Gracefully shut down the VMs (ACPI via Proxmox, so systemd stops kubelet and containers cleanly)
shutdown_vm() {
  local name="$1" id
  id="$(vmid_of "$name" || true)"
  if [ -z "$id" ]; then echo "VM '$name' not found on $PVE_HOST - skipping."; return; fi
  say "Shutting down $name (VM $id)"
  pve "qm shutdown $id --timeout $VM_TIMEOUT"
  if [ "$GO" -eq 1 ]; then
    for _ in $(seq 1 $((VM_TIMEOUT / 5 + 6))); do
      state="$("${SSH[@]}" "qm status $id" | awk '{print $2}')"
      [ "$state" = "stopped" ] && { echo "$name is off."; return; }
      sleep 5
    done
    echo "$name did not stop in time. Not forcing it; check it manually." >&2
    exit 1
  fi
}

for vm in "${WORKERS[@]}"; do shutdown_vm "$vm"; done
for vm in "${CONTROL_PLANE[@]}"; do shutdown_vm "$vm"; done

# 3. Proxmox host
if [ "$SHUT_HOST" -eq 1 ]; then
  say "Shutting down the Proxmox host"
  pve "shutdown -h now" || true   # the connection drops as the host goes down
else
  say "Leaving the Proxmox host running (--no-host)"
fi

say "Done."
echo "Reminder: the QNAP NAS and the MikroTik router are NOT touched by this script."