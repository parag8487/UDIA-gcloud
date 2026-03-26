# ============================================================
# UDIA v4 — Ambulance Agent
# Responsible for: dispatching nearest available ambulance
# ============================================================
import math
import datetime
from typing import List, Optional, Dict, Any

# Mock ambulance fleet for Thane / Mumbai metropolitan area
AMBULANCE_FLEET: List[Dict[str, Any]] = [
    {"id": "AMB-101", "current_lat": 19.2094, "current_lng": 72.8369, "status": "available", "driver": "Ramesh K."},
    {"id": "AMB-102", "current_lat": 19.1860, "current_lng": 72.8485, "status": "available", "driver": "Suresh P."},
    {"id": "AMB-103", "current_lat": 19.2183, "current_lng": 72.9781, "status": "busy",      "driver": "Dinesh R."},
    {"id": "AMB-104", "current_lat": 19.2320, "current_lng": 72.8540, "status": "available", "driver": "Vijay M."},
    {"id": "AMB-105", "current_lat": 19.1740, "current_lng": 72.9620, "status": "available", "driver": "Anil T."},
    {"id": "AMB-106", "current_lat": 19.2600, "current_lng": 72.8300, "status": "busy",      "driver": "Prakash S."},
    {"id": "AMB-107", "current_lat": 19.2000, "current_lng": 72.8800, "status": "available", "driver": "Rohit G."},
]

# Mutable runtime state (in-memory; replace with Redis/DB in production)
_fleet_state: List[Dict[str, Any]] = [dict(a) for a in AMBULANCE_FLEET]


class AmbulanceAgent:
    """Autonomous Ambulance Dispatch Agent."""

    def _haversine_km(self, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Approximate straight-line distance in km."""
        R = 6371.0
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
        return R * 2 * math.asin(math.sqrt(a))

    def _estimate_eta_minutes(self, dist_km: float, traffic_factor: float = 1.0) -> float:
        """Estimate ETA in minutes (avg ambulance speed 40 km/h in city)."""
        base_speed_kmh = 40.0
        return round((dist_km / base_speed_kmh) * 60 * traffic_factor, 1)

    def get_fleet_status(self) -> List[Dict[str, Any]]:
        """Return current fleet state."""
        return _fleet_state

    def dispatch(
        self,
        patient_lat: float,
        patient_lng: float,
        hospital_id: Optional[str] = None,
        hospital_name: Optional[str] = None,
        traffic_factor: float = 1.0,
    ) -> Dict[str, Any]:
        """Find nearest available ambulance, assign it, return dispatch info."""
        available = [a for a in _fleet_state if a["status"] == "available"]
        if not available:
            return {
                "ambulance_assigned": None,
                "eta_to_patient": "N/A",
                "hospital_alert_sent": False,
                "route_optimized": False,
                "driver": None,
                "ambulance_lat": None,
                "ambulance_lng": None,
                "error": "No ambulances available",
            }

        # Rank by haversine distance
        ranked = sorted(
            available,
            key=lambda a: self._haversine_km(a["current_lat"], a["current_lng"], patient_lat, patient_lng),
        )
        best = ranked[0]
        dist_km = self._haversine_km(best["current_lat"], best["current_lng"], patient_lat, patient_lng)
        eta_min = self._estimate_eta_minutes(dist_km, traffic_factor)

        # Mark ambulance as busy
        for a in _fleet_state:
            if a["id"] == best["id"]:
                a["status"] = "busy"

        eta_label = f"{int(eta_min)} min" if eta_min >= 1 else "< 1 min"

        return {
            "ambulance_assigned": best["id"],
            "eta_to_patient": eta_label,
            "eta_minutes": eta_min,
            "hospital_alert_sent": hospital_id is not None or hospital_name is not None,
            "route_optimized": True,
            "driver": best["driver"],
            "ambulance_lat": best["current_lat"],
            "ambulance_lng": best["current_lng"],
            "distance_to_patient_km": round(dist_km, 2),
        }


# Singleton
ambulance_agent = AmbulanceAgent()
