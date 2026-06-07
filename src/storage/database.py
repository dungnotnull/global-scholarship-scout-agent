"""Database schema initialization and management for SQLite + FTS5."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/scholarships.db")


SCHEMA_SQL = """
-- =============================================================================
-- Scholarships (main table)
-- =============================================================================
CREATE TABLE IF NOT EXISTS scholarships (
    id              TEXT PRIMARY KEY,        -- SHA-256 hash of source_url
    title           TEXT NOT NULL,
    provider        TEXT NOT NULL,
    source_url      TEXT NOT NULL UNIQUE,
    source_domain   TEXT NOT NULL,
    levels          TEXT NOT NULL,           -- JSON array: ["master", "phd"]
    fields          TEXT NOT NULL DEFAULT '[]',  -- JSON array of field tags
    countries_of_study    TEXT NOT NULL DEFAULT '[]',  -- JSON array of ISO-3166 alpha-2
    countries_of_origin  TEXT NOT NULL DEFAULT '["*"]', -- JSON array, ["*"] for all
    funding_type        TEXT NOT NULL,       -- full | partial | tuition_only | stipend_only | travel
    funding_amount_usd  INTEGER,            -- USD amount or NULL
    deadline            TEXT,                -- ISO-8601 date or NULL
    deadline_recurring  TEXT,                -- annual | biannual | one_time | NULL
    ielts_min       REAL,                   -- Minimum IELTS score or NULL
    toefl_min       INTEGER,                -- Minimum TOEFL iBT score or NULL
    duolingo_min   INTEGER,                 -- Minimum Duolingo score or NULL
    other_language_req TEXT,                 -- Other language requirement string or NULL
    gpa_requirement REAL,                   -- Minimum GPA (4.0 scale) or NULL
    description     TEXT NOT NULL,
    eligibility_summary TEXT NOT NULL DEFAULT '',
    application_url  TEXT,
    tags            TEXT NOT NULL DEFAULT '[]', -- JSON array of free-form tags
    crawled_at      TEXT NOT NULL,           -- ISO-8601 datetime
    content_hash    TEXT NOT NULL,           -- SHA-256 of normalized content
    status          TEXT NOT NULL DEFAULT 'unverified'  -- active | expired | unverified
);

-- Indexes for common filter queries
CREATE INDEX IF NOT EXISTS idx_scholarships_funding_type ON scholarships(funding_type);
CREATE INDEX IF NOT EXISTS idx_scholarships_deadline ON scholarships(deadline);
CREATE INDEX IF NOT EXISTS idx_scholarships_source_domain ON scholarships(source_domain);
CREATE INDEX IF NOT EXISTS idx_scholarships_status ON scholarships(status);
CREATE INDEX IF NOT EXISTS idx_scholarships_provider ON scholarships(provider);
CREATE INDEX IF NOT EXISTS idx_scholarships_crawled_at ON scholarships(crawled_at);

-- =============================================================================
-- FTS5 full-text search virtual table
-- =============================================================================
CREATE VIRTUAL TABLE IF NOT EXISTS scholarships_fts USING fts5(
    title,
    description,
    eligibility_summary,
    fields,
    tags,
    content='scholarships',
    content_rowid='rowid'
);

-- Triggers to keep FTS5 in sync with main table
CREATE TRIGGER IF NOT EXISTS scholarships_fts_insert AFTER INSERT ON scholarships BEGIN
    INSERT INTO scholarships_fts(rowid, title, description, eligibility_summary, fields, tags)
    VALUES (new.rowid, new.title, new.description, new.eligibility_summary, new.fields, new.tags);
END;

CREATE TRIGGER IF NOT EXISTS scholarships_fts_delete AFTER DELETE ON scholarships BEGIN
    INSERT INTO scholarships_fts(scholarships_fts, rowid, title, description, eligibility_summary, fields, tags)
    VALUES ('delete', old.rowid, old.title, old.description, old.eligibility_summary, old.fields, old.tags);
END;

CREATE TRIGGER IF NOT EXISTS scholarships_fts_update AFTER UPDATE ON scholarships BEGIN
    INSERT INTO scholarships_fts(scholarships_fts, rowid, title, description, eligibility_summary, fields, tags)
    VALUES ('delete', old.rowid, old.title, old.description, old.eligibility_summary, old.fields, old.tags);
    INSERT INTO scholarships_fts(rowid, title, description, eligibility_summary, fields, tags)
    VALUES (new.rowid, new.title, new.description, new.eligibility_summary, new.fields, new.tags);
END;

-- =============================================================================
-- Sources (crawl source registry)
-- =============================================================================
CREATE TABLE IF NOT EXISTS sources (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,    -- e.g. 'daad'
    display_name    TEXT NOT NULL,           -- e.g. 'DAAD Scholarship Database'
    url             TEXT NOT NULL,
    tier            INTEGER NOT NULL DEFAULT 1 CHECK (tier BETWEEN 1 AND 3),
    crawl_frequency TEXT NOT NULL DEFAULT 'weekly',  -- daily | weekly | monthly
    extractor_class TEXT NOT NULL,           -- Python class name
    enabled         INTEGER NOT NULL DEFAULT 1,  -- 0=disabled, 1=enabled
    last_crawled_at TEXT,                    -- ISO-8601 datetime
    notes           TEXT DEFAULT ''
);

-- =============================================================================
-- Crawl Log
-- =============================================================================
CREATE TABLE IF NOT EXISTS crawl_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name     TEXT NOT NULL,
    started_at      TEXT NOT NULL,           -- ISO-8601 datetime
    finished_at     TEXT,                    -- ISO-8601 datetime
    status          TEXT NOT NULL,           -- success | partial | failed
    pages_crawled   INTEGER NOT NULL DEFAULT 0,
    records_extracted INTEGER NOT NULL DEFAULT 0,
    records_normalized INTEGER NOT NULL DEFAULT 0,
    records_quarantined INTEGER NOT NULL DEFAULT 0,
    error_message   TEXT,
    FOREIGN KEY (source_name) REFERENCES sources(name)
);

CREATE INDEX IF NOT EXISTS idx_crawl_log_source ON crawl_log(source_name);
CREATE INDEX IF NOT EXISTS idx_crawl_log_started ON crawl_log(started_at);

-- =============================================================================
-- Quarantine (records that failed validation)
-- =============================================================================
CREATE TABLE IF NOT EXISTS quarantine (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_url      TEXT NOT NULL,
    source_domain   TEXT NOT NULL,
    raw_data        TEXT NOT NULL,           -- JSON string of original extraction
    error_reason    TEXT NOT NULL,
    quarantined_at  TEXT NOT NULL,           -- ISO-8601 datetime
    retry_count     INTEGER NOT NULL DEFAULT 0
);

-- =============================================================================
-- User Profiles
-- =============================================================================
CREATE TABLE IF NOT EXISTS user_profiles (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT NOT NULL,
    current_level       TEXT NOT NULL,       -- bachelor | master | phd | postdoc | short_course
    target_levels       TEXT NOT NULL DEFAULT '[]',  -- JSON array
    fields_of_interest  TEXT NOT NULL DEFAULT '[]',  -- JSON array
    degree_status       TEXT NOT NULL DEFAULT 'in_progress',
    nationality         TEXT NOT NULL,       -- ISO-3166 alpha-2
    country_of_residence TEXT,               -- ISO-3166 alpha-2
    target_countries    TEXT NOT NULL DEFAULT '[]',  -- JSON array
    gpa                 REAL,
    gpa_scale           REAL DEFAULT 4.0,
    ielts_score         REAL,
    toefl_score         INTEGER,
    duolingo_score      INTEGER,
    other_language_scores TEXT DEFAULT '{}', -- JSON dict
    funding_preference  TEXT NOT NULL DEFAULT '["full"]', -- JSON array
    max_deadline_days   INTEGER,
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- Saved Scholarships (bookmarks per profile)
-- =============================================================================
CREATE TABLE IF NOT EXISTS saved_scholarships (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id      INTEGER NOT NULL,
    scholarship_id  TEXT NOT NULL,
    saved_at        TEXT NOT NULL DEFAULT (datetime('now')),
    notes           TEXT DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'considering',
    -- considering | applying | applied | accepted | rejected | withdrawn
    FOREIGN KEY (profile_id) REFERENCES user_profiles(id),
    FOREIGN KEY (scholarship_id) REFERENCES scholarships(id),
    UNIQUE(profile_id, scholarship_id)
);

CREATE INDEX IF NOT EXISTS idx_saved_scholarships_profile ON saved_scholarships(profile_id);
"""


def init_db(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Initialize the database with all tables and FTS5 index.

    Args:
        db_path: Path to the SQLite database file. Defaults to DB_PATH.

    Returns:
        sqlite3.Connection to the initialized database.
    """
    if db_path is None:
        db_path = DB_PATH
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Get a connection to the database, creating it if necessary."""
    if db_path is None:
        db_path = DB_PATH
    db_path = Path(db_path)
    if not db_path.exists():
        return init_db(db_path)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def reset_db(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Drop all tables and recreate the schema."""
    if db_path is None:
        db_path = DB_PATH
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()
    return init_db(db_path)
