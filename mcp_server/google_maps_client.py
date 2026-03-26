import os
import googlemaps
import logging
import time
from typing import List, Dict, Any, Optional

# Initialize logging
logger = logging.getLogger(__name__)


# ============================================================
# UDIA v4 Enhancement: Hospital Load Simulation
# ============================================================
HOSPITAL_LOAD_MAP = {
    # Mock hospital load data (LOW/MEDIUM/HIGH) - in production, fetch from real-time API
    "Jupiter Hospital": "MEDIUM",
    "Bethany Hospital": "LOW",
    "Hiranandani Hospital": "HIGH",
    "Fortis Hospital": "MEDIUM",
    "Cloudnine Hospital": "LOW",
    "Apex Hospital": "HIGH",
    "Currae Speciality Hospital": "MEDIUM",
    "Oscar Multispeciality Hospital": "LOW",
}

def get_hospital_load(hospital_name: str) -> str:
    """Return mock hospital load. Default to MEDIUM if unknown."""
    return HOSPITAL_LOAD_MAP.get(hospital_name, "MEDIUM")

def get_load_penalty(load: str) -> float:
    """Return penalty score for hospital load (higher load = higher penalty)."""
    return {"LOW": 0.0, "MEDIUM": 0.15, "HIGH": 0.35}.get(load, 0.15)

class GoogleMapsClient:
    def __init__(self):
        # Production logic: Use environment variable for API Key.
        api_key = os.getenv("GOOGLE_MAPS_API_KEY")
        
        if not api_key:
            raise ValueError("GOOGLE_MAPS_API_KEY environment variable not found")

        self.gmaps = googlemaps.Client(key=api_key)
    
    # ─── V2 base method (Enhanced with multi-stage search) ────────────────
    def find_nearby_hospitals(
        self, 
        latitude: float, 
        longitude: float, 
        radius: int = 5000,
        emergency_type: str = "general"
    ) -> List[Dict[str, Any]]:
        """Find nearby hospitals using Places API + Distance Matrix."""
        location = (latitude, longitude)
        
        # Multi-stage Search: Try specific keyword first, then broad type
        places_result = {"results": []}
        for current_radius in [radius, 10000, 25000]:
            logger.info(f"Searching for hospitals in {current_radius}m radius...")
            places_result = self.gmaps.places_nearby(
                location=location,
                radius=current_radius,
                keyword="hospital emergency"
            )
            if places_result.get("results"):
                break
            
            # Fallback to broader type search
            places_result = self.gmaps.places_nearby(
                location=location,
                radius=current_radius,
                type="hospital"
            )
            if places_result.get("results"):
                break
        
        hospitals = []
        for place in places_result.get("results", [])[:10]:
            hospital_location = place["geometry"]["location"]
            dest_lat = hospital_location["lat"]
            dest_lng = hospital_location["lng"]
            
            try:
                distance_result = self.gmaps.distance_matrix(
                    origins=[location],
                    destinations=[(dest_lat, dest_lng)],
                    mode="driving"
                )
                
                if (distance_result["rows"] and 
                    distance_result["rows"][0]["elements"] and
                    distance_result["rows"][0]["elements"][0]["status"] == "OK"):
                    element = distance_result["rows"][0]["elements"][0]
                    distance_km = element["distance"]["value"] / 1000
                    duration_min = element["duration"]["value"] / 60
                    
                    hospitals.append({
                        "name": place.get("name", "Unknown Hospital"),
                        "address": place.get("vicinity", "No address"),
                        "distance_km": round(distance_km, 2),
                        "eta_minutes": round(duration_min, 1),
                        "rating": place.get("rating", 0.0),
                        "place_id": place["place_id"],
                        "latitude": dest_lat,
                        "longitude": dest_lng,
                        "lat": dest_lat,
                        "lng": dest_lng,
                        "open_now": place.get("opening_hours", {}).get("open_now")
                    })
            except Exception as e:
                logger.error(f"Distance calculation error for {place.get('name')}: {e}")
        
        return sorted(hospitals, key=lambda x: x["distance_km"])
    
    # ─── V3 new methods ──────────────────────────────────────────────────
    def calculate_survival_window(self, emergency_type: str, severity: int = 5) -> Dict[str, Any]:
        """Calculate golden hour survival window based on emergency type."""
        windows = {
            "cardiac": {"seconds": 600, "label": "Cardiac Arrest", "critical": True},
            "trauma": {"seconds": 3600, "label": "Severe Trauma (Golden Hour)", "critical": True},
            "stroke": {"seconds": 4800, "label": "Stroke (80-min window)", "critical": True},
            "burns": {"seconds": 1800, "label": "Critical Burns", "critical": True},
            "poisoning": {"seconds": 3600, "label": "Poisoning/Overdose", "critical": True},
            "pediatric": {"seconds": 1200, "label": "Pediatric Emergency", "critical": True},
            "general": {"seconds": 7200, "label": "General Emergency", "critical": False}
        }
        
        window = windows.get(emergency_type, windows["general"])
        return {
            "emergency_type": emergency_type,
            "golden_window_seconds": window["seconds"],
            "label": window["label"],
            "description": f"Critical window: {window['seconds']//60} minutes",
            "time_critical": window["critical"]
        }
    
    def get_blood_type_intelligence(self, emergency_type: str) -> Dict[str, Any]:
        """Get blood type recommendations based on emergency."""
        blood_recommendations = {
            "cardiac": {
                "types": ["O-", "O+", "A-", "A+"],
                "universal": "O-",
                "urgency": "HIGH - may need transfusion",
                "notes": "Prepare for potential cardiac surgery"
            },
            "trauma": {
                "types": ["O-", "O+"],
                "universal": "O-",
                "urgency": "CRITICAL - blood loss likely",
                "notes": "Massive transfusion protocol may be needed"
            },
            "burns": {
                "types": ["O-", "AB+"],
                "universal": "O-",
                "urgency": "MODERATE - fluid replacement priority",
                "notes": "Plasma and fluids more critical initially"
            },
            "general": {
                "types": ["O-", "O+", "A+", "B+", "AB+"],
                "universal": "O-",
                "urgency": "LOW - standard prep",
                "notes": "Type and cross-match when possible"
            }
        }
        
        rec = blood_recommendations.get(emergency_type, blood_recommendations["general"])
        return {
            "recommended_blood_types": rec["types"],
            "universal_donor": rec["universal"],
            "urgency_level": rec["urgency"],
            "notes": rec["notes"]
        }
    
    def calculate_shock_risk(self, emergency_type: str, severity: int, eta_minutes: float) -> float:
        """Calculate probability of shock before hospital arrival (0-100%)."""
        base_risk = {
            "cardiac": 85.0,
            "trauma": 70.0,
            "stroke": 45.0,
            "burns": 60.0,
            "poisoning": 50.0,
            "pediatric": 65.0,
            "general": 20.0
        }
        
        risk = base_risk.get(emergency_type, 20.0)
        risk += (severity - 5) * 5
        risk += (eta_minutes - 10) * 2
        
        return min(max(risk, 0.0), 100.0)
    
    def calculate_confidence_score(self, hospitals_found: int, data_quality: str = "good") -> float:
        """AI confidence in recommendation (0-100%)."""
        base = 50.0
        if hospitals_found >= 5:
            base += 30.0
        elif hospitals_found >= 3:
            base += 20.0
        elif hospitals_found >= 1:
            base += 10.0
        
        if data_quality == "excellent":
            base += 20.0
        elif data_quality == "good":
            base += 10.0
        
        return min(base, 100.0)
    
    def get_directions(self, origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float) -> Dict[str, Any]:
        """Get turn-by-turn directions using Directions API with traffic intelligence."""
        origin = (origin_lat, origin_lng)
        destination = (dest_lat, dest_lng)
        
        directions_result = self.gmaps.directions(
            origin=origin,
            destination=destination,
            mode="driving",
            departure_time=int(time.time()),
            traffic_model="best_guess"
        )
        
        if not directions_result:
            return {"error": "No route found"}
        
        route = directions_result[0]
        leg = route["legs"][0]
        
        # Extract metadata (warnings/road blocks)
        warnings = route.get("warnings", [])
        
        steps = []
        for step in leg["steps"]:
            steps.append({
                "instruction": step["html_instructions"].replace("<b>", "").replace("</b>", ""),
                "distance": step["distance"]["text"],
                "duration": step["duration"]["text"],
                "traffic_condition": step.get("traffic_speed_category", "NORMAL")
            })
        
        return {
            "total_distance_km": leg["distance"]["value"] / 1000,
            "total_eta_minutes": leg["duration"]["value"] / 60,
            "steps": steps,
            "polyline": route["overview_polyline"]["points"],
            "warnings": warnings,
            "traffic_condition": leg.get("traffic_speed_category", "NORMAL")
        }
    
    def rank_hospitals_comprehensive(
        self, origin_lat: float, origin_lng: float, emergency_type: str, severity: int = 5, traffic_factor: float = 1.0
    ) -> List[Dict[str, Any]]:
        """Enhanced V4: Rank hospitals using distance, ETA, rating, specialization, traffic, and hospital load."""
        # LOCAL FIX: was calling self.find_hospitals_nearby (did not exist)
        hospitals = self.find_nearby_hospitals(origin_lat, origin_lng, emergency_type=emergency_type)
        if not hospitals:
            return []

        # Call Google Distance Matrix API
        origins = [(origin_lat, origin_lng)]
        destinations = [(h["lat"], h["lng"]) for h in hospitals]
        # LOCAL FIX: self.client was undefined — correct attribute is self.gmaps
        distance_result = self.gmaps.distance_matrix(origins, destinations, mode="driving")

        ranked_hospitals = []
        for idx, place in enumerate(hospitals):
            # Extract distance/duration
            if (
                distance_result["rows"]
                and distance_result["rows"][0]["elements"]
                and distance_result["rows"][0]["elements"][idx]["status"] == "OK"
            ):
                element = distance_result["rows"][0]["elements"][idx]
                distance_km = element["distance"]["value"] / 1000
                duration_min_raw = element["duration"]["value"] / 60
                # Apply traffic factor to duration
                duration_min = duration_min_raw * traffic_factor
            else:
                continue

            name = place.get("name", "Unknown Hospital")
            rating = place.get("rating", 0.0)
            hospital_load = get_hospital_load(name)
            load_penalty = get_load_penalty(hospital_load)

            # Enhance rating handling: treat 0.0 (unrated) as average 3.5 to prevent massive penalties
            effective_rating = 3.5 if rating == 0.0 else rating

            # Enhanced scoring formula (V4)
            # Lower score = better
            # Factors: heavily prioritize distance and ETA for emergencies
            distance_score = distance_km * 1.5
            eta_score = duration_min * 1.0
            rating_bonus = (5.0 - effective_rating) * 0.1  # Minimal impact, max 0.5 penalty for terrible ratings
            spec_bonus = -1.0 if self._check_specialization_match(place, emergency_type) else 0.0
            load_score = load_penalty * 2.0  # Increase impact of high hospital load

            final_score = distance_score + eta_score + rating_bonus + load_score + spec_bonus

            ranked_hospitals.append(
                {
                    "name": name,
                    "address": place.get("vicinity", "No address"),
                    "distance_km": round(distance_km, 2),
                    "eta_minutes": round(duration_min, 1),
                    "rating": rating,
                    "place_id": place["place_id"],
                    "latitude": place["lat"],
                    "longitude": place["lng"],
                    "lat": place["lat"],
                    "lng": place["lng"],
                    "phone": place.get("formatted_phone_number"),
                    "open_now": place.get("opening_hours", {}).get("open_now"),
                    "hospital_load": hospital_load,
                    "score": round(final_score, 2),
                }
            )

        return sorted(ranked_hospitals, key=lambda x: x["score"])

    # ─── LOCAL FIX: these two methods are called in mcp_server/main.py ────────
    # They were missing from the class causing AttributeError on /emergency

    def calculate_triage(self, emergency_type: str, severity: int) -> dict:
        """Return triage level, priority order, and description."""
        if severity >= 8:
            level, priority = "CRITICAL", 1
            desc = "Immediate life-threatening — act now"
        elif severity >= 5:
            level, priority = "URGENT", 2
            desc = "Serious but stable — treat within 30 min"
        else:
            level, priority = "NON-URGENT", 3
            desc = "Minor — can wait; monitor closely"

        critical_types = {"cardiac", "stroke", "trauma"}
        if emergency_type in critical_types and level != "CRITICAL":
            level, priority = "CRITICAL", 1
            desc = f"{emergency_type.capitalize()} always treated as CRITICAL"

        return {
            "triage_level": level,
            "priority_order": priority,
            "description": desc,
            "emergency_type": emergency_type,
        }

    def get_first_aid(self, emergency_type: str) -> dict:
        """Return first-aid instructions for the given emergency type."""
        instructions_map = {
            "cardiac": [
                "Call emergency services immediately",
                "Begin CPR: 30 chest compressions, 2 rescue breaths",
                "Use AED if available",
                "Do NOT leave the patient alone",
            ],
            "stroke": [
                "Call emergency services immediately",
                "F.A.S.T: Face drooping, Arm weakness, Speech difficulty, Time to call",
                "Keep patient calm and lying down",
                "Note the exact time symptoms started",
            ],
            "trauma": [
                "Call emergency services immediately",
                "Apply firm pressure to any bleeding wounds",
                "Do NOT remove embedded objects",
                "Keep patient still — possible spinal injury",
            ],
            "burns": [
                "Call emergency services immediately",
                "Cool burn with cool running water for 20 min",
                "Do NOT use ice, butter or creams",
                "Cover with clean sterile dressing",
            ],
            "poisoning": [
                "Call emergency services immediately",
                "Identify substance if possible",
                "Do NOT induce vomiting unless instructed by poison control",
                "Bring any containers/labels to hospital",
            ],
            "pediatric": [
                "Call emergency services immediately",
                "Do NOT shake or move the child abruptly",
                "Keep airway open and check breathing",
                "Keep the child warm and calm until help arrives",
            ],
            "general": [
                "Call emergency services immediately",
                "Keep the patient calm and comfortable",
                "Do NOT give food or drink",
                "Monitor breathing and pulse",
            ],
        }
        steps = instructions_map.get(emergency_type, instructions_map["general"])
        return {"emergency_type": emergency_type, "instructions": steps}

    def _check_specialization_match(self, place: dict, emergency_type: str) -> bool:
        """Internal helper to check if a hospital matches an emergency specialization."""
        name = place.get("name", "").lower()
        
        specializations = {
            "cardiac": ["cardiac", "heart", "cardio"],
            "pediatric": ["pediatric", "children", "child"],
            "trauma": ["trauma", "emergency", "multispeciality"],
            "burns": ["burn", "plastic surgery"],
            "stroke": ["neurology", "neuro", "brain"]
        }
        
        keywords = specializations.get(emergency_type, [])
        for kw in keywords:
            if kw in name:
                return True
        
        return False


