# UDIA Cloud — Architecture & GCP Services

## Architecture Overview
In the cloud environment, UDIA is split into two microservices running on **Google Cloud Run**. This allows independent scaling of the MCP "Brain" and the "Agent" Proxy.

## Cloud Architecture Diagram
```mermaid
graph TD
    Client((Web Client)) --> LB[Cloud Run Load Balancer]
    LB --> AgentSvc[UDIA Agent Service]
    AgentSvc --> MCPSvc[UDIA MCP Server Service]
    
    MCPSvc --> GmapsAPI((Google Maps API))
    MCPSvc --> Log[Cloud Logging]
    
    subgraph Google Cloud Platform
        AgentSvc
        MCPSvc
    end
```

## GCP Services & Scalability
1. **Google Cloud Run**: Managed compute providing HTTPS endpoints with **Auto-Scaling** (scales to zero when idle, and up to 1000+ instances during peaks).
2. **Google Maps Platform**: Core intelligence source for routing and hospital discovery.
3. **Environment Logic**: Uses standard environment variables for API key injection.
4. **Cloud Logging**: All logs are streamed for real-time monitoring and debugging.
5. **Artifact Registry**: Stores container images for the services.

---

## Reliability & Performance
- **Cold Starts**: Cloud Run may experience a ~1-2s delay during initial spin-up after inactivity.
- **High Availability**: Traffic is automatically distributed across multiple instances and zones.
- **Global Reach**: Services can be deployed to any user-proximate region (e.g., `asia-south1`) to minimize latency.

## Data Flow
1. **Request**: The client sends an HTTPS request to the `udia-agent` Cloud Run URL.
2. **Orchestration**: `udia-agent` proxies the request to the dynamically injected `MCP_SERVER_URL`.
3. **Intelligence**: `udia-mcp-server` fetches the Maps Key from **Secret Manager** and processes the response.
4. **Scalability**: GCP manages all infrastructure scaling automatically based on request volume.
