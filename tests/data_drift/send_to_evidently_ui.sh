#!/bin/bash
# Script to send Evidently workspace data to the Evidently UI pod

set -e

WORKSPACE_DIR="./evidently_workspace"
POD_NAME=$(kubectl get pods -l app.kubernetes.io/name=evidently-ui -o jsonpath='{.items[0].metadata.name}')

if [ -z "$POD_NAME" ]; then
    echo "Error: Evidently UI pod not found"
    exit 1
fi

echo "Found Evidently UI pod: $POD_NAME"
echo "Copying workspace to pod..."

# Create workspace directory in pod if it doesn't exist
kubectl exec $POD_NAME -- mkdir -p /workspace/projects

# Copy workspace directory
kubectl cp $WORKSPACE_DIR/projects $POD_NAME:/workspace/

echo "✅ Workspace copied successfully!"
echo ""
echo "The reports should now be visible in Evidently UI."
echo "Refresh your browser to see the new data."

