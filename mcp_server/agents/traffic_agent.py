# ============================================================
# UDIA v4 - Traffic Agent
# Responsible for: dynamic traffic factor calculation
# ============================================================
import datetime
from typing import Optional


class TrafficAgent:
    """Calculates real-time traffic factor based on time-of-day patterns."""

    # Mumbai/Thane traffic multipliers per hour (0-23)
    HOURLY_FACTORS = {
        0: 0.6, 1: 0.5, 2: 0.5, 3: 0.5, 4: 0.6, 5: 0.7,
        6: 0.9, 7: 1.3, 8: 1.6, 9: 1.7, 10: 1.4, 11: 1.2,
        12: 1.3, 13: 1.2, 14: 1.1, 15: 1.2, 16: 1.4, 17: 1.7,
        18: 1.8, 19: 1.7, 20: 1.4, 21: 1.2, 22: 1.0, 23: 0.8,
    }

    LOAD_DESCRIPTIONS = {
        "low":    "Low traffic - clear roads",
        "medium": "Moderate traffic - minor delays",
        "high":   "Heavy traffic - significant delays",
    }

    def get_traffic_factor(self, now: Optional[datetime.datetime] = None) -> float:
        now = now or datetime.datetime.now()
        return self.HOURLY_FACTORS.get(now.hour, 1.0)

    def get_traffic_label(self, factor: Optional[float] = None) -> str:
        f = factor if factor is not None else self.get_traffic_factor()
        if f <= 0.8:
            return "LOW"
        elif f <= 1.3:
            return "MEDIUM"
        else:
            return "HIGH"

    def get_traffic_description(self, factor: Optional[float] = None) -> str:
        label = self.get_traffic_label(factor)
        return self.LOAD_DESCRIPTIONS[label.lower()]

    def should_recalculate(self, factor: float) -> bool:
        """Returns True when traffic is high enough to warrant re-routing."""
        return factor >= 1.5

    def get_full_status(self) -> dict:
        factor = self.get_traffic_factor()
        label = self.get_traffic_label(factor)
        return {
            "traffic_factor": round(factor, 2),
            "traffic_level": label,
            "description": self.get_traffic_description(factor),
            "recalculating": self.should_recalculate(factor),
            "timestamp": datetime.datetime.now().isoformat(),
        }


# Singleton
traffic_agent = TrafficAgent()
