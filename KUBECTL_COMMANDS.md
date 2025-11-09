# kubectl Commands Reference for GKE

This guide provides essential `kubectl` commands to explore, understand, and manage your GKE (Google Kubernetes Engine) cluster.

## Prerequisites

Make sure you're connected to your cluster:
```bash
source env  # Load your environment variables
gcloud container clusters get-credentials $GKE_CLUSTER_NAME --zone=$GCP_ZONE --project=$GCP_PROJECT_ID
```

## 1. Cluster Information & Health

### Check Cluster Connection
```bash
# Verify you're connected to the correct cluster
kubectl cluster-info

# Get cluster version
kubectl version

# Check current context (which cluster you're connected to)
kubectl config current-context

# List all available contexts
kubectl config get-contexts
```

### Node Information
```bash
# List all nodes in the cluster
kubectl get nodes

# Get detailed information about nodes
kubectl get nodes -o wide

# Describe a specific node (see resources, conditions, events)
kubectl describe node <node-name>

# Example: Get node resource usage
kubectl top nodes
```

## 2. Understanding Namespaces

```bash
# List all namespaces
kubectl get namespaces
# Short form:
kubectl get ns

# Get pods in a specific namespace
kubectl get pods -n <namespace-name>

# Get all resources in a namespace
kubectl get all -n <namespace-name>

# Switch default namespace (for current context)
kubectl config set-context --current --namespace=<namespace-name>
```

## 3. Exploring Deployments & Pods

### Pods (Running Containers)
```bash
# List all pods in default namespace
kubectl get pods

# List pods in all namespaces
kubectl get pods --all-namespaces
# Short form:
kubectl get pods -A

# Get pods with more details
kubectl get pods -o wide

# Watch pods in real-time
kubectl get pods -w

# Describe a pod (detailed information)
kubectl describe pod <pod-name>

# Get pod logs
kubectl logs <pod-name>

# Follow logs (like tail -f)
kubectl logs -f <pod-name>

# Get logs from a specific container in a pod
kubectl logs <pod-name> -c <container-name>

# Execute a command in a running pod
kubectl exec -it <pod-name> -- /bin/bash
```

### Deployments (Manages Pods)
```bash
# List all deployments
kubectl get deployments
# Short form:
kubectl get deploy

# Describe a deployment
kubectl describe deployment <deployment-name>

# Get deployment status
kubectl rollout status deployment/<deployment-name>

# View deployment history
kubectl rollout history deployment/<deployment-name>

# Scale a deployment
kubectl scale deployment <deployment-name> --replicas=3
```

### Services (Network Access)
```bash
# List all services
kubectl get services
# Short form:
kubectl get svc

# Describe a service
kubectl describe service <service-name>

# Get service endpoints
kubectl get endpoints <service-name>
```

## 4. Viewing All Resources

```bash
# Get all resources in default namespace
kubectl get all

# Get all resources in a specific namespace
kubectl get all -n <namespace-name>

# List all resource types
kubectl api-resources

# Get resources of a specific type
kubectl get <resource-type>
# Examples:
kubectl get configmaps
kubectl get secrets
kubectl get persistentvolumes
kubectl get ingress
```

## 5. Understanding Resource Details

```bash
# Get resource in YAML format (useful for understanding configuration)
kubectl get <resource-type> <resource-name> -o yaml

# Get resource in JSON format
kubectl get <resource-type> <resource-name> -o json

# Pretty print JSON
kubectl get <resource-type> <resource-name> -o json | jq

# Get resource with custom columns
kubectl get pods -o custom-columns=NAME:.metadata.name,STATUS:.status.phase,NODE:.spec.nodeName
```

## 6. Debugging & Troubleshooting

```bash
# Check events (useful for debugging)
kubectl get events --sort-by='.lastTimestamp'

# Watch events in real-time
kubectl get events --watch

# Get events for a specific resource
kubectl describe <resource-type> <resource-name> | grep Events -A 10

# Check pod status and reasons
kubectl get pods -o wide
kubectl describe pod <pod-name>

# Check resource usage
kubectl top pods
kubectl top nodes

# Port forward to access a service locally
kubectl port-forward service/<service-name> <local-port>:<service-port>
# Example:
kubectl port-forward service/backend 8000:8080
```

## 7. Deploying Resources

### Apply YAML Files
```bash
# Apply a YAML file
kubectl apply -f <file.yaml>

# Apply all YAML files in a directory
kubectl apply -f <directory>/

# Dry run (see what would be created without applying)
kubectl apply -f <file.yaml> --dry-run=client

# Validate YAML before applying
kubectl apply -f <file.yaml> --validate=true
```

### Using Helm (Package Manager)
```bash
# List installed Helm releases
helm list

# List releases in all namespaces
helm list -A

# Get values for a release
helm get values <release-name>

# Upgrade a release
helm upgrade <release-name> <chart-path>

# Uninstall a release
helm uninstall <release-name>
```

## 8. GKE-Specific Commands

```bash
# Get GKE cluster information via gcloud
gcloud container clusters describe $GKE_CLUSTER_NAME --zone=$GCP_ZONE --project=$GCP_PROJECT_ID

# List all GKE clusters
gcloud container clusters list --project=$GCP_PROJECT_ID

# Get cluster credentials (refresh connection)
gcloud container clusters get-credentials $GKE_CLUSTER_NAME --zone=$GCP_ZONE --project=$GCP_PROJECT_ID

# View cluster logs
gcloud logging read "resource.type=gke_cluster" --limit 50 --project=$GCP_PROJECT_ID
```

## 9. Useful One-Liners

```bash
# Get all pod names
kubectl get pods -o name

# Delete all pods in a namespace (be careful!)
kubectl delete pods --all -n <namespace-name>

# Get all images used in cluster
kubectl get pods -A -o jsonpath='{range .items[*]}{.spec.containers[*].image}{"\n"}{end}' | sort | uniq

# Count pods by status
kubectl get pods -A -o jsonpath='{range .items[*]}{.status.phase}{"\n"}{end}' | sort | uniq -c

# Find pods on a specific node
kubectl get pods --all-namespaces -o wide --field-selector spec.nodeName=<node-name>
```

## 10. Common Workflows

### Check if Everything is Running
```bash
# Quick health check
kubectl get nodes
kubectl get pods -A
kubectl get svc -A
```

### Debug a Failing Pod
```bash
# 1. Check pod status
kubectl get pods

# 2. Describe the pod
kubectl describe pod <pod-name>

# 3. Check logs
kubectl logs <pod-name>

# 4. Check previous container logs (if pod restarted)
kubectl logs <pod-name> --previous

# 5. Execute into pod to debug
kubectl exec -it <pod-name> -- /bin/sh
```

### Deploy a New Application
```bash
# 1. Create namespace (if needed)
kubectl create namespace <namespace-name>

# 2. Apply your YAML files
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

# 3. Check deployment status
kubectl rollout status deployment/<deployment-name>

# 4. Verify pods are running
kubectl get pods -n <namespace-name>

# 5. Test the service
kubectl port-forward service/<service-name> <local-port>:<service-port>
```

## 11. Understanding GKE Architecture

### What is GKE?
- **GKE (Google Kubernetes Engine)** is Google's managed Kubernetes service
- It runs Kubernetes clusters on Google Cloud infrastructure
- You manage workloads (pods, services, deployments) while Google manages the control plane

### Key Concepts:
- **Nodes**: Virtual machines that run your containers (pods)
- **Pods**: Smallest deployable unit - contains one or more containers
- **Deployments**: Manages pods and ensures desired number are running
- **Services**: Provides stable network access to pods
- **Namespaces**: Logical separation of resources

### Your Current Setup:
```bash
# Check your cluster nodes
kubectl get nodes

# You should see your CPU node pool node(s)
# Example output:
# NAME                                                STATUS   ROLES    AGE   VERSION
# gke-mlops-e2e-cluster-cpu-node-pool-xxx-xxx   Ready    <none>   Xm   v1.33.5-gke.xxx
```

## Quick Start Commands for Your Project

```bash
# 1. Connect to cluster
source env
gcloud container clusters get-credentials $GKE_CLUSTER_NAME --zone=$GCP_ZONE --project=$GCP_PROJECT_ID

# 2. Check cluster status
kubectl get nodes
kubectl get pods -A

# 3. Check if Triton is deployed
kubectl get pods -l app.kubernetes.io/name=triton

# 4. Check if Backend is deployed
kubectl get pods -l app.kubernetes.io/name=backend

# 5. Check services
kubectl get svc

# 6. View logs
kubectl logs -l app.kubernetes.io/name=triton --tail=50
kubectl logs -l app.kubernetes.io/name=backend --tail=50
```

## Tips

1. **Use aliases** to save typing:
   ```bash
   alias k='kubectl'
   alias kgp='kubectl get pods'
   alias kgs='kubectl get services'
   ```

2. **Use `-o wide`** for more information:
   ```bash
   kubectl get pods -o wide
   ```

3. **Use `--watch` or `-w`** to monitor changes:
   ```bash
   kubectl get pods -w
   ```

4. **Use `kubectl explain`** to understand resource fields:
   ```bash
   kubectl explain pod.spec.containers
   ```

5. **Use `kubectl api-resources`** to discover available resources:
   ```bash
   kubectl api-resources | grep deployment
   ```

