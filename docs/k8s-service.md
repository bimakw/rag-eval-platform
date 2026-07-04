# Kubernetes Service and Ingress

## Service Types

Kubernetes Services expose Pods as a network service.

### ClusterIP (default)

Internal-only access within the cluster.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-service
spec:
  type: ClusterIP
  selector:
    app: nginx
  ports:
  - protocol: TCP
    port: 80
    targetPort: 80
```

### NodePort

Exposes on each Node's IP at a static port (30000-32767).

```yaml
spec:
  type: NodePort
  selector:
    app: nginx
  ports:
  - port: 80
    targetPort: 80
    nodePort: 30080
```

### LoadBalancer

Provisions an external load balancer (cloud provider).

```yaml
spec:
  type: LoadBalancer
  selector:
    app: nginx
  ports:
  - port: 80
    targetPort: 80
```

### Headless Service

No cluster IP; DNS returns Pod IPs directly.

```yaml
spec:
  clusterIP: None
  selector:
    app: nginx
```

## Ingress

Ingress manages external HTTP/HTTPS access to Services.

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: minimal-ingress
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  ingressClassName: nginx
  rules:
  - host: hello-world.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: hello-world
            port:
              number: 80
```

## Comparison

| Type | Scope | Use Case |
|------|-------|----------|
| ClusterIP | Internal | Internal microservice communication |
| NodePort | Cluster + Node IP | Dev/test, simple external access |
| LoadBalancer | External (cloud) | Production with cloud LB |
| Ingress | HTTP/HTTPS | URL-based routing, TLS termination |

## Commands

```bash
# Create service
kubectl apply -f service.yaml

# List services
kubectl get services

# Get service details
kubectl describe service my-service

# Delete service
kubectl delete service my-service
```
