# Terraform GKE Module

## Overview

Use the `google_container_cluster` and `google_container_node_pool` resources to provision a Google Kubernetes Engine cluster.

## Minimal GKE Cluster

```hcl
provider "google" {
  project = "my-project-id"
  region  = "us-central1"
}

resource "google_container_cluster" "primary" {
  name     = "my-gke-cluster"
  location = "us-central1-a"

  # Remove default node pool (we create our own)
  remove_default_node_pool = true

  initial_node_count = 1

  master_auth {
    client_certificate_config {
      issue_client_certificate = false
    }
  }
}

resource "google_container_node_pool" "primary" {
  name       = "primary-node-pool"
  location   = "us-central1-a"
  cluster    = google_container_cluster.primary.name
  node_count = 3

  node_config {
    machine_type = "e2-medium"
    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform"
    ]
    disk_size_gb = 100
    preemptible  = false
  }
}
```

## Private Cluster

```hcl
resource "google_container_cluster" "private" {
  name     = "private-cluster"
  location = "us-central1"

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block   = "10.0.0.0/28"
  }

  master_auth {
    client_certificate_config {
      issue_client_certificate = false
    }
  }
}
```

## Autoscoting Node Pool

```hcl
resource "google_container_node_pool" "autoscale" {
  name    = "autoscale-pool"
  cluster = google_container_cluster.primary.name
  location = "us-central1"

  autoscaling {
    min_node_count = 1
    max_node_count = 10
  }

  node_config {
    machine_type = "e2-medium"
  }
}
```

## Outputs

```hcl
output "cluster_name" {
  value = google_container_cluster.primary.name
}

output "cluster_endpoint" {
  value   = google_container_cluster.primary.endpoint
  sensitive = true
}

output "cluster_id" {
  value = google_container_cluster.primary.id
}
```

## Commands

```bash
# Initialize providers
terraform init

# Plan deployment
terraform plan -out=tfplan

# Apply
terraform apply tfplan

# Destroy
terraform destroy

# Get credentials for kubectl
gcloud container clusters get-credentials my-gke-cluster \
  --region=us-central1-a
```

## Key Settings

| Field | Default | Description |
|-------|---------|-------------|
| `remove_default_node_pool` | false | Remove default pool when custom pool is defined |
| `initial_node_count` | 1 | Nodes in default pool (used if not removed) |
| `preemptible` | false | Use preemptible VMs for node pool |
| `autoscaling.min_node_count` | 1 | Minimum nodes for autoscaling pool |
| `autoscaling.max_node_count` | 10 | Maximum nodes for autoscaling pool |
