#!/bin/bash
# Script to keep backend port-forward alive
# Usage: ./keep_port_forward.sh
# This will keep port-forwarding the backend service to localhost:8080
# If the connection drops, it will automatically restart

PORT=8080
SERVICE="backend"
NAMESPACE="default"

echo "Starting port-forward monitor for $SERVICE:$PORT in namespace $NAMESPACE"
echo "Press Ctrl+C to stop"

while true; do
    echo "$(date): Starting port-forward for $SERVICE..."
    kubectl port-forward svc/$SERVICE $PORT:$PORT -n $NAMESPACE 2>&1 | tee -a /tmp/backend-port-forward.log
    EXIT_CODE=$?
    echo "$(date): Port-forward exited with code $EXIT_CODE, restarting in 2 seconds..."
    sleep 2
done

