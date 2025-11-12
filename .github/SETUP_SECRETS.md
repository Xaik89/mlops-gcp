# GitHub Secrets Setup Guide

This guide helps you configure all required secrets for the CI/CD pipeline.

## Required Secrets

Go to your GitHub repository → Settings → Secrets and variables → Actions → New repository secret

### 1. GCP Project Configuration

```bash
# Secret: GCP_PROJECT_ID
# Value: Your GCP project ID
your-gcp-project-id

# Secret: GCP_REGION
# Value: GCP region (e.g., us-central1)
us-central1

# Secret: GCP_ZONE
# Value: GCP zone (e.g., us-central1-a)
us-central1-a
```

### 2. GKE Cluster

```bash
# Secret: GKE_CLUSTER_NAME
# Value: Your GKE cluster name
mlops-cluster
```

### 3. GCS Buckets

```bash
# Secret: GCS_BUCKET_NAME
# Value: Bucket for YOLOv8 models
your-project-yolo-models

# Secret: GCS_ML_DATA_BUCKET_NAME
# Value: Bucket for tabular ML data
your-project-ml-data
```

### 4. Artifact Registry

```bash
# Secret: ARTIFACT_REGISTRY_REPO
# Value: Artifact Registry repository name
mlops-e2e-repo

# Secret: BACKEND_IMAGE_NAME
# Value: Backend image name
backend
```

### 5. GCP Service Account Key

```bash
# Secret: GCP_KEY_FILE
# Value: Entire content of your service-account-key.json file

# To get the content:
cat service-account-key.json | pbcopy  # macOS
cat service-account-key.json | xclip -selection clipboard  # Linux
cat service-account-key.json  # Copy manually

# Paste the entire JSON content as the secret value
```

### 6. Email Notification Configuration (for Kafka Event Consumer)

```bash
# Secret: SMTP_USERNAME
# Value: Your Gmail address
your-email@gmail.com

# Secret: SMTP_PASSWORD
# Value: Gmail App Password (NOT your regular password)
# Generate at: https://myaccount.google.com/apppasswords
# Important: Use App Password, not your regular Gmail password
your-16-character-app-password

# Secret: EMAIL_TO
# Value: Recipient email for notifications
your-email@gmail.com

# Secret: EMAIL_FROM
# Value: Sender email (usually same as SMTP_USERNAME)
your-email@gmail.com
```

**Setting up Gmail App Password:**

1. Go to your Google Account → Security
2. Enable 2-Step Verification if not already enabled
3. Go to App Passwords: https://myaccount.google.com/apppasswords
4. Select "Mail" and "Other (Custom name)"
5. Enter "MLOps Notifications" as the name
6. Click "Generate"
7. Copy the 16-character password (no spaces)
8. Use this as `SMTP_PASSWORD` secret

**Note:** Without email configuration, the event consumer will still log events but won't send emails.

## Service Account Permissions

The service account used in `GCP_KEY_FILE` needs these roles:

- **Kubernetes Engine Admin** (`roles/container.admin`)
- **Storage Admin** (`roles/storage.admin`)
- **Artifact Registry Administrator** (`roles/artifactregistry.admin`)
- **Service Account User** (`roles/iam.serviceAccountUser`)

### Create Service Account with Required Roles

```bash
export PROJECT_ID="your-gcp-project-id"
export SA_NAME="github-actions-sa"

# Create service account
gcloud iam service-accounts create $SA_NAME \
    --display-name="GitHub Actions Service Account" \
    --project=$PROJECT_ID

# Add roles
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/container.admin"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/storage.admin"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/artifactregistry.admin"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/iam.serviceAccountUser"

# Create and download key
gcloud iam service-accounts keys create service-account-key.json \
    --iam-account="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

echo "✓ Service account created and key saved to service-account-key.json"
echo "Copy the content of this file to GCP_KEY_FILE secret in GitHub"
```

## Quick Setup Script

```bash
#!/bin/bash
# Save as scripts/setup-github-secrets.sh

echo "GitHub Secrets Configuration"
echo "=============================="
echo ""
echo "Copy these commands to set your secrets via GitHub CLI (gh):"
echo ""

# Source your env file
source env

echo "gh secret set GCP_PROJECT_ID --body \"$GCP_PROJECT_ID\""
echo "gh secret set GCP_REGION --body \"$GCP_REGION\""
echo "gh secret set GCP_ZONE --body \"$GCP_ZONE\""
echo "gh secret set GKE_CLUSTER_NAME --body \"$GKE_CLUSTER_NAME\""
echo "gh secret set GCS_BUCKET_NAME --body \"$GCS_BUCKET_NAME\""
echo "gh secret set GCS_ML_DATA_BUCKET_NAME --body \"$GCS_ML_DATA_BUCKET_NAME\""
echo "gh secret set ARTIFACT_REGISTRY_REPO --body \"$ARTIFACT_REGISTRY_REPO\""
echo "gh secret set BACKEND_IMAGE_NAME --body \"$BACKEND_IMAGE_NAME\""
echo "gh secret set GCP_KEY_FILE < service-account-key.json"
echo ""
echo "Note: Install GitHub CLI first: https://cli.github.com/"
```

## Verify Secrets

After adding all secrets, verify them:

```bash
# Using GitHub CLI
gh secret list

# Expected output:
# GCP_PROJECT_ID        Updated 2024-XX-XX
# GCP_REGION            Updated 2024-XX-XX
# GCP_ZONE              Updated 2024-XX-XX
# GKE_CLUSTER_NAME      Updated 2024-XX-XX
# GCS_BUCKET_NAME       Updated 2024-XX-XX
# GCS_ML_DATA_BUCKET_NAME Updated 2024-XX-XX
# ARTIFACT_REGISTRY_REPO Updated 2024-XX-XX
# BACKEND_IMAGE_NAME    Updated 2024-XX-XX
# GCP_KEY_FILE          Updated 2024-XX-XX
```

## What Gets Deployed

When you push to `main`, the GitHub Actions workflow will:

1. **Build Docker Images**
   - Backend (YOLOv8 service)
   - ML Service (Iris classification)

2. **Deploy to GKE**
   - Triton Inference Server
   - Backend service
   - MLFlow (experiment tracking)
   - Airflow (workflow orchestration)
   - ML Service (tabular ML)
   - Evidently UI (drift monitoring)
   - Monitoring (Prometheus + Grafana)

3. **Configure Networking**
   - Create necessary secrets (GCS credentials)
   - Set up persistent volumes
   - Configure service connections

## Troubleshooting

### Secret Not Found Error

If you get "secret not found" errors:
1. Verify secret names match exactly (case-sensitive)
2. Check you added them to "Repository secrets" not "Environment secrets"
3. Re-run the workflow after adding missing secrets

### Permission Denied Errors

If deployments fail with permission errors:
1. Verify service account has all required roles
2. Wait a few minutes after adding roles (IAM propagation)
3. Regenerate service account key if it's old

### Image Not Found Errors

If "image not found" errors occur:
1. Verify Artifact Registry repository exists
2. Check service account has `artifactregistry.admin` role
3. Ensure Docker authentication was successful

### Helm Chart Errors

If Helm deployments fail:
1. Check GCS bucket names are correct and buckets exist
2. Verify GKE cluster is accessible
3. Check cluster has sufficient resources (CPU, memory)

## Manual Deployment

If CI/CD fails, you can deploy manually:

```bash
# Authenticate
gcloud auth login
gcloud config set project $GCP_PROJECT_ID

# Get cluster credentials
gcloud container clusters get-credentials $GKE_CLUSTER_NAME \
    --zone=$GCP_ZONE

# Build and push images
docker build -t $GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/backend:latest ./backend
docker build -t $GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/ml-service:latest ./ml-service

docker push $GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/backend:latest
docker push $GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/ml-service:latest

# Deploy with Helm (see main README.md for complete commands)
```

## Security Best Practices

1. **Rotate Service Account Keys** regularly (every 90 days)
2. **Use Workload Identity** in production instead of service account keys
3. **Limit Permissions** - only grant necessary roles
4. **Never Commit Secrets** - they should only exist in GitHub Secrets
5. **Use Separate Environments** - different secrets for dev/staging/prod
6. **Audit Access** - regularly review who has access to secrets

## Additional Resources

- [GitHub Actions Secrets Documentation](https://docs.github.com/en/actions/security-guides/encrypted-secrets)
- [GCP Service Account Best Practices](https://cloud.google.com/iam/docs/best-practices-service-accounts)
- [Workload Identity for GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity)

