"""
DeepGuard Alert System
Manages alerts for deepfake detections and voice clone detections.
"""

import uuid
from datetime import datetime, timezone


class AlertSystem:
    """In-memory alert management for DeepGuard."""

    VALID_TYPES = {"deepfake_image", "deepfake_video", "voice_clone"}

    def __init__(self):
        self.alerts: list = []

    @staticmethod
    def _determine_severity(score: float) -> str:
        """Map a confidence score to a severity label."""
        if score > 0.8:
            return "critical"
        elif score > 0.6:
            return "warning"
        else:
            return "low"

    def create_alert(self, alert_type: str, details: dict) -> dict:
        """
        Create and store a new alert.

        Parameters
        ----------
        alert_type : str
            One of "deepfake_image", "deepfake_video", "voice_clone".
        details : dict
            Must contain a "score" key (float 0-1).
        """
        score = details.get("score", 0.5)
        severity = self._determine_severity(score)

        alert = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": alert_type,
            "severity": severity,
            "score": score,
            "details": details,
            "read": False,
        }

        self.alerts.insert(0, alert)  # newest first
        return alert

    def get_alerts(self) -> list:
        """Return all alerts, newest first."""
        return sorted(self.alerts, key=lambda a: a["timestamp"], reverse=True)

    def get_alert_stats(self) -> dict:
        """Return summary statistics about stored alerts."""
        by_type = {}
        by_severity = {}

        for alert in self.alerts:
            by_type[alert["type"]] = by_type.get(alert["type"], 0) + 1
            by_severity[alert["severity"]] = by_severity.get(alert["severity"], 0) + 1

        return {
            "total": len(self.alerts),
            "by_type": by_type,
            "by_severity": by_severity,
        }
