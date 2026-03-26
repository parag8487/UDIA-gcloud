
# ============================================================
# UDIA MCP Server (Standards-Compliant MCP)
# ============================================================
import os
import logging
import traceback
from dotenv import load_dotenv

# UDIA Cloud Hardening: Attempt to load .env for local testing
for p in [".env", os.path.join("..", ".env"), os.path.join("..", "..", ".env")]:
    if os.path.exists(p):
        load_dotenv(p)
        break

from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# MCP Imports
from mcp.server import FastMCP
from google_maps_client import GoogleMapsClient

# Import specialized agents for full logic
from agents.ambulance_agent import ambulance_agent
from agents.traffic_agent import traffic_agent
from agents.prediction_agent import prediction_agent

# Initialize Global Logic
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
gmaps_client = GoogleMapsClient()

# Create FastMCP instance
mcp = FastMCP("UDIA-MCP-Server")

@mcp.tool()
def get_emergency_resources(latitude: float, longitude: float, emergency_type: str = "general", severity: int = 5) -> Dict[str, Any]:
    """
    Retrieves the best hospitals, triage levels, ambulance dispatch, and navigation for an emergency location.
    """
    try:
        # 1. Get real-time traffic factor
        traffic_factor = traffic_agent.get_traffic_factor()
        traffic_level = traffic_agent.get_traffic_label(traffic_factor)

        # 2. Rank Hospitals
        hospitals = gmaps_client.rank_hospitals_comprehensive(
            origin_lat=latitude,
            origin_lng=longitude,
            emergency_type=emergency_type,
            severity=severity,
            traffic_factor=traffic_factor
        )
        
        # 3. Calculate Triage & First Aid (Available even if no hospital found)
        triage = gmaps_client.calculate_triage(emergency_type, severity)
        first_aid = gmaps_client.get_first_aid(emergency_type)

        if not hospitals:
            return {
                "error": "No hospitals found nearby",
                "triage": {
                    "level": triage["triage_level"],
                    "description": triage["description"]
                },
                "first_aid": first_aid,
                "traffic_level": traffic_level,
                "traffic_factor": round(traffic_factor, 2),
                "system_status": ["No hospitals found in search radius", "First aid protocols provided"]
            }
            
        best_hospital = hospitals[0]
        
        # 4. Dispatch nearest ambulance
        dispatch_info = ambulance_agent.dispatch(
            patient_lat=latitude,
            patient_lng=longitude,
            hospital_id=best_hospital["place_id"],
            hospital_name=best_hospital["name"],
            traffic_factor=traffic_factor
        )
        
        # 5. Get Directions/Polylines
        pat_to_hosp_directions = gmaps_client.get_directions(
            origin_lat=latitude,
            origin_lng=longitude,
            dest_lat=best_hospital["lat"],
            dest_lng=best_hospital["lng"]
        )
        
        # 5b. Get Ambulance Directions (Road-Snapped Approach)
        amb_to_pat_polyline = None
        if dispatch_info.get("ambulance_lat"):
            try:
                amb_directions = gmaps_client.get_directions(
                    origin_lat=dispatch_info["ambulance_lat"],
                    origin_lng=dispatch_info["ambulance_lng"],
                    dest_lat=latitude,
                    dest_lng=longitude
                )
                amb_to_pat_polyline = amb_directions.get("polyline")
            except Exception as e:
                logger.warning(f"Failed to fetch ambulance road path: {e}")

        # 6. Build navigation URL
        maps_url = (
            f"https://www.google.com/maps/dir/?api=1&"
            f"origin={latitude},{longitude}&"
            f"destination={best_hospital['lat']},{best_hospital['lng']}&"
            f"travelmode=driving"
        )
        
        return {
            "best_hospital": {
                "name": best_hospital["name"],
                "address": best_hospital["address"],
                "distance_km": best_hospital["distance_km"],
                "eta_minutes": best_hospital["eta_minutes"],
                "hospital_load": best_hospital["hospital_load"],
                "latitude": best_hospital["lat"],
                "longitude": best_hospital["lng"]
            },
            "triage": {
                "level": triage["triage_level"],
                "description": triage["description"]
            },
            "first_aid": first_aid,
            "dispatch_info": dispatch_info,
            "traffic_level": traffic_level,
            "traffic_factor": round(traffic_factor, 2),
            "route_polyline": pat_to_hosp_directions.get("polyline"),
            "ambulance_route_polyline": amb_to_pat_polyline,
            "maps_navigation_url": maps_url,
            "system_status": ["Real-time traffic analysis active", "Satellite resource monitoring online"],
            "decision_explanation": [f"Selected {best_hospital['name']} based on {best_hospital['eta_minutes']} min ETA."]
        }
    except Exception as e:
        logger.error(f"Tool Error: {str(e)}")
        return {"error": str(e), "trace": traceback.format_exc()}

# Export the FastAPI app for Uvicorn
app = mcp.sse_app()

from starlette.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from starlette.responses import JSONResponse
from starlette.routing import Route

async def traffic_status_endpoint(request):
    return JSONResponse(traffic_agent.get_full_status())

async def fleet_status_endpoint(request):
    fleet = ambulance_agent.get_fleet_status()
    available = len([a for a in fleet if a["status"] == "available"])
    return JSONResponse({
        "ambulances": fleet,
        "total_ambulances": len(fleet),
        "available_ambulances": available
    })

async def reset_fleet_endpoint(request):
    ambulance_agent.reset()
    return JSONResponse({"status": "success", "message": "Fleet reset."})

async def root_endpoint(request):
    return JSONResponse({
        "status": "online",
        "service": "UDIA MCP Resource Server", 
        "endpoints": ["/sse", "/traffic-status", "/fleet-status"],
        "message": "Model Context Protocol (MCP) active."
    })

async def get_emergency_resources_endpoint(request: Request):
    try:
        body = await request.json()
        lat = float(body.get("latitude"))
        lng = float(body.get("longitude"))
        etype = body.get("emergency_type", "general")
        sev = int(body.get("severity", 5))
        
        result = get_emergency_resources(
            latitude=lat, 
            longitude=lng, 
            emergency_type=etype, 
            severity=sev
        )
        return JSONResponse(result)
    except Exception as e:
        return JSONResponse(status_code=400, content={"error": f"Invalid request: {str(e)}"})

# Add the routes to the Starlette app
app.routes.append(Route("/", root_endpoint))
app.routes.append(Route("/traffic-status", traffic_status_endpoint))
app.routes.append(Route("/fleet-status", fleet_status_endpoint))
app.routes.append(Route("/call/get_emergency_resources", get_emergency_resources_endpoint, methods=["POST"]))
app.routes.append(Route("/reset-fleet", reset_fleet_endpoint, methods=["POST"]))

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
