# CI/CD Pipeline Updates

## Summary

The GitHub Actions workflow has been updated to automatically build and deploy the new tabular ML pipeline components alongside the existing YOLOv8 computer vision pipeline.

## What Changed

### 1. New Docker Image Build

**Added**: ML Service Docker image build and push

```yaml
- name: Build and Push ML Service Docker Image
  run: |-
    export IMAGE_TAG=${{ github.sha }}
    export IMAGE_NAME="${{ secrets.GCP_REGION }}-docker.pkg.dev/${{ secrets.GCP_PROJECT_ID }}/${{ secrets.ARTIFACT_REGISTRY_REPO }}/ml-service:${IMAGE_TAG}"
    docker build -t $IMAGE_NAME ./ml-service
    docker push $IMAGE_NAME
```

### 2. New Service Deployments

**Added**: Three new Helm deployments

#### MLFlow (Experiment Tracking)
```yaml
helm upgrade --install mlflow ./infrastructure/kubernetes/mlflow \
    --set gcs.bucketName=${{ secrets.GCS_ML_DATA_BUCKET_NAME }}
```

#### Airflow (Workflow Orchestration)
```yaml
helm upgrade --install airflow ./infrastructure/kubernetes/airflow \
    --set gcs.bucketName=${{ secrets.GCS_ML_DATA_BUCKET_NAME }} \
    --set mlflow.trackingUri=http://mlflow:5000
```

#### ML Service (Iris Classification)
```yaml
helm upgrade --install ml-service ./infrastructure/kubernetes/ml-service \
    --set image.repository=${{ secrets.GCP_REGION }}-docker.pkg.dev/${{ secrets.GCP_PROJECT_ID }}/${{ secrets.ARTIFACT_REGISTRY_REPO }}/ml-service \
    --set image.tag=${{ github.sha }} \
    --set mlflow.trackingUri=http://mlflow:5000
```

### 3. New GitHub Secret

**Required**: `GCS_ML_DATA_BUCKET_NAME`

This secret specifies the GCS bucket for tabular ML data storage (separate from the YOLOv8 model bucket).

## Complete Deployment Flow

When you push to `main`, the workflow now:

### Build Phase
1. ✅ Build Backend Docker image (YOLOv8)
2. ✅ **NEW**: Build ML Service Docker image (Iris)
3. Push both images to Artifact Registry

### Deploy Phase
1. ✅ Deploy Triton Inference Server (YOLOv8)
2. ✅ Deploy Backend service (YOLOv8)
3. ✅ **NEW**: Deploy MLFlow server
4. ✅ **NEW**: Deploy Airflow (with DAGs)
5. ✅ **NEW**: Deploy ML Service
6. ✅ Deploy Evidently UI (shared)
7. ✅ Deploy Monitoring stack (Prometheus + Grafana)

## Services Deployed

### Computer Vision Pipeline
- **Triton**: ONNX inference server for YOLOv8
- **Backend**: FastAPI preprocessing/postprocessing

### Tabular ML Pipeline
- **MLFlow**: Experiment tracking with PostgreSQL + GCS
- **Airflow**: Data ingestion & retraining orchestration
- **ML Service**: FastAPI serving with model loading from MLFlow

### Shared Infrastructure
- **Evidently UI**: Drift monitoring for both pipelines
- **Monitoring**: Prometheus + Grafana for all services

## Resource Requirements

### Docker Images Built
1. `backend:${git-sha}` (~500 MB)
2. `ml-service:${git-sha}` (~600 MB)

### Pre-built Images Used
- `ghcr.io/mlflow/mlflow:v2.9.2` (MLFlow)
- `apache/airflow:2.8.0-python3.10` (Airflow)
- `postgres:15-alpine` (PostgreSQL for both)

### GCS Storage
- `${GCS_BUCKET_NAME}`: YOLOv8 models
- `${GCS_ML_DATA_BUCKET_NAME}`: Training data, artifacts, model versions

### Kubernetes Resources
- **Pods**: ~12-15 total (depending on replicas)
- **PVCs**: 3 (Airflow DAGs, MLFlow PostgreSQL, Airflow PostgreSQL)
- **Services**: 9 ClusterIP services

## Estimated Deployment Time

- **Docker Build**: 3-5 minutes (2 images in parallel)
- **Image Push**: 1-2 minutes
- **Helm Deployments**: 5-7 minutes
- **Total**: ~10-15 minutes

## Deployment Order

Services are deployed in this order to handle dependencies:

1. **Triton** (independent)
2. **Backend** (depends on Triton)
3. **MLFlow** (independent, but needed by others)
4. **Airflow** (depends on MLFlow URI)
5. **ML Service** (depends on MLFlow)
6. **Evidently UI** (independent)
7. **Monitoring** (independent, optional)

## Rollback Strategy

If deployment fails, services maintain their previous version (Helm's default behavior).

To manually rollback:

```bash
# Rollback ML Service
helm rollback ml-service

# Rollback to specific revision
helm rollback ml-service 2

# Check history
helm history ml-service
```

## Monitoring Deployment

### Check Workflow Status

```bash
# View workflow runs
gh run list

# View specific run
gh run view <run-id> --log

# Watch live
gh run watch
```

### Check Deployed Services

```bash
# List all releases
helm list --all-namespaces

# Check ML Service status
kubectl get pods -l app.kubernetes.io/name=ml-service
kubectl logs deployment/ml-service

# Check MLFlow status
kubectl get pods -l app.kubernetes.io/name=mlflow
kubectl logs deployment/mlflow

# Check Airflow status
kubectl get pods -l app.kubernetes.io/name=airflow
kubectl logs deployment/airflow-scheduler
kubectl logs deployment/airflow-webserver
```

## Troubleshooting

### Build Failures

**Issue**: Docker build fails
```
Error: failed to solve: failed to read dockerfile
```

**Solution**: Check Dockerfile syntax in `ml-service/Dockerfile`

### Push Failures

**Issue**: Cannot push to Artifact Registry
```
Error: denied: Permission denied
```

**Solution**: Verify `GCP_KEY_FILE` secret has `artifactregistry.admin` role

### Deployment Failures

**Issue**: Helm deployment fails
```
Error: UPGRADE FAILED: context deadline exceeded
```

**Solution**: 
- Check cluster has sufficient resources
- Verify GCS buckets exist
- Check service dependencies are ready

### MLFlow Connection Issues

**Issue**: ML Service can't connect to MLFlow
```
Error: Connection refused to mlflow:5000
```

**Solution**:
- Wait for MLFlow pod to be ready
- Check MLFlow service exists: `kubectl get svc mlflow`
- Verify PostgreSQL is running for MLFlow

### Airflow DAG Issues

**Issue**: DAGs not appearing in Airflow UI
```
No DAGs found
```

**Solution**:
- DAGs are stored in PVC, may need to copy manually first time
- Check Airflow scheduler logs
- Verify DAGs directory is mounted correctly

## Manual Intervention Points

Some tasks may require manual steps:

### First Time Setup

1. **Copy Airflow DAGs**: 
   ```bash
   kubectl cp infrastructure/kubernetes/airflow/dags/. \
     airflow-scheduler-xxx:/opt/airflow/dags/
   ```

2. **Set Evidently Reference Data**:
   ```bash
   curl -X POST http://localhost:8082/drift/reference
   ```

3. **Train Initial Model**:
   ```bash
   python ml-pipeline/training/train_model.py \
     --mlflow-uri http://localhost:5000 --promote
   ```

## Performance Optimization

### Parallel Builds

The workflow builds both Docker images in separate steps. For faster builds, you could parallelize using matrix strategy:

```yaml
strategy:
  matrix:
    service: [backend, ml-service]
```

### Caching

Consider adding Docker layer caching:

```yaml
- name: Set up Docker Buildx
  uses: docker/setup-buildx-action@v2

- name: Cache Docker layers
  uses: actions/cache@v3
  with:
    path: /tmp/.buildx-cache
    key: ${{ runner.os }}-buildx-${{ github.sha }}
```

## Security Considerations

1. **Image Scanning**: Consider adding Trivy or similar for vulnerability scanning
2. **Secret Rotation**: Rotate `GCP_KEY_FILE` regularly
3. **Workload Identity**: For production, use GKE Workload Identity instead of service account keys
4. **Network Policies**: Add Kubernetes NetworkPolicies to restrict inter-service communication
5. **Pod Security**: Enable Pod Security Standards

## Next Steps

1. Add integration tests that run after deployment
2. Implement blue-green or canary deployments
3. Add Slack/email notifications on deployment success/failure
4. Implement automated rollback on health check failures
5. Add performance benchmarks that run post-deployment

## References

- [GitHub Actions Workflow File](.github/workflows/main.yml)
- [GitHub Secrets Setup](.github/SETUP_SECRETS.md)
- [Main Documentation](../README.md)
- [ML Pipeline Documentation](../ml-pipeline/README.md)

