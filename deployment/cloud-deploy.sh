#!/bin/bash

# ============================================================
# UDIA — Google Cloud Production Deployment Script (Enhanced)
# ============================================================

set -e # Exit on any error

# Step 1: Project Configuration
PROJECT_ID=$(gcloud config get-value project)
REGION="asia-south1"

if [ -z "$PROJECT_ID" ]; then
  echo "❌ Error: Google Cloud project not detected."
  echo "Run: gcloud config set project [YOUR_PROJECT_ID]"
  exit 1
fi

echo "🚀 Target Project: $PROJECT_ID"
echo "🛠️ Starting Production Deployment..."

# Step 2: Enable APIs
echo "🔑 Enabling Cloud Run & Registry APIs..."
gcloud services enable run.googleapis.com artifactregistry.googleapis.com || { echo "❌ API Enablement Failed. Check your permissions."; exit 1; }

# Step 3: Deploy MCP Server
echo "📡 Phase 1: Deploying MCP Server..."

# Keys from environment
MAPS_KEY=${GOOGLE_MAPS_API_KEY:-""}
GENAI_KEY=${GOOGLE_API_KEY:-""}

if [ -z "$MAPS_KEY" ]; then
    echo "⚠️ Warning: GOOGLE_MAPS_API_KEY not set in shell."
fi

# Deploy MCP Server
gcloud run deploy udia-mcp-server \
  --source mcp_server \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_MAPS_API_KEY="$MAPS_KEY" \
  --quiet

# Capture MCP URL
MCP_URL=$(gcloud run services describe udia-mcp-server --region $REGION --format='value(status.url)')
echo "✅ MCP Server live at: $MCP_URL"

# Step 4: Deploy Agent (ADK Native)
echo "🤖 Phase 2: Deploying UDIA Agent & Dashboard..."

if [ -z "$GENAI_KEY" ]; then
    echo "⚠️ Warning: GOOGLE_API_KEY (Gemini) not set in shell."
fi

# Deploy Agent
gcloud run deploy udia-agent \
  --source agent \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars MCP_SERVER_URL="$MCP_URL",GOOGLE_API_KEY="$GENAI_KEY",GOOGLE_MAPS_API_KEY="$MAPS_KEY" \
  --quiet

# Get final Agent URL
AGENT_URL=$(gcloud run services describe udia-agent --region $REGION --format='value(status.url)')

echo "============================================================"
echo "🎉 SUCCESS: UDIA Production Cluster Deployed!"
echo "📡 MCP Intelligence: $MCP_URL"
echo "🚑 Patient Dashboard: $AGENT_URL"
echo "============================================================"
echo "💡 To test: Click the URL above and describe an emergency."
