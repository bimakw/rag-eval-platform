# Kubernetes Deployment

## Overview
A Kubernetes Deployment provides declarative updates for Pods and ReplicaSets.

## Example: Nginx Deployment with 3 Replicas

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-deployment
  labels:
    app: nginx
spec:
  replicas: 3
  selector:
    matchLabels:
      app: nginx
  template:
    metadata:
      labels:
        app: nginx
    spec:
      containers:
      - name: nginx
        image: nginx:1.25.4
        ports:
        - containerPort: 80
        resources:
          requests:
            memory: "64Mi"
            cpu: "250m"
          limits:
            memory: "128Mi"
            cpu: "500m"
        readinessProbe:
          httpGet:
            path: /
            port: 80
          initialDelaySeconds: 5
          periodSeconds: 10
```

## Key Fields

| Field | Description |
|-------|-------------|
| `replicas` | Number of desired Pod instances |
| `selector.matchLabels` | Pods managed by this Deployment |
| `strategy.type` | `RollingUpdate` (default) or `Recreate` |
| `minReadySeconds` | Minimum seconds before Pod is considered available |

## Rolling Update Strategy

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 1
    maxSurge: 1
```

## Commands

```bash
# Create deployment
kubectl apply -f deployment.yaml

# View status
kubectl get deployments

# Describe deployment
kubectl describe deployment nginx-deployment

# Scale to 5 replicas
kubectl scale deployment nginx-deployment --replicas=5

# Rollout history
kubectl rollout history deployment/nginx-deployment

# Rollback to previous version
kubectl rollout undo deployment/nginx-deployment
```
