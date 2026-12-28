#!/usr/bin/env bash
set -uo pipefail
REQUEST=/run/homelab-power/request
STATUS=/run/homelab-shutdown

echo running > "$STATUS/state"
mode="$(head -c 8 "$REQUEST")"
rm -f "$REQUEST"

args=(--local)
[ "$mode" = "go" ] && args+=(--go)
if /usr/local/lib/homelab-power/shutdown-homelab.sh "${args[@]}" 2>&1 | tee "$STATUS/log"; then
  echo ok > "$STATUS/state"
else
  echo failed > "$STATUS/state"
  exit 1
fi
