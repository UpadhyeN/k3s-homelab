#!/usr/bin/env bash
set -euo pipefail

deploy_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
terraform_dir="$deploy_dir/terraform"

if [[ -f "$terraform_dir/terraform.tfstate" ]]; then
    echo "Destroying Terraform-managed lab..."
    terraform -chdir="$terraform_dir" init
    terraform -chdir="$terraform_dir" destroy -auto-approve
fi

cluster=$(k3d cluster list --no-headers | awk '$1 == "dev" {print $1}')
if [[ -n "$cluster" ]]; then
    echo "Deleting remaining dev cluster..."
    k3d cluster delete dev
fi

echo "Lab teardown complete."
