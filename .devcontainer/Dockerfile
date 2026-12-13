FROM golang:1.27.4 AS go-toolchain

FROM mcr.microsoft.com/devcontainers/base:debian

USER root

# Basic dependencies
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    git \
    unzip \
    jq \
    python3 \
    python3-pip \
    python3-venv \
    pipx \
    ca-certificates \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

# Terraform official repository
RUN wget -O- https://apt.releases.hashicorp.com/gpg \
    | gpg --dearmor \
    > /usr/share/keyrings/hashicorp-archive-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(. /etc/os-release && echo $VERSION_CODENAME) main" \
    > /etc/apt/sources.list.d/hashicorp.list \
    && apt-get update \
    && apt-get install -y terraform \
    && rm -rf /var/lib/apt/lists/*

# kubectl
RUN curl -fsSL \
    "https://dl.k8s.io/release/$(curl -fsSL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" \
    -o /usr/local/bin/kubectl \
    && chmod +x /usr/local/bin/kubectl

# k3d
RUN curl -fsSL https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh \
    | bash

# Helm
RUN curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 \
    | bash

# Ansible in an isolated Python environment
RUN pipx install ansible

# Go is copied from the official image for the container's target architecture.
COPY --from=go-toolchain /usr/local/go /usr/local/go
ENV PATH="/usr/local/go/bin:${PATH}"

USER vscode

RUN mkdir -p \
    /home/vscode/.kube \
    /home/vscode/.terraform.d/plugin-cache \
    && go version
