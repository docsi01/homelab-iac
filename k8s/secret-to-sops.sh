#!/usr/bin/env bash
# copies a Secret from the cluster into an encrypted file, the plain values never touch the disk
# usage: k8s/secret-to-sops.sh <namespace> <secret> <file>.enc.yaml
set -euo pipefail

ns="$1" name="$2" file="$3"
[ ! -e "$file" ] || { echo "$file already exists" >&2; exit 1; }

# shellcheck disable=SC2016
template='apiVersion: isindir.github.com/v1alpha3
kind: SopsSecret
metadata:
  name: {{.metadata.name}}
  namespace: {{.metadata.namespace}}
spec:
  secretTemplates:
    - name: {{.metadata.name}}
      stringData:
{{- range $key, $value := .data}}
        {{$key}}: {{$value | base64decode | printf "%q"}}
{{- end}}
'

encrypted="$(kubectl -n "$ns" get secret "$name" -o go-template="$template" |
  sops encrypt --filename-override "$file" --input-type yaml --output-type yaml)"
printf '%s\n' "$encrypted" > "$file"
echo "Saved $file"