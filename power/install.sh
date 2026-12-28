#!/usr/bin/env bash
#   bash power/install.sh              # asks for a password the first time
#   bash power/install.sh --password   # set a new password
set -euo pipefail
cd "$(dirname "$0")"

HOST="root@192.168.88.43"
SSH=(ssh -i "$HOME/.ssh/homelab_ed25519" -o BatchMode=yes -o ConnectTimeout=10 "$HOST")
LIB=/usr/local/lib/homelab-power

NEW_PW=0
[ "${1:-}" = "--password" ] && NEW_PW=1
"${SSH[@]}" true
"${SSH[@]}" "test -s /etc/homelab-power/password" || NEW_PW=1

if [ "$NEW_PW" -eq 1 ]; then
  read -rs -p "Power button password (at least 10 characters): " PW; echo
  read -rs -p "Again: " PW2; echo
  [ "$PW" = "$PW2" ] || { echo "They don't match." >&2; exit 1; }
  [ "${#PW}" -ge 10 ] || { echo "Too short." >&2; exit 1; }
fi

tar -cf - server.py run.sh homelab-power.service homelab-shutdown.path homelab-shutdown.service \
  -C .. shutdown-homelab.sh | "${SSH[@]}" "
  set -e
  id homelab-power >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin homelab-power
  install -d -m 755 $LIB
  install -d -m 750 -g homelab-power /etc/homelab-power
  t=\$(mktemp -d); trap 'rm -rf \"\$t\"' EXIT
  tar -xf - --no-same-owner -C \"\$t\"
  install -m 644 \"\$t/server.py\" $LIB/
  install -m 755 \"\$t/run.sh\" \"\$t/shutdown-homelab.sh\" $LIB/
  install -m 644 \"\$t\"/homelab-*.service \"\$t\"/homelab-*.path /etc/systemd/system/"

if [ "$NEW_PW" -eq 1 ]; then
  # goes over stdin so it never shows up in a process list, only the hash is stored
  printf '%s' "$PW" | "${SSH[@]}" "python3 -c '
import hashlib, os, sys
s = os.urandom(16)
h = hashlib.scrypt(sys.stdin.buffer.read(), salt=s, n=16384, r=8, p=1)
print(s.hex() + chr(58) + h.hex())' > /etc/homelab-power/password
    chown root:homelab-power /etc/homelab-power/password
    chmod 640 /etc/homelab-power/password"
  unset PW PW2
fi

"${SSH[@]}" "systemctl daemon-reload
  systemctl enable --quiet homelab-power.service homelab-shutdown.path
  systemctl restart homelab-power.service homelab-shutdown.path
  sleep 1
  curl -fsS http://127.0.0.1:9102/status && echo"
echo "Installed. Try the test run on https://power.home.arpa"
