#!/usr/bin/env bash
# fails if a secret in k8s isn't encrypted, prints the line number but never the value
set -euo pipefail
cd "$(dirname "$0")/../.."
failed=0

if grep -rnE '^[ -]*(kind: *"?Secret"?|secretGenerator:)[[:space:]]*(#.*)?$' k8s --include='*.yaml'; then
  echo "Plain Secret found, encrypt it with sops" >&2
  failed=1
fi

# every value under spec in a SopsSecret has to start with ENC[
while IFS= read -r file; do
  awk '
    /^[^ ]/ { inside = /^spec:/; next }
    inside && !/^ *(- )?[A-Za-z0-9_.-]+: *\r?$/ && !/: ENC\[AES256_GCM,/ {
      print FILENAME ":" FNR ": not encrypted"; bad = 1
    }
    END { exit bad }
  ' "$file" || failed=1
  grep -q '^sops:' "$file" || { echo "$file: not encrypted with sops"; failed=1; }
done < <(grep -rlE '^kind: *"?SopsSecret' k8s --include='*.yaml')

[ "$failed" -eq 0 ] && echo "All secrets are encrypted."
exit "$failed"