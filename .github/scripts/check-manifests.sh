#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

KUBE_VERSION=1.37.0 # change this after a cluster upgrade
CRDS='https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json'

check() {
  kubeconform -strict -summary -kubernetes-version "$KUBE_VERSION" \
    -schema-location default -schema-location "$CRDS" "$@"
}

# first value of a key in an Application file
field() { awk -v k="$1:" '{ sub(/\r$/, ""); sub(/^ *- /, "") } $1 == k { print $2; exit }' "$2"; }

target_namespace() { awk '{ sub(/\r$/, "") } $1 == "namespace:" { n = $2 } END { print n }' "$1"; }


render() {
  local file="$1" chart path values
  chart="$(field chart "$file")"
  if [ -n "$chart" ]; then
    values="$(sed -n 's/.*[$]values\/\([^[:space:]]*\).*/\1/p' "$file")"
    helm template "$(field name "$file")" "$chart" \
      --repo "$(field repoURL "$file")" --version "$(field targetRevision "$file")" \
      --namespace "$(target_namespace "$file")" --kube-version "$KUBE_VERSION" --api-versions monitoring.coreos.com/v1 \
      --values "$values"
    return
  fi
  path="$(field path "$file")"
  [ -d "$path" ] || { echo "$file: no folder '$path'" >&2; return 1; }
  if [ -f "$path/kustomization.yaml" ]; then
    kubectl kustomize --load-restrictor LoadRestrictionsNone "$path"
  else
    # the newline keeps files without one at the end from running together
    for f in "$path"/*.yaml; do printf -- '---\n'; cat "$f"; echo; done
  fi
}

failed=()
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT

echo "== Applications and platform"
check k8s/argocd/root.yaml k8s/argocd/apps k8s/platform/cert-issuers.yaml k8s/platform/metallb-config.yaml || failed+=(argocd/platform)

for file in k8s/argocd/apps/*.yaml; do
  name="$(basename "$file" .yaml)"
  echo "== $name"
  if ! render "$file" > "$out/$name.yaml" || ! check "$out/$name.yaml"; then failed+=("$name"); fi
done

echo "== dashboards"
if ! kubectl kustomize k8s/helm/dashboards > "$out/dashboards.yaml" || ! check "$out/dashboards.yaml"; then failed+=(dashboards); fi

if [ "${#failed[@]}" -gt 0 ]; then
  echo "Failed: ${failed[*]}" >&2
  exit 1
fi
echo "All good."
