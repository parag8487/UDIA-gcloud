# UDIA Cloud — Deployment & Configuration Guide

## Configuration Summary
Unlike the local version, **UDIA Cloud does not rely on a `.env` file**. Environment variables are set directly in the Google Cloud Console or via the `gcloud` CLI.

### From .env to Cloud ENV
When moving from local to cloud, your `.env` variables must be set as Cloud Environment Variables:

| .env Variable | Cloud Environment Variable | Service |
| :--- | :--- | :--- |
| `GOOGLE_MAPS_API_KEY` | `GOOGLE_MAPS_API_KEY` | MCP Server |
| `MCP_SERVER_URL` | `MCP_SERVER_URL` | Agent |
| `PORT` | *(Managed by Google Cloud)* | Both |

## Deployment Guide (Production Standard)

### Primary Method: `README.md` & `deployment/cloud-deploy.sh`
For the most up-to-date, secure, and production-grade deployment steps (including **Secret Manager** setup), please refer to the [Main README](../README.md).

### Quick Deployment Summary
1. **Set Key**: `export GOOGLE_MAPS_API_KEY="..."` (Must be done first).
2. **Run Orchestrator**: `bash deployment/cloud-deploy.sh`.

---

## Infrastructure Roles
Cloud Run services require standard execution roles. Managed entirely by the deployment script.
