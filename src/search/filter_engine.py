"""FilterEngine - SQL + FTS5 search for scholarships."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from src.config import settings
from src.storage.database import get_connection


class FilterEngine:
    """Maps user-facing filter params to SQL WHERE clauses + FTS5 queries."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else Path(settings.db_path)

    def _conn(self) -> sqlite3.Connection:
        return get_connection(self.db_path)

    def search(
        self,
        query: str = "",
        levels: list[str] | None = None,
        fields: list[str] | None = None,
        countries_of_study: list[str] | None = None,
        countries_of_origin: list[str] | None = None,
        funding_type: str | None = None,
        min_funding_usd: int | None = None,
        deadline_within_days: int | None = None,
        gpa_min: float | None = None,
        ielts_min: float | None = None,
        toefl_min: int | None = None,
        status: str = "active",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        """Search scholarships with filters. Returns (results, total_count)."""
        conn = self._conn()
        try:
            conditions = ["status IN ('active', 'unverified')"]
            params = []
            join_fts = False

            # FTS5 text search
            if query:
                join_fts = True
                conditions.append("scholarships_fts MATCH ?")
                params.append(query)

            if levels:
                level_conditions = " OR ".join(["levels LIKE ?" for _ in levels])
                conditions.append(f"({level_conditions})")
                params.extend([f'%"{l}"%' for l in levels])

            if fields:
                field_conditions = " OR ".join(["fields LIKE ?" for _ in fields])
                conditions.append(f"({field_conditions})")
                params.extend([f'%"{f}"%' for f in fields])

            if countries_of_study:
                country_conditions = " OR ".join(["countries_of_study LIKE ?" for _ in countries_of_study])
                conditions.append(f"({country_conditions})")
                params.extend([f'%"{c}"%' for c in countries_of_study])

            if countries_of_origin:
                origin_conditions = " OR ".join(["countries_of_origin LIKE ?" for _ in countries_of_origin])
                conditions.append(f"({origin_conditions})")
                params.extend([f'%"{c}"%' for c in countries_of_origin])

            if funding_type:
                conditions.append("funding_type = ?")
                params.append(funding_type)

            if min_funding_usd is not None:
                conditions.append("(funding_amount_usd >= ? OR funding_amount_usd IS NULL)")
                params.append(min_funding_usd)

            if deadline_within_days is not None:
                conditions.append("deadline >= date('now') AND deadline <= date('now', '+' || ? || ' days')")
                params.append(str(deadline_within_days))

            if gpa_min is not None:
                conditions.append("(gpa_requirement IS NULL OR gpa_requirement <= ?)")
                params.append(gpa_min)

            if ielts_min is not None:
                conditions.append("(ielts_min IS NULL OR ielts_min <= ?)")
                params.append(ielts_min)

            if toefl_min is not None:
                conditions.append("(toefl_min IS NULL OR toefl_min <= ?)")
                params.append(toefl_min)

            where_clause = " AND ".join(conditions)

            # Count query
            if join_fts:
                count_sql = f"SELECT COUNT(*) FROM scholarships s JOIN scholarships_fts fts ON s.rowid = fts.rowid WHERE {where_clause}"
            else:
                count_sql = f"SELECT COUNT(*) FROM scholarships WHERE {where_clause}"
            total = conn.execute(count_sql, params).fetchone()[0]

            # Data query
            if join_fts:
                data_sql = f"SELECT s.* FROM scholarships s JOIN scholarships_fts fts ON s.rowid = fts.rowid WHERE {where_clause} ORDER BY s.deadline ASC LIMIT ? OFFSET ?"
            else:
                data_sql = f"SELECT * FROM scholarships WHERE {where_clause} ORDER BY deadline ASC LIMIT ? OFFSET ?"

            data_params = params + [limit, offset]
            rows = conn.execute(data_sql, data_params).fetchall()
            columns = [desc[0] for desc in conn.execute("SELECT * FROM scholarships LIMIT 0").description]
            results = [dict(zip(columns, row)) for row in rows]

            return results, total
        finally:
            conn.close()
