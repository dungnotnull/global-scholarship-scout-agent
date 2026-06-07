"""AlertManager - checks saved scholarships for upcoming deadlines."""

from __future__ import annotations

import logging
import smtplib
from datetime import date, timedelta
from email.mime.text import MIMEText
from typing import Any

from src.config import settings
from src.storage.database import get_connection

logger = logging.getLogger(__name__)


class AlertManager:
    """Manages deadline alerts for saved scholarships."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or settings.db_path

    def check_deadlines(self, days_ahead: int = 30) -> list[dict]:
        """Find scholarships with deadlines within the next N days."""
        conn = get_connection(self.db_path)
        try:
            today = date.today()
            future = today + timedelta(days=days_ahead)
            rows = conn.execute("""
                SELECT s.id, s.title, s.deadline, s.source_url, s.funding_type,
                       s.countries_of_study, ss.profile_id, ss.status as save_status
                FROM scholarships s
                JOIN saved_scholarships ss ON s.id = ss.scholarship_id
                WHERE s.deadline IS NOT NULL
                  AND s.deadline >= ?
                  AND s.deadline <= ?
                ORDER BY s.deadline ASC
            """, (str(today), str(future))).fetchall()

            columns = ["id", "title", "deadline", "source_url", "funding_type",
                        "countries_of_study", "profile_id", "save_status"]
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def format_alerts(self, alerts: list[dict]) -> str:
        """Format alerts as a readable string."""
        if not alerts:
            return "No upcoming deadlines found."
        lines = ["Upcoming Scholarship Deadlines:", "=" * 50]
        for a in alerts:
            deadline = a.get("deadline", "N/A")
            days_left = (date.fromisoformat(str(deadline)) - date.today()).days if deadline else "N/A"
            lines.append(f"  [{days_left} days] {a['title']}")
            lines.append(f"    Deadline: {deadline}")
            lines.append(f"    URL: {a.get('source_url', 'N/A')}")
            lines.append("")
        return "\n".join(lines)

    def send_email_alerts(self, alerts: list[dict]) -> bool:
        """Send deadline alerts via email (if configured)."""
        if not settings.alert_email_enabled:
            logger.info("Email alerts are disabled.")
            return False

        try:
            msg = MIMEText(self.format_alerts(alerts))
            msg["Subject"] = "Scholarship Deadline Alerts"
            msg["From"] = settings.alert_from_address
            msg["To"] = settings.alert_to_address

            with smtplib.SMTP(settings.alert_smtp_host, settings.alert_smtp_port) as server:
                server.starttls()
                if settings.alert_smtp_user:
                    server.login(settings.alert_smtp_user, settings.alert_smtp_pass)
                server.send_message(msg)
            logger.info(f"Sent {len(alerts)} alerts to {settings.alert_to_address}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email alerts: {e}")
            return False
