"""Token usage tracking for LLM API calls."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from src.config import settings

logger = logging.getLogger(__name__)


class TokenTracker:
    """Tracks LLM API token usage in SQLite for cost transparency."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else settings.db_path_resolved
        self._ensure_table()

    def _ensure_table(self) -> None:
        """Create the token_usage table if it doesn't exist."""
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            CREATE TABLE IF NOT EXISTS token_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                method TEXT NOT NULL,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                estimated_cost_usd REAL DEFAULT 0.0,
                query_preview TEXT,
                metadata TEXT DEFAULT '{}'
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_provider ON token_usage(provider)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_timestamp ON token_usage(timestamp)")
        conn.commit()
        conn.close()

    def log_usage(
        self,
        provider: str,
        model: str,
        method: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        total_tokens: int = 0,
        estimated_cost_usd: float = 0.0,
        query_preview: str = "",
        metadata: dict | None = None,
    ) -> None:
        """Log a single LLM API call's token usage."""
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            INSERT INTO token_usage (timestamp, provider, model, method, input_tokens, output_tokens,
                                       total_tokens, estimated_cost_usd, query_preview, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            provider,
            model,
            method,
            input_tokens,
            output_tokens,
            total_tokens,
            estimated_cost_usd,
            query_preview[:200],
            json.dumps(metadata or {}),
        ))
        conn.commit()
        conn.close()

    def get_usage_summary(self, days: int = 30) -> list[dict]:
        """Get token usage summary for the last N days."""
        conn = sqlite3.connect(str(self.db_path))
        rows = conn.execute("""
            SELECT provider, model, method,
                   SUM(input_tokens) as total_input,
                   SUM(output_tokens) as total_output,
                   SUM(total_tokens) as total_tokens,
                   SUM(estimated_cost_usd) as total_cost,
                   COUNT(*) as call_count
            FROM token_usage
            WHERE timestamp >= datetime('now', ?)
            GROUP BY provider, model, method
            ORDER BY total_tokens DESC
        """, (f'-{days} days',)).fetchall()

        columns = ["provider", "model", "method", "total_input", "total_output",
                    "total_tokens", "total_cost", "call_count"]
        conn.close()
        return [dict(zip(columns, row)) for row in rows]

    def get_total_cost(self, days: int = 30) -> float:
        """Get total estimated cost for the last N days."""
        conn = sqlite3.connect(str(self.db_path))
        result = conn.execute("""
            SELECT COALESCE(SUM(estimated_cost_usd), 0.0)
            FROM token_usage
            WHERE timestamp >= datetime('now', ?)
        """, (f'-{days} days',)).fetchone()
        conn.close()
        return result[0] if result else 0.0


# Cost per 1K tokens (approximate, as of 2025)
COST_PER_1K_TOKENS = {
    "claude-sonnet-4-6": {"input": 0.003, "output": 0.015},
    "claude-opus-4-8": {"input": 0.015, "output": 0.075},
    "gpt-4o": {"input": 0.0025, "output": 0.01},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gemini-1.5-pro": {"input": 0.00125, "output": 0.005},
    "gemini-1.5-flash": {"input": 0.000075, "output": 0.0003},
    "llama3.2:3b": {"input": 0.0, "output": 0.0},  # Local, free
}


def estimate_cost(provider: str, model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate the cost of an LLM API call."""
    key = model.lower()
    if key not in COST_PER_1K_TOKENS:
        # Try partial match
        for k in COST_PER_1K_TOKENS:
            if k in key or key in k:
                key = k
                break

    rates = COST_PER_1K_TOKENS.get(key, {"input": 0.0, "output": 0.0})
    return (input_tokens / 1000 * rates["input"]) + (output_tokens / 1000 * rates["output"])


# Global tracker instance
token_tracker = TokenTracker()
