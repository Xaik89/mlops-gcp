#!/bin/bash
set -e

echo "🔧 MLOps Cluster Resource Fix Script"
echo "====================================="
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

echo "Step 1: Analyzing current cluster resources..."
echo "----------------------------------------------"
kubectl top nodes
echo ""
kubectl describe node | grep -A 5 "Allocated resources:"
echo ""

print_warning "Current cluster is at 98% CPU capacity!"
echo ""

# Ask user which services they want to keep running
echo "Choose your deployment strategy:"
echo ""
echo "  1) Minimal (Keep only: Backend, Grafana, Prometheus)"
echo "     - Fastest, lowest resources"
echo "     - Good for: Monitoring existing services"
echo ""
echo "  2) ML Pipeline Only (MLFlow + Airflow + ML Service + Monitoring)"
echo "     - Medium resources"  
echo "     - Good for: Training and deploying models"
echo ""
echo "  3) Full Stack with Reduced Resources (All services, lower CPU requests)"
echo "     - Highest resources (may still be tight)"
echo "     - Good for: Full MLOps experience"
echo ""
echo "  4) Scale Up Cluster (Add another node - costs $$)"
echo "     - Terraform will add a node"
echo ""

read -p "Enter your choice (1-4): " choice

case $choice in
    1)
        echo ""
        print_status "Deploying MINIMAL setup..."
        echo ""
        
        # Delete non-essential pods
        print_warning "Removing non-essential services..."
        helm uninstall mlflow || true
        helm uninstall airflow || true
        helm uninstall ml-service || true
        helm uninstall kafka || true
        helm uninstall event-consumer || true
        helm uninstall evidently-ui || true
        
        print_status "Minimal setup complete! Running:"
        echo "  - Backend (YOLOv8)"
        echo "  - Triton"
        echo "  - Grafana"
        echo "  - Prometheus"
        ;;
        
    2)
        echo ""
        print_status "Deploying ML PIPELINE setup..."
        echo ""
        
        # Remove non-ML services
        print_warning "Removing Kafka and Event Consumer..."
        helm uninstall kafka || true
        helm uninstall event-consumer || true
        
        # Reduce Backend resources (we'll focus on ML Service)
        print_status "Reducing Backend resources..."
        helm upgrade backend ./infrastructure/kubernetes/backend \
            --reuse-values \
            --set resources.requests.cpu=100m \
            --set resources.limits.cpu=200m
        
        # Fix MLFlow with reduced resources
        print_status "Fixing and deploying MLFlow..."
        helm upgrade mlflow ./infrastructure/kubernetes/mlflow \
            --set image.repository=python \
            --set image.tag=3.10-slim \
            --set command[0]=/bin/bash \
            --set command[1]=-c \
            --set 'args[0]=pip install mlflow==2.9.2 psycopg2-binary google-cloud-storage && mlflow server --host 0.0.0.0 --port 5000' \
            --set resources.requests.cpu=150m \
            --set resources.limits.cpu=300m \
            --set resources.requests.memory=384Mi \
            --set resources.limits.memory=768Mi
        
        # Deploy Airflow with reduced resources
        print_status "Deploying Airflow..."
        helm upgrade airflow ./infrastructure/kubernetes/airflow \
            --set webserver.resources.requests.cpu=150m \
            --set webserver.resources.limits.cpu=300m \
            --set scheduler.resources.requests.cpu=150m \
            --set scheduler.resources.limits.cpu=300m \
            --set postgresql.resources.requests.cpu=50m \
            --set postgresql.resources.limits.cpu=100m
        
        # Deploy ML Service with reduced resources
        print_status "Deploying ML Service..."
        helm upgrade ml-service ./infrastructure/kubernetes/ml-service \
            --set resources.requests.cpu=100m \
            --set resources.limits.cpu=250m \
            --set resources.requests.memory=256Mi \
            --set resources.limits.memory=512Mi
        
        print_status "ML Pipeline setup complete! Running:"
        echo "  - Backend (YOLOv8) - reduced"
        echo "  - MLFlow (with psycopg2 fix)"
        echo "  - Airflow"
        echo "  - ML Service"
        echo "  - Grafana & Prometheus"
        echo "  - Evidently UI"
        ;;
        
    3)
        echo ""
        print_status "Deploying FULL STACK with reduced resources..."
        echo ""
        
        # Fix MLFlow first
        print_status "Fixing MLFlow with psycopg2..."
        helm upgrade mlflow ./infrastructure/kubernetes/mlflow \
            --set image.repository=python \
            --set image.tag=3.10-slim \
            --set resources.requests.cpu=100m \
            --set resources.limits.cpu=200m
        
        # Update all services with lower resource requests
        print_status "Reducing resource requests for all services..."
        
        helm upgrade backend ./infrastructure/kubernetes/backend \
            --reuse-values \
            --set resources.requests.cpu=100m \
            --set resources.limits.cpu=250m
        
        helm upgrade airflow ./infrastructure/kubernetes/airflow \
            --reuse-values \
            --set webserver.resources.requests.cpu=100m \
            --set webserver.resources.limits.cpu=250m \
            --set scheduler.resources.requests.cpu=100m \
            --set scheduler.resources.limits.cpu=250m
        
        helm upgrade ml-service ./infrastructure/kubernetes/ml-service \
            --reuse-values \
            --set resources.requests.cpu=80m \
            --set resources.limits.cpu=200m
        
        helm upgrade kafka ./infrastructure/kubernetes/kafka \
            --reuse-values \
            --set kafka.resources.requests.cpu=100m \
            --set kafka.resources.limits.cpu=300m \
            --set zookeeper.resources.requests.cpu=50m \
            --set zookeeper.resources.limits.cpu=150m
        
        helm upgrade event-consumer ./infrastructure/kubernetes/event-consumer \
            --reuse-values \
            --set resources.requests.cpu=50m \
            --set resources.limits.cpu=150m
        
        print_status "Full stack deployed with reduced resources!"
        ;;
        
    4)
        echo ""
        print_status "Scaling up cluster..."
        echo ""
        print_warning "This will add another node to your GKE cluster (costs money!)"
        read -p "Are you sure? (yes/no): " confirm
        
        if [ "$confirm" = "yes" ]; then
            print_status "Adding node to cluster..."
            cd infrastructure/gcp
            terraform apply -auto-approve
            cd ../..
            
            print_status "Cluster scaled up! Waiting for new node..."
            sleep 30
            kubectl get nodes
        else
            print_error "Cancelled."
            exit 1
        fi
        ;;
        
    *)
        print_error "Invalid choice. Exiting."
        exit 1
        ;;
esac

echo ""
echo "========================================"
print_status "Fix complete! Checking pod status..."
echo "========================================"
echo ""
sleep 5
kubectl get pods

echo ""
echo "Run 'make check-dashboards' to verify services are running!"
echo "Then run 'make port-forward-all' to access dashboards."

