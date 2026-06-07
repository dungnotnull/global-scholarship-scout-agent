"""StorageManager - SQLite CRUD operations with FTS5."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from src.storage.database import get_connection, init_db
from src.config import settings


class StorageManager:
    """Manages all SQLite operations: CRUD, FTS5 search, deduplication."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else Path(settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _conn(self) -> sqlite3.Connection:
        return get_connection(self.db_path)

    def upsert_scholarship(self, scholarship_data: dict) -> bool:
        """Insert or update a scholarship record. Returns True if inserted/updated."""
        conn = self._conn()
        try:
            conn.execute("""
                INSERT OR REPLACE INTO scholarships
                (id, title, provider, source_url, source_domain, levels, fields,
                 countries_of_study, countries_of_origin, funding_type, funding_amount_usd,
                 deadline, deadline_recurring, ielts_min, toefl_min, duolingo_min, other_language_req,
                 gpa_requirement, description, eligibility_summary, application_url, tags,
                 crawled_at, content_hash, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                scholarship_data["id"],
                scholarship_data["title"],
                scholarship_data.get("provider", "Unknown"),
                scholarship_data["source_url"],
                scholarship_data.get("source_domain", ""),
                json.dumps(scholarship_data.get("levels", [])),
                json.dumps(scholarship_data.get("fields", [])),
                json.dumps(scholarship_data.get("countries_of_study", [])),
                json.dumps(scholarship_data.get("countries_of_origin", ["*"])),
                scholarship_data.get("funding_type", "partial"),
                scholarship_data.get("funding_amount_usd"),
                scholarship_data.get("deadline"),
                scholarship_data.get("deadline_recurring"),
                scholarship_data.get("ielts_min"),
                scholarship_data.get("toefl_min"),
                scholarship_data.get("duolingo_min"),
                scholarship_data.get("other_language_req"),
                scholarship_data.get("gpa_requirement"),
                scholarship_data.get("description", ""),
                scholarship_data.get("eligibility_summary", ""),
                scholarship_data.get("application_url"),
                json.dumps(scholarship_data.get("tags", [])),
                scholarship_data.get("crawled_at", datetime.now().isoformat()),
                scholarship_data.get("content_hash", ""),
                scholarship_data.get("status", "unverified"),
            ))
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            return False
        finally:
            conn.close()

    def get_scholarship(self, scholarship_id: str) -> dict | None:
        """Get a single scholarship by ID."""
        conn = self._conn()
        try:
            row = conn.execute("SELECT * FROM scholarships WHERE id = ?", (scholarship_id,)).fetchone()
            if row:
                columns = [desc[0] for desc in conn.execute("SELECT * FROM scholarships LIMIT 0").description]
                return dict(zip(columns, row))
            return None
        finally:
            conn.close()

    def search_scholarships(
        self,
        query: str = "",
        levels: list[str] | None = None,
        fields: list[str] | None = None,
        countries_of_study: list[str] | None = None,
        countries_of_origin: list[str] | None = None,
        funding_type: str | None = None,
        min_funding_usd: int | None = None,
        deadline_within_days: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        """Search scholarships using FTS5 and structured filters."""
        conn = self._conn()
        try:
            conditions = []
            params = []

            # FTS5 text search
            if query:
                conditions.append("scholarships_fts MATCH ?")
                params.append(query)

            # Structured filters on main table
            if levels:
                level_conditions = " OR ".join(["levels LIKE ?" for _ in levels])
                conditions.append(f"({level_conditions})")
                params.extend([f'%"{l}"%' for l in levels])

            if funding_type:
                conditions.append("funding_type = ?")
                params.append(funding_type)

            if min_funding_usd is not None:
                conditions.append("funding_amount_usd >= ?")
                params.append(min_funding_usd)

            if countries_of_study:
                country_conditions = " OR ".join(["countries_of_study LIKE ?" for _ in countries_of_study])
                conditions.append(f"({country_conditions})")
                params.extend([f'%"{c}"%' for c in countries_of_study])

            if deadline_within_days is not None:
                conditions.append("deadline >= date('now') AND deadline <= date('now', '+' || ? || ' days')")
                params.append(str(deadline_within_days))

            # Status filter - only active/unverified
            conditions.append("status IN ('active', 'unverified')")

            where_clause = " AND ".join(conditions) if conditions else "1=1"

            # Join FTS5 with main table
            if query:
                sql = f"""
                    SELECT s.* FROM scholarships s
                    JOIN scholarships_fts fts ON s.rowid = fts.rowid
                    WHERE {where_clause}
                    ORDER BY s.deadline ASC NULLS LAST
                    LIMIT ? OFFSET ?
                """
            else:
                sql = f"""
                    SELECT * FROM scholarships
                    WHERE {where_clause}
                    ORDER BY deadline ASC NULLS LAST
                    LIMIT ? OFFSET ?
                """

            params.extend([limit, offset])
            rows = conn.execute(sql, params).fetchall()

            columns = [desc[0] for desc in conn.execute("SELECT * FROM scholarships LIMIT 0").description]
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def count_scholarships(self) -> int:
        """Total number of scholarships in the database."""
        conn = self._conn()
        try:
            return conn.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0]
        finally:
            conn.close()

    def count_by_source(self) -> dict[str, int]:
        """Count scholarships grouped by source domain."""
        conn = self._conn()
        try:
            rows = conn.execute("SELECT source_domain, COUNT(*) FROM scholarships GROUP BY source_domain").fetchall()
            return dict(rows)
        finally:
            conn.close()

    def get_crawl_status(self) -> dict[str, Any]:
        """Get crawl status summary."""
        conn = self._conn()
        try:
            total = conn.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0]
            by_source = dict(conn.execute("SELECT source_domain, COUNT(*) FROM scholarships GROUP BY source_domain").fetchall())
            last_crawls = dict(conn.execute("SELECT source_name, MAX(started_at) FROM crawl_log GROUP BY source_name").fetchall())
            quarantine_count = conn.execute("SELECT COUNT(*) FROM quarantine").fetchone()[0]
            return {
                "total_scholarships": total,
                "by_source": by_source,
                "last_crawls": last_crawls,
                "quarantined": quarantine_count,
            }
        finally:
            conn.close()

    def quarantine_record(self, source_url: str, source_domain: str, raw_data: str, error_reason: str) -> None:
        """Store a record that failed validation."""
        conn = self._conn()
        try:
            conn.execute(
                "INSERT INTO quarantine (source_url, source_domain, raw_data, error_reason, quarantined_at) VALUES (?, ?, ?, ?, ?)",
                (source_url, source_domain, raw_data, error_reason, datetime.now().isoformat()),
            )
            conn.commit()
        finally:
            conn.close()

    # ---- User Profile CRUD ----

    def create_profile(self, profile_data: dict) -> int:
        """Create a new user profile. Returns the profile ID."""
        conn = self._conn()
        try:
            cursor = conn.execute("""
                INSERT INTO user_profiles (name, current_level, target_levels, fields_of_interest,
                    degree_status, nationality, country_of_residence, target_countries,
                    gpa, gpa_scale, ielts_score, toefl_score, duolingo_score,
                    other_language_scores, funding_preference, max_deadline_days)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                profile_data["name"],
                profile_data["current_level"],
                json.dumps(profile_data.get("target_levels", [])),
                json.dumps(profile_data.get("fields_of_interest", [])),
                profile_data.get("degree_status", "in_progress"),
                profile_data["nationality"],
                profile_data.get("country_of_residence"),
                json.dumps(profile_data.get("target_countries", [])),
                profile_data.get("gpa"),
                profile_data.get("gpa_scale", 4.0),
                profile_data.get("ielts_score"),
                profile_data.get("toefl_score"),
                profile_data.get("duolingo_score"),
                json.dumps(profile_data.get("other_language_scores", {})),
                json.dumps(profile_data.get("funding_preference", ["full"])),
                profile_data.get("max_deadline_days"),
            ))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def get_profile(self, profile_id: int) -> dict | None:
        """Get a user profile by ID."""
        conn = self._conn()
        try:
            row = conn.execute("SELECT * FROM user_profiles WHERE id = ?", (profile_id,)).fetchone()
            if row:
                columns = [desc[0] for desc in conn.execute("SELECT * FROM user_profiles LIMIT 0").description]
                return dict(zip(columns, row))
            return None
        finally:
            conn.close()

    def list_profiles(self) -> list[dict]:
        """List all user profiles."""
        conn = self._conn()
        try:
            rows = conn.execute("SELECT * FROM user_profiles ORDER BY id").fetchall()
            columns = [desc[0] for desc in conn.execute("SELECT * FROM user_profiles LIMIT 0").description]
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def delete_profile(self, profile_id: int) -> bool:
        """Delete a user profile."""
        conn = self._conn()
        try:
            conn.execute("DELETE FROM saved_scholarships WHERE profile_id = ?", (profile_id,))
            conn.execute("DELETE FROM user_profiles WHERE id = ?", (profile_id,))
            conn.commit()
            return True
        finally:
            conn.close()

    # ---- Saved Scholarships ----

    def save_scholarship(self, profile_id: int, scholarship_id: str, notes: str = "", status: str = "considering") -> int:
        """Save/bookmark a scholarship for a user profile."""
        conn = self._conn()
        try:
            cursor = conn.execute(
                "INSERT OR IGNORE INTO saved_scholarships (profile_id, scholarship_id, notes, status) VALUES (?, ?, ?, ?)",
                (profile_id, scholarship_id, notes, status),
            )
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def list_saved(self, profile_id: int) -> list[dict]:
        """List saved scholarships for a profile."""
        conn = self._conn()
        try:
            rows = conn.execute("""
                SELECT s.*, ss.saved_at, ss.notes, ss.status as save_status
                FROM saved_scholarships ss
                JOIN scholarships s ON ss.scholarship_id = s.id
                WHERE ss.profile_id = ?
                ORDER BY ss.saved_at DESC
            """, (profile_id,)).fetchall()
            columns = [desc[0] for desc in conn.execute("SELECT s.*, ss.saved_at, ss.notes, ss.status as save_status FROM saved_scholarships ss JOIN scholarships s ON ss.scholarship_id = s.id LIMIT 0").description] if rows else []
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def remove_saved(self, profile_id: int, scholarship_id: str) -> bool:
        """Remove a saved scholarship."""
        conn = self._conn()
        try:
            conn.execute("DELETE FROM saved_scholarships WHERE profile_id = ? AND scholarship_id = ?", (profile_id, scholarship_id))
            conn.commit()
            return True
        finally:
            conn.close()

    def export_scholarships(self, format: str = "json", limit: int = 10000) -> str:
        """Export scholarships as JSON or CSV."""
        conn = self._conn()
        try:
            rows = conn.execute("SELECT * FROM scholarships LIMIT ?", (limit,)).fetchall()
            columns = [desc[0] for desc in conn.execute("SELECT * FROM scholarships LIMIT 0").description]
            records = [dict(zip(columns, row)) for row in rows]

            if format == "csv":
                import csv
                import io
                output = io.StringIO()
                if records:
                    writer = csv.DictWriter(output, fieldnames=columns)
                    writer.writeheader()
                    writer.writerows(records)
                return output.getvalue()
            else:
                return json.dumps(records, indent=2, default=str)
        finally:
            conn.close()
