# ============================================================
# UDIA v4 - Prediction Agent
# Responsible for: predictive risk assessment based on location/time
# ============================================================
import datetime
import math
from typing import Dict, List, Optional, Tuple


class PredictionAgent:
    """Predicts emergency risk zones using historical patterns and rules."""

    # Define risk zones in Thane/Mumbai (name, center_lat, center_lng, risk_patterns)
    ZONES = [
        {"name": "Thane West", "lat": 19.2183, "lng": 72.9781, "risk_profiles": {"cardiac": 0.65, "trauma": 0.55, "stroke": 0.60}},
        {"name": "Thane East", "lat": 19.2094, "lng": 72.9628, "risk_profiles": {"cardiac": 0.60, "trauma": 0.70, "stroke": 0.50}},
        {"name": "Ghodbunder Road", "lat": 19.2523, "lng": 72.9684, "risk_profiles": {"cardiac": 0.55, "trauma": 0.80, "stroke": 0.45}},
        {"name": "Mulund", "lat": 19.1722, "lng": 72.9563, "risk_profiles": {"cardiac": 0.70, "trauma": 0.60, "stroke": 0.65}},
        {"name": "Andheri", "lat": 19.1136, "lng": 72.8697, "risk_profiles": {"cardiac": 0.60, "trauma": 0.65, "stroke": 0.55}},
        {"name": "Bandra", "lat": 19.0596, "lng": 72.8295, "risk_profiles": {"cardiac": 0.75, "trauma": 0.50, "stroke": 0.70}},
    ]

    RISK_LEVELS = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

    def _haversine_km(self, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        R = 6371.0
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
        return R * 2 * math.asin(math.sqrt(a))

    def _get_nearest_zone(self, lat: float, lng: float) -> Dict:
        return min(
            self.ZONES,
            key=lambda z: self._haversine_km(z["lat"], z["lng"], lat, lng)
        )

    def _compute_time_factor(self, hour: int) -> float:
        """Peak hours (7-10, 17-21) have higher emergency risk."""
        if 7 <= hour <= 10 or 17 <= hour <= 21:
            return 1.3
        elif 11 <= hour < 17:
            return 1.0
        else:
            return 0.7

    def predict_risk(
        self,
        latitude: float,
        longitude: float,
        time: Optional[datetime.datetime] = None,
    ) -> Dict:
        time = time or datetime.datetime.now()
        zone = self._get_nearest_zone(latitude, longitude)
        time_factor = self._compute_time_factor(time.hour)

        # Determine most likely emergency type
        risk_profiles = zone["risk_profiles"]
        best_type = max(risk_profiles, key=lambda k: risk_profiles[k] * time_factor)
        raw_score = risk_profiles[best_type] * time_factor

        # Map to risk level
        if raw_score >= 0.9:
            risk_level = "CRITICAL"
        elif raw_score >= 0.7:
            risk_level = "HIGH"
        elif raw_score >= 0.5:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        confidence = min(int(raw_score * 100), 99)

        return {
            "zone": zone["name"],
            "risk_level": risk_level,
            "predicted_emergency": best_type,
            "confidence": f"{confidence}%",
            "raw_score": round(raw_score, 2),
            "time_factor": round(time_factor, 2),
            "timestamp": time.isoformat(),
        }

    def get_top_risk_zones(self, top_n: int = 3, time: Optional[datetime.datetime] = None) -> List[Dict]:
        """Return top N zones by predicted risk."""
        time = time or datetime.datetime.now()
        time_factor = self._compute_time_factor(time.hour)

        zone_risks = []
        for zone in self.ZONES:
            profiles = zone["risk_profiles"]
            best_type = max(profiles, key=lambda k: profiles[k] * time_factor)
            score = profiles[best_type] * time_factor
            zone_risks.append({
                "zone": zone["name"],
                "predicted_emergency": best_type,
                "risk_score": round(score, 2),
                "risk_level": "HIGH" if score >= 0.7 else ("MEDIUM" if score >= 0.5 else "LOW"),
            })

        zone_risks.sort(key=lambda x: x["risk_score"], reverse=True)
        return zone_risks[:top_n]


# Singleton
prediction_agent = PredictionAgent()
