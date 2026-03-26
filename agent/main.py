import os
import httpx
import traceback
from dotenv import load_dotenv

# UDIA Cloud Hardening: Aggressive .env discovery
# Common locations during development
possible_paths = [
    ".env", 
    os.path.join("..", ".env"), 
    os.path.join("..", "..", ".env"),
    os.path.join("..", "..", "udia-local", "udia", ".env")
]
found_p = None
for p in possible_paths:
    if os.path.exists(p):
        load_dotenv(p, override=True) # Explicitly override to ensure latest key
        found_p = os.path.abspath(p)
        break

print(f"--- AGENT BOOT: Env loaded from {found_p if found_p else 'System Env'} ---")
maps_key_check = os.getenv("GOOGLE_MAPS_API_KEY", "")
if not maps_key_check:
    print("--- CRITICAL WARNING: GOOGLE_MAPS_API_KEY IS EMPTY IN BACKEND! ---")
else:
    print(f"--- SUCCESS: GOOGLE_MAPS_API_KEY found (starts with {maps_key_check[:8]}...) ---")

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Optional

# Environment variables are managed by Google Cloud Run.
app = FastAPI(
    title="UDIA Agent",
    description="Emergency dispatch intelligence agent (Production)",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Config
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "").rstrip("/")

@app.get("/config.js")
async def get_config():
    """Serves dynamic configuration to the frontend."""
    maps_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
    content = f"window.GOOGLE_MAPS_API_KEY = '{maps_key}';"
    return Response(content=content, media_type="application/javascript")

@app.get("/debug-env")
async def debug_env():
    """Diagnostic endpoint to verify environment loading."""
    maps_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
    gemini_key = os.getenv("GOOGLE_API_KEY", "")
    
    status = {
        "mcp_url": MCP_SERVER_URL,
        "google_maps_key_present": len(maps_key) > 0,
        "google_maps_key_hint": f"{maps_key[:4]}...{maps_key[-4:]}" if len(maps_key) > 8 else "N/A",
        "gemini_key_present": len(gemini_key) > 0,
        "gemini_key_hint": f"{gemini_key[:4]}...{gemini_key[-4:]}" if len(gemini_key) > 8 else "N/A",
        "cwd": os.getcwd()
    }
    return status

@app.get("/health")
async def health():
    return {"status": "ok", "service": "UDIA-Agent", "version": "1.0.0"}

# Fail-safe routes for localized Leaflet assets
@app.get("/leaflet.js")
async def get_leaflet_js():
    return FileResponse(os.path.join(frontend_dir, "leaflet.js"))

@app.get("/leaflet.css")
async def get_leaflet_css():
    return FileResponse(os.path.join(frontend_dir, "leaflet.css"))

@app.get("/Leaflet.GoogleMutant.js")
async def get_mutant_js():
    return FileResponse(os.path.join(frontend_dir, "Leaflet.GoogleMutant.js"))

@app.get("/traffic-status")
async def traffic_status_proxy():
    if not MCP_SERVER_URL or "udia-agent" in MCP_SERVER_URL:
        return {"error": "MCP URL misconfigured (recursive or empty)", "traffic_level": "UNKNOWN"}
    
    async with httpx.AsyncClient() as client:
        try:
            target = f"{MCP_SERVER_URL}/traffic-status"
            print(f"--- PROXY: Fetching traffic from {target} ---")
            resp = await client.get(target, timeout=10.0)
            return resp.json()
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/fleet-status")
async def fleet_status_proxy():
    if not MCP_SERVER_URL or "udia-agent" in MCP_SERVER_URL:
        return {"error": "MCP URL misconfigured (recursive or empty)", "ambulances": []}

    async with httpx.AsyncClient() as client:
        try:
            target = f"{MCP_SERVER_URL}/fleet-status"
            print(f"--- PROXY: Fetching fleet from {target} ---")
            resp = await client.get(target, timeout=10.0)
            return resp.json()
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": str(e)})

from intelligence import intelligence

@app.post("/emergency")
async def handle_emergency(request: Request):
    """
    🚨 Production AI Agent Endpoint
    Receives an emergency request, orchestrates tools via MCP, and synthesizes a response.
    """
    try:
        req_data = await request.json()
        latitude = req_data.get("latitude")
        longitude = req_data.get("longitude")
        emergency_type = req_data.get("emergency_type", "general")
        severity = req_data.get("severity", 5)
        
        if not latitude or not longitude:
            raise HTTPException(status_code=400, detail="Latitude and Longitude are required")
            
        print(f"--- AGENT: Processing emergency via Gemini 2.5 Flash ---")
        result = await intelligence.process_emergency(
            latitude=latitude,
            longitude=longitude,
            emergency_type=emergency_type,
            severity=severity
        )
        
        return JSONResponse(status_code=200, content=result)
    except Exception as e:
        print(f"--- AGENT EXCEPTION: {str(e)} ---")
        return JSONResponse(status_code=500, content={"error": str(e), "traceback": traceback.format_exc()})

# Serve the static Map frontend
frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    # Cloud Run uses PORT env var
    port = int(os.getenv("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
