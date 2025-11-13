.PHONY: help check-dashboards port-forward-all stop-port-forward port-forward-grafana port-forward-mlflow port-forward-airflow port-forward-evidently port-forward-prometheus port-forward-backend port-forward-ml-service

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

help: ## Show this help message
	@echo "MLOps Dashboard Management"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  ${GREEN}%-25s${NC} %s\n", $$1, $$2}'

check-dashboards: ## Check if all dashboard services are available
	@echo "${YELLOW}Checking dashboard availability...${NC}"
	@echo ""
	@echo "${GREEN}1. Checking Grafana (monitoring namespace)...${NC}"
	@kubectl get pods -n monitoring -l app.kubernetes.io/name=grafana 2>/dev/null | grep -q "Running" && \
		echo "  ✅ Grafana is running" || echo "  ❌ Grafana is NOT running"
	@echo ""
	@echo "${GREEN}2. Checking MLFlow...${NC}"
	@kubectl get pods -l app.kubernetes.io/name=mlflow 2>/dev/null | grep -q "Running" && \
		echo "  ✅ MLFlow is running" || echo "  ❌ MLFlow is NOT running"
	@echo ""
	@echo "${GREEN}3. Checking Airflow Webserver...${NC}"
	@kubectl get pods -l app.kubernetes.io/name=airflow,app.kubernetes.io/component=webserver 2>/dev/null | grep -q "Running" && \
		echo "  ✅ Airflow is running" || echo "  ❌ Airflow is NOT running"
	@echo ""
	@echo "${GREEN}4. Checking Evidently UI...${NC}"
	@kubectl get pods -l app.kubernetes.io/name=evidently-ui 2>/dev/null | grep -q "Running" && \
		echo "  ✅ Evidently UI is running" || echo "  ❌ Evidently UI is NOT running"
	@echo ""
	@echo "${GREEN}5. Checking Prometheus (monitoring namespace)...${NC}"
	@kubectl get pods -n monitoring -l app.kubernetes.io/name=prometheus 2>/dev/null | grep -q "Running" && \
		echo "  ✅ Prometheus is running" || echo "  ❌ Prometheus is NOT running"
	@echo ""
	@echo "${GREEN}6. Checking Backend (YOLOv8)...${NC}"
	@kubectl get pods -l app.kubernetes.io/name=backend 2>/dev/null | grep -q "Running" && \
		echo "  ✅ Backend is running" || echo "  ❌ Backend is NOT running"
	@echo ""
	@echo "${GREEN}7. Checking ML Service (Iris)...${NC}"
	@kubectl get pods -l app.kubernetes.io/name=ml-service 2>/dev/null | grep -q "Running" && \
		echo "  ✅ ML Service is running" || echo "  ❌ ML Service is NOT running"
	@echo ""

port-forward-all: check-dashboards ## Port-forward all dashboards (runs in background)
	@echo "${YELLOW}Starting port-forwarding for all dashboards...${NC}"
	@echo ""
	@# Create PID directory if it doesn't exist
	@mkdir -p .pids
	@# Kill existing port-forwards
	@-pkill -f "kubectl port-forward" 2>/dev/null || true
	@sleep 1
	@# Grafana (3000)
	@echo "${GREEN}Starting Grafana on http://localhost:3000${NC}"
	@kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80 > /dev/null 2>&1 & echo $$! > .pids/grafana.pid
	@sleep 1
	@# MLFlow (5000)
	@echo "${GREEN}Starting MLFlow on http://localhost:5000${NC}"
	@kubectl port-forward svc/mlflow 5000:5000 > /dev/null 2>&1 & echo $$! > .pids/mlflow.pid
	@sleep 1
	@# Airflow (8081)
	@echo "${GREEN}Starting Airflow on http://localhost:8081${NC}"
	@kubectl port-forward svc/airflow-webserver 8081:8080 > /dev/null 2>&1 & echo $$! > .pids/airflow.pid
	@sleep 1
	@# Evidently (8001)
	@echo "${GREEN}Starting Evidently UI on http://localhost:8001${NC}"
	@kubectl port-forward svc/evidently-ui 8001:8000 > /dev/null 2>&1 & echo $$! > .pids/evidently.pid
	@sleep 1
	@# Prometheus (9090)
	@echo "${GREEN}Starting Prometheus on http://localhost:9090${NC}"
	@kubectl port-forward -n monitoring svc/monitoring-prometheus-kube-prometheus 9090:9090 > /dev/null 2>&1 & echo $$! > .pids/prometheus.pid
	@sleep 1
	@# Backend (8080)
	@echo "${GREEN}Starting Backend (YOLOv8) on http://localhost:8080${NC}"
	@kubectl port-forward svc/backend 8080:8080 > /dev/null 2>&1 & echo $$! > .pids/backend.pid
	@sleep 1
	@# ML Service (8082)
	@echo "${GREEN}Starting ML Service (Iris) on http://localhost:8082${NC}"
	@kubectl port-forward svc/ml-service 8082:8080 > /dev/null 2>&1 & echo $$! > .pids/ml-service.pid
	@sleep 2
	@echo ""
	@echo "${GREEN}✅ All port-forwards started!${NC}"
	@echo ""
	@echo "Access your dashboards:"
	@echo "  📊 Grafana:     http://localhost:3000  (admin / run: make get-grafana-password)"
	@echo "  🧪 MLFlow:      http://localhost:5000"
	@echo "  🔄 Airflow:     http://localhost:8081  (admin / admin)"
	@echo "  📈 Evidently:   http://localhost:8001"
	@echo "  🔍 Prometheus:  http://localhost:9090"
	@echo "  🖼️  Backend:    http://localhost:8080  (YOLOv8 API)"
	@echo "  🌸 ML Service:  http://localhost:8082  (Iris API)"
	@echo ""
	@echo "To stop all port-forwards: make stop-port-forward"

stop-port-forward: ## Stop all port-forwarding
	@echo "${YELLOW}Stopping all port-forwards...${NC}"
	@-pkill -f "kubectl port-forward" 2>/dev/null || true
	@-rm -rf .pids
	@echo "${GREEN}✅ All port-forwards stopped${NC}"

port-forward-grafana: ## Port-forward Grafana only
	@echo "${GREEN}Starting Grafana on http://localhost:3000${NC}"
	@kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80

port-forward-mlflow: ## Port-forward MLFlow only
	@echo "${GREEN}Starting MLFlow on http://localhost:5000${NC}"
	@kubectl port-forward svc/mlflow 5000:5000

port-forward-airflow: ## Port-forward Airflow only
	@echo "${GREEN}Starting Airflow on http://localhost:8081${NC}"
	@kubectl port-forward svc/airflow-webserver 8081:8080

port-forward-evidently: ## Port-forward Evidently UI only
	@echo "${GREEN}Starting Evidently UI on http://localhost:8001${NC}"
	@kubectl port-forward svc/evidently-ui 8001:8000

port-forward-prometheus: ## Port-forward Prometheus only
	@echo "${GREEN}Starting Prometheus on http://localhost:9090${NC}"
	@kubectl port-forward -n monitoring svc/monitoring-prometheus-kube-prometheus 9090:9090

port-forward-backend: ## Port-forward Backend (YOLOv8) only
	@echo "${GREEN}Starting Backend on http://localhost:8000${NC}"
	@kubectl port-forward svc/backend 8000:8000

port-forward-ml-service: ## Port-forward ML Service (Iris) only
	@echo "${GREEN}Starting ML Service on http://localhost:8082${NC}"
	@kubectl port-forward svc/ml-service 8082:8080

get-grafana-password: ## Get Grafana admin password
	@echo "${YELLOW}Grafana Admin Password:${NC}"
	@kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 --decode
	@echo ""

list-services: ## List all services with their ports
	@echo "${YELLOW}Available Services:${NC}"
	@echo ""
	@echo "${GREEN}Default namespace:${NC}"
	@kubectl get svc | grep -E "NAME|backend|ml-service|mlflow|airflow|evidently"
	@echo ""
	@echo "${GREEN}Monitoring namespace:${NC}"
	@kubectl get svc -n monitoring | grep -E "NAME|grafana|prometheus"

check-pods: ## Check status of all pods
	@echo "${YELLOW}Pod Status:${NC}"
	@echo ""
	@echo "${GREEN}Default namespace:${NC}"
	@kubectl get pods | grep -E "NAME|backend|ml-service|mlflow|airflow|evidently|kafka|event-consumer|triton"
	@echo ""
	@echo "${GREEN}Monitoring namespace:${NC}"
	@kubectl get pods -n monitoring | grep -E "NAME|grafana|prometheus"

logs-backend: ## Show Backend logs
	@kubectl logs -f $$(kubectl get pods -l app.kubernetes.io/name=backend -o jsonpath='{.items[0].metadata.name}')

logs-ml-service: ## Show ML Service logs
	@kubectl logs -f $$(kubectl get pods -l app.kubernetes.io/name=ml-service -o jsonpath='{.items[0].metadata.name}')

logs-airflow: ## Show Airflow webserver logs
	@kubectl logs -f $$(kubectl get pods -l app.kubernetes.io/name=airflow,app.kubernetes.io/component=webserver -o jsonpath='{.items[0].metadata.name}')

logs-event-consumer: ## Show Event Consumer logs
	@kubectl logs -f $$(kubectl get pods -l app.kubernetes.io/name=event-consumer -o jsonpath='{.items[0].metadata.name}')

test-backend: ## Test Backend (YOLOv8) health endpoint
	@echo "${YELLOW}Testing Backend health...${NC}"
	@curl -s http://localhost:8000/health | jq . || echo "${RED}Backend not accessible. Run 'make port-forward-backend' first${NC}"

test-ml-service: ## Test ML Service (Iris) health endpoint
	@echo "${YELLOW}Testing ML Service health...${NC}"
	@curl -s http://localhost:8082/health | jq . || echo "${RED}ML Service not accessible. Run 'make port-forward-ml-service' first${NC}"

test-prediction: ## Test ML Service prediction
	@echo "${YELLOW}Testing ML Service prediction...${NC}"
	@curl -X POST http://localhost:8082/predict \
		-H "Content-Type: application/json" \
		-d '{"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2}' | jq . || \
		echo "${RED}ML Service not accessible. Run 'make port-forward-ml-service' first${NC}"

dashboard-urls: ## Show all dashboard URLs (after port-forwarding)
	@echo "${GREEN}Dashboard URLs:${NC}"
	@echo ""
	@echo "📊 Grafana:     http://localhost:3000"
	@echo "🧪 MLFlow:      http://localhost:5000"
	@echo "🔄 Airflow:     http://localhost:8081"
	@echo "📈 Evidently:   http://localhost:8001"
	@echo "🔍 Prometheus:  http://localhost:9090"
	@echo "🖼️  Backend:     http://localhost:8000"
	@echo "🌸 ML Service:  http://localhost:8082"
	@echo ""
	@echo "${YELLOW}Credentials:${NC}"
	@echo "Grafana:   admin / (run: make get-grafana-password)"
	@echo "Airflow:   admin / admin"
	@echo "Others:    No authentication"

clean-pids: ## Clean up PID files
	@rm -rf .pids
	@echo "${GREEN}✅ PID files cleaned${NC}"

# Cluster Management and Fixes
fix-cluster: ## Interactive fix for cluster resource issues
	@./scripts/fix-cluster-resources.sh

fix-mlflow: ## Quick fix for MLFlow psycopg2 issue
	@./scripts/quick-fix-mlflow.sh

reduce-resources: ## Reduce resource requests for all services
	@./scripts/reduce-resources.sh

check-resources: ## Check cluster resource usage
	@echo "${YELLOW}Node Resources:${NC}"
	@kubectl top nodes
	@echo ""
	@echo "${YELLOW}Pod Resources:${NC}"
	@kubectl top pods --all-namespaces | head -20
	@echo ""
	@echo "${YELLOW}Allocated Resources:${NC}"
	@kubectl describe node | grep -A 5 "Allocated resources:"
