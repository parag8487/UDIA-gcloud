import os
import json
import logging
import asyncio
from typing import Dict, Any

# Configure logging first
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import sys

# --- AGGRESSIVE ADK AUTO-DISCOVERY ---
_found_adk = False
try:
    # Most common export pattern for the new ADK
    import google.adk.agents as agents
    import google.adk.toolsets as toolsets
    import google.adk.toolsets.mcp as mcp_transport
    
    Agent = agents.Agent
    McpToolset = toolsets.McpToolset
    SseServerParams = mcp_transport.SseServerParams
    
    logger.info("✅ Google ADK successfully verified.")
    _found_adk = True
except ImportError as e:
    logger.warning(f"ADK Import Probe failed: {e}. Environment: {sys.path[:3]}")
    # Fallback placeholders
    class Agent: pass
    class McpToolset: pass
    class SseServerParams: pass

class UDIAIntelligence:
    """
    AI Agent that uses either Google ADK or raw Gemini SDK (fallback).
    """
    def __init__(self):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.mcp_server_url = os.getenv("MCP_SERVER_URL", "").rstrip("/")
        self.model_id = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        
        logger.info(f"UDIA Intelligence Initializing... Model: {self.model_id}")
        
        self.adk_ready = _found_adk
        self.init_error = None if _found_adk else "ADK Library missing from environment."
        
        if not _found_adk:
            logger.info("Switching to Direct Gemini Reasoning (ADK Failover).")

        self.agent = None
        # Initialize raw Gemini client for fallback and failover
        try:
            from google import genai
            self.genai_client = genai.Client(api_key=self.api_key)
            
            if self.adk_ready:
                # 1. Define the MCP Toolset
                self.mcp_toolset = McpToolset(
                    name="EmergencyToolbox",
                    connection_params=SseServerParams(url=f"{self.mcp_server_url}/sse")
                )

                # 2. Define the ADK Agent
                self.agent = Agent(
                    model=self.model_id,
                    instructions="""
                    You are the UDIA (Urban Dispatch Intelligence Agent).
                    - Use 'get_emergency_resources' to identify hospital and route data.
                    - Analyze road blocks (warnings) and traffic density provided in tools.
                    - Synthesize life-saving dispatch plans in concise Markdown.
                    - Mention any critical road closures or delays to the fleet in your summary.
                    """,
                    toolsets=[self.mcp_toolset]
                )
                logger.info("ADK Agent successfully initialized.")
        except Exception as e:
            self.init_error = f"System Error: {str(e)}"
            self.adk_ready = False
            logger.error(f"Initialization Failure: {e}")

    async def process_emergency(self, latitude: float, longitude: float, emergency_type: str, severity: int) -> Dict[str, Any]:
        """ Reasoning loop with resilient redundancy """
        
        # 1. Fetch structured data from MCP (Failover logic inside)
        structured_data = await self._get_structured_data(latitude, longitude, emergency_type, severity)
        
        # 2. Generate explanation (Reasoning)
        if self.adk_ready and self.agent:
            try:
                query = (
                    f"Act as the UDIA Tactical Dispatcher. Context: {json.dumps(structured_data)}. "
                    f"Process {emergency_type} at ({latitude}, {longitude}). "
                    "Use HTML tags (<b>, <br>) for formatting. "
                    "Structure: 1. Operational Summary, 2. Hospital Rationale (why chosen), 3. Logistics, 4. First-Aid."
                )
                response = await self.agent.run(query)
                explanation = response.text
            except Exception as e:
                logger.error(f"ADK Runtime Fail: {e}")
                explanation = await self._fallback_explanation(structured_data, emergency_type)
        else:
            explanation = await self._fallback_explanation(structured_data, emergency_type)

        # 3. Suppress library warnings if the system is operational
        dispatch_success = "best_hospital" in structured_data and structured_data["best_hospital"]
        error_display = self.init_error if not dispatch_success else None

        return {
            "agent_explanation": explanation,
            "model_used": self.model_id + (" (resilient)" if not self.adk_ready else ""),
            "best_hospital": structured_data.get("best_hospital", {}),
            "triage": structured_data.get("triage", {}),
            "first_aid": structured_data.get("first_aid", {}),
            "dispatch_info": structured_data.get("dispatch_info", {}),
            "traffic_level": structured_data.get("traffic_level", "NORMAL"),
            "system_status": structured_data.get("system_status", []),
            "error_detail": structured_data.get("error", error_display),
            **{k: v for k, v in structured_data.items() if k not in ["agent_explanation", "model_used", "system_status"]}
        }

    async def _fallback_explanation(self, data: Dict, etype: str) -> str:
        """ Simplified reasoning using raw Gemini when ADK is unavailable """
        if "error" in data and not data.get("best_hospital"):
            return f"❌ Resource Search Failure: {data['error']}"
            
        hosp = data.get('best_hospital', {})
        prompt = f"""
        Act as the UDIA Tactical Dispatcher. 
        Context: {json.dumps(data)}
        Emergency: {etype}
        
        Structure your response as professional HTML with these exact sections:
        
        <b>TACTICAL SUMMARY:</b>
        Summarize the resource allocation for this {etype} emergency.
        
        <b>HOSPITAL RATIONALE:</b>
        Explain exactly why {hosp.get('name')} was selected. (e.g., Shortest ETA of {hosp.get('eta_minutes')} min, load level of {hosp.get('hospital_load')}, or distance of {hosp.get('distance_km')} km).
        
        <b>LOGISTICS:</b>
        Mention {data.get('dispatch_info', {}).get('ambulance_assigned')} and traffic at {data.get('traffic_level')}.
        
        <b>VITAL FIRST-AID:</b>
        Provide one high-priority instruction.

        Output ONLY the HTML content. Use <b> for headings and <br> for spacing.
        """
        try:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(None, lambda: self.genai_client.models.generate_content(
                model=self.model_id, contents=prompt
            ))
            return response.text
        except Exception as e:
            return f"Patient dispatched to {data.get('best_hospital', {}).get('name', 'Nearest Center')}. (AI Summarizer Temporarily Offline: {str(e)})"

    async def _get_structured_data(self, lat, lng, etype, sev) -> Dict[str, Any]:
        """Fetch data from MCP with multi-layer retry (SSE -> Direct REST)."""
        # Layer 1: Attempt standard MCP (SSE)
        try:
            return await self._get_structured_data_sse(lat, lng, etype, sev)
        except Exception as e:
            logger.warning(f"MCP SSE Handshake Failed: {e}. Pivoting to Direct REST...")
            
        # Layer 2: Attempt Direct REST Call (Bypasses SSE header issues)
        try:
            return await self._get_structured_data_direct(lat, lng, etype, sev)
        except Exception as e:
            logger.error(f"MCP Infrastructure Unreachable: {e}")
            return {"error": "Emergency data cluster unreachable.", "system_status": ["Offline"]}

    async def _get_structured_data_sse(self, lat, lng, etype, sev) -> Dict[str, Any]:
        """Fetch raw JSON from MCP server via SSE."""
        from mcp.client.sse import sse_client
        from mcp.client.session import ClientSession
        
        async def _fetch():
            async with sse_client(f"{self.mcp_server_url}/sse") as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await session.call_tool("get_emergency_resources", {
                        "latitude": lat, "longitude": lng, "emergency_type": etype, "severity": sev
                    })

        result = await asyncio.wait_for(_fetch(), timeout=12.0)
        return json.loads(result.content[0].text)

    async def _get_structured_data_direct(self, lat, lng, etype, sev) -> Dict[str, Any]:
        """Direct HTTP fallback for MCP tools."""
        import httpx
        target = f"{self.mcp_server_url}/call/get_emergency_resources"
        async with httpx.AsyncClient() as client:
            resp = await client.post(target, json={
                "latitude": lat, "longitude": lng, "emergency_type": etype, "severity": sev
            }, timeout=10.0)
            if resp.status_code != 200:
                raise Exception(f"REST Status: {resp.status_code}")
            return resp.json()

# Singleton instance
intelligence = UDIAIntelligence()
