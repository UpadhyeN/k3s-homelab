#!/usr/bin/env bash
set -euo pipefail

deploy_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cluster_status=$(k3d cluster list --no-headers | awk '$1 == "dev" {
    split($2, servers, "/")
    split($3, agents, "/")
    print (servers[1] > 0 && servers[1] == servers[2] && agents[1] == agents[2]) ? "running" : "stopped"
}')

if [[ -z "$cluster_status" ]]; then
    echo "Creating dev cluster with Terraform..."
    terraform -chdir="$deploy_dir/terraform" init
    terraform -chdir="$deploy_dir/terraform" apply -auto-approve
elif [[ "$cluster_status" == "stopped" ]]; then
    echo "Starting existing dev cluster..."
    k3d cluster start dev --wait --timeout 120s
else
    echo "Dev cluster is already running."
fi

k3d kubeconfig merge dev --kubeconfig-merge-default --kubeconfig-switch-context=false
kubectl --context k3d-dev wait --for=condition=Ready nodes --all --timeout=120s
kubectl --context k3d-dev apply -f "$deploy_dir/k8s/namespaces.yaml"
kubectl --context k3d-dev -n edge apply -f "$deploy_dir/k8s/uav-sim-deploy.yaml"
kubectl --context k3d-dev -n edge rollout status deployment/uav-simulator --timeout=120s
kubectl --context k3d-dev -n edge get pods -l app=uav-simulator
