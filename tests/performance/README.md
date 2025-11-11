# Performance Testing

## Port Forwarding Setup

**Important**: `kubectl port-forward` has limitations with concurrent connections. For load testing, you need to keep the port-forward running.

### Option 1: Run in Background (Recommended)
```bash
# Start port-forward in background
nohup bash keep_port_forward.sh > /tmp/keep-port-forward.log 2>&1 &

# Verify it's working
curl http://localhost:8080/health

# Run load test
source venv/bin/activate
locust -f test_load.py --host http://localhost:8080 --users 5 --spawn-rate 2 --run-time 30s --headless
```

### Option 2: Run in Separate Terminal
```bash
# Terminal 1: Keep port-forward running
bash keep_port_forward.sh

# Terminal 2: Run load test
cd tests/performance
source venv/bin/activate
locust -f test_load.py --host http://localhost:8080 --users 5 --spawn-rate 2 --run-time 30s --headless
```

### Option 3: Manual Port Forward
```bash
# Start port-forward manually
kubectl port-forward svc/backend 8080:8080 -n default

# In another terminal, run tests
cd tests/performance
source venv/bin/activate
locust -f test_load.py --host http://localhost:8080 --users 3 --spawn-rate 1 --run-time 20s --headless
```

## Notes

- **Concurrency Limitation**: `kubectl port-forward` doesn't handle high concurrency well. If you see connection errors, reduce `--users` and `--spawn-rate`.
- **Port Forward Crashes**: If port-forward crashes under load, the `keep_port_forward.sh` script will automatically restart it.
- **Check Logs**: Monitor `/tmp/backend-port-forward.log` or `/tmp/keep-port-forward.log` for port-forward issues.

## Verifying Metrics in Grafana

After running load tests:
1. Wait 30-60 seconds for Prometheus to scrape metrics
2. Refresh Grafana dashboard: http://localhost:3000
3. Navigate to "MLOps: Triton & Backend v2" dashboard
4. Check panels for updated metrics

