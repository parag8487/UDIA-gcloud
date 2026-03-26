# 🚑 UDIA — Autonomous Urban Emergency Intelligence (Cloud)

Real-time AI emergency hospital routing and ambulance dispatch powered by MCP, Google Maps API, and Cloud Run.

> **Production Note**: This repository is strictly for Google Cloud Platform deployment. Configuration is handled via environment variables.

## 🛠️ Architecture

```
┌──────────────────────┐
│  Frontend (Web App)  │
│    Leaflet + HTML    │
└─────────┬────────────┘
         │
         │ REST API (HTTPS)
         │
┌────────┴─────────┐
│  UDIA Agent Layer  │
│   (Cloud Run)      │
└────────┬─────────┘
         │
┌────────┴────────────────────────────┐
│      MCP Server (Cloud Run)            │
├────────────────────┬───────────────────┤
│ Decision Agent     │ Traffic Agent     │
│ Ambulance Agent    │ Prediction Agent  │
│ Hospital Agent     │ Explainer         │
└────────────────────┴───────────────────┘
         │
┌────────┴─────────┐
│ Google Maps APIs │
└──────────────────┘
```

---

## 🚀 GCP Production Deployment

Follow these steps to deploy UDIA to Google Cloud.

### 1️⃣ Prerequisites
- Google Cloud Project ID with billing enabled.
- `gcloud` CLI installed and authenticated.
- Google Maps Platform API Key.

## 🚀 Fast Deployment (Zero Edits)

**IMPORTANT**: You must set your API key in your terminal session **BEFORE** running the deployment script.

```bash
# 1. Set your keys FIRST (this 'primes' the script)
export GOOGLE_MAPS_API_KEY="AIzaSyYourActualKeyHere"
export GOOGLE_API_KEY="your-gemini-api-key"

# 2. Run the orchestrator SECOND
bash deployment/cloud-deploy.sh
```

### What the script does:
- **Automatic Links**: Connects the Agent to the MCP Server.
- **Frontend Sync**: Automatically updates `frontend/app.js` with your live URL.
- **Zero Config**: Uses your terminal's API keys so you don't have to hardcode them.

---

## 🔐 Environment Variables

The system relies on the following environment-injected variables:

| Variable | Scope | Source |
|----------|-------|--------|
| `GOOGLE_MAPS_API_KEY` | MCP Server | Environment Variable |
| `GOOGLE_API_KEY` | Agent | Environment Variable (Gemini) |
| `MCP_SERVER_URL` | Agent | Dynamically injected during deployment |

---

## 🔧 Tech Stack
- **Compute**: Google Cloud Run (Serverless)
- **Security**: IAM Roles & Environment Variables
- **Framework**: FastAPI (Python 3.11)
- **AI Agent**: Google GenAI (ADK) + Gemini 2.5 Flash
- **MCP Server**: Model Context Protocol (FastMCP)
- **Geo**: Google Maps Platform (Places, Distance Matrix, Directions)

---

## 👥 Credits
**Built by**: Parag Mohare  
**License**: MIT  
**Project**: Urban Decision Intelligence Agent (Cloud Edition)  
