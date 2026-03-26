#!/bin/bash

# ============================================================
# UDIA — Google Cloud Cleanup Script
# ============================================================

REGION="asia-south1"

echo "🗑️ Starting Full Cleanup for UDIA..."

# 1. Delete Cloud Run Services
echo "🔌 Deleting Cloud Run services..."
gcloud run services delete udia-agent --region $REGION --quiet
gcloud run services delete udia-mcp-server --region $REGION --quiet

# 2. Delete Artifacts (Container Images)
echo "📦 Deleting Container Images from Artifact Registry..."
# Note: cloud-run-source-deploy is the default repo used by gcloud run deploy --source
gcloud artifacts repositories delete cloud-run-source-deploy --location $REGION --quiet

echo "------------------------------------------------------------"
echo "✅ Cleanup Complete! All cloud resources have been removed."
echo "------------------------------------------------------------"
