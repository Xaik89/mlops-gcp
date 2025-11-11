# Performance Testing

Load testing for the backend API using Locust.

## Setup

```bash
pip install -r requirements.txt
```

## Running Tests

### Option 1: Headless Mode

```bash
# Port forward backend
kubectl port-forward svc/backend 8000:8080

# Set test image (optional)
export TEST_IMAGE_PATH=/path/to/test.jpg

# Run test
locust -f test_load.py --host http://localhost:8000 \
    --users 5 --spawn-rate 2 --run-time 30s --headless
```

### Option 2: Web UI Mode

```bash
# Port forward backend
kubectl port-forward svc/backend 8000:8080

# Set test image (optional)
export TEST_IMAGE_PATH=/path/to/test.jpg

# Start Locust web UI
locust -f test_load.py --host http://localhost:8000

# Open http://localhost:8089 and configure test
```

### Background Port Forward (for stability)

```bash
# Keep port-forward running in background
nohup bash keep_port_forward.sh > /tmp/port-forward.log 2>&1 &

# Run tests
locust -f test_load.py --host http://localhost:8000 --users 10 --headless
```

## Configuration

- **Users**: Number of concurrent users
- **Spawn Rate**: Users spawned per second
- **Run Time**: Test duration (e.g., `30s`, `5m`)
- **TEST_IMAGE_PATH**: Path to test image (uses dummy if not set)

## Viewing Results

After running tests:
1. Wait 30-60s for Prometheus to scrape metrics
2. Open Grafana: `kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80`
3. View "MLOps: Triton & Backend" dashboard
4. Check request rate, latency, error rate

## Notes

- `kubectl port-forward` has concurrency limitations - keep users low (5-10)
- For higher load, use LoadBalancer service type or Ingress
- `keep_port_forward.sh` auto-restarts if connection drops
