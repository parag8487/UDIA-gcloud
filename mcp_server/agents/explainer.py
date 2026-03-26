# ============================================================
# UDIA v4 - Decision Explainability Module
# Responsible for: generating human-readable decision explanations
# ============================================================
from typing import List, Dict, Any


class DecisionExplainer:
    """Generates transparent explanations for UDIA decisions."""

    def explain_hospital_selection(
        self,
        hospital_name: str,
        distance_km: float,
        eta_min: float,
        rating: float,
        specialization_match: bool,
        traffic_level: str,
        hospital_load: str,
        severity: int,
    ) -> List[str]:
        explanations = []

        # Distance-based reasoning
        if distance_km < 2.0:
            explanations.append(f"Hospital is very close ({distance_km:.1f} km away)")
        elif distance_km < 5.0:
            explanations.append(f"Hospital is nearby ({distance_km:.1f} km distance)")
        else:
            explanations.append(f"Selected despite {distance_km:.1f} km distance due to other factors")

        # ETA reasoning
        if eta_min < 5:
            explanations.append(f"Rapid ETA of {eta_min:.1f} minutes")
        elif eta_min < 10:
            explanations.append(f"Acceptable ETA of {eta_min:.1f} minutes")
        else:
            explanations.append(f"ETA of {eta_min:.1f} minutes acceptable given specialization")

        # Specialization match
        if specialization_match:
            explanations.append("Hospital has emergency-specific specialization")

        # Rating
        if rating >= 4.5:
            explanations.append(f"Excellent hospital rating ({rating}/5.0)")
        elif rating >= 4.0:
            explanations.append(f"High quality facility (rated {rating}/5.0)")

        # Traffic impact
        if traffic_level == "LOW":
            explanations.append("Low traffic allows for faster transport")
        elif traffic_level == "HIGH":
            explanations.append("High traffic considered in ETA calculation")

        # Hospital load
        if hospital_load == "LOW":
            explanations.append("Hospital has low patient load (faster treatment)")
        elif hospital_load == "HIGH":
            explanations.append("Hospital may be busy but best option available")

        # Severity priority
        if severity >= 9:
            explanations.append("Critical severity requires immediate expert care")
        elif severity >= 7:
            explanations.append("High severity prioritized in selection")

        return explanations

    def explain_ambulance_dispatch(
        self,
        ambulance_id: str,
        eta_to_patient: str,
        distance_km: float,
    ) -> List[str]:
        return [
            f"{ambulance_id} is the nearest available ambulance",
            f"Distance to patient: {distance_km:.2f} km",
            f"Estimated arrival: {eta_to_patient}",
            "Hospital has been pre-alerted for faster admission",
            "Route has been optimized for emergency response",
        ]


# Singleton
explainer = DecisionExplainer()
