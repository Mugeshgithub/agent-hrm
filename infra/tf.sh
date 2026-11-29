#!/bin/bash
# infra/tf.sh [bootstrap] <terraform arguments>, on the owner's Mac after `aws login --region eu-north-1`: Terraform in Docker (nothing to install).
# The sign-in's keys last 15 minutes and making the database can take longer, so a fresh copy is kept in a private folder while Terraform runs.
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION=eu-north-1
dir=infra; files=()
if [ "${1:-}" = bootstrap ]; then dir=infra/bootstrap; shift; fi
if [ $dir != infra ] && [ "${1:-}" = destroy ]; then echo "Refused: Terraform's records are never deleted." >&2; exit 1; fi
case "${1:-}" in plan | destroy | apply) # the same values for both folders; a saved plan already holds them
  if [ $dir != infra ] && [[ "${*: -1}" != *.tfplan ]]; then files=(-var-file=../terraform.tfvars); fi ;;
esac
command=${1:?terraform arguments}; shift
tty=(); if [ -t 0 ] && [ -t 1 ]; then tty=(-it); fi
keys=$(mktemp -d); loop=
trap '[ -z "$loop" ] || { kill "$loop" && wait "$loop"; } 2>/dev/null || true; rm -rf "$keys"' EXIT
fresh() { (umask 077; aws configure export-credentials --format process > "$keys/new" && mv "$keys/new" "$keys/now"); }
fresh || { echo "Sign in first: aws login --region eu-north-1" >&2; exit 1; }
printf '[default]\nregion = eu-north-1\ncredential_process = cat /keys/now\n' > "$keys/config"
(while sleep 30; do fresh 2>/dev/null || true; done) & loop=$!
docker run --rm ${tty[@]+"${tty[@]}"} -v "$keys:/keys:ro" -e AWS_CONFIG_FILE=/keys/config -v "$PWD:/w" -w "/w/$dir" hashicorp/terraform:1.13 \
  "$command" ${files[@]+"${files[@]}"} "$@"
