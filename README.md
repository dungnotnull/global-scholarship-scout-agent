<div align="center">

# 🎓 Global Scholarship Scout

**AI-Powered Scholarship Discovery Engine**

*Multi-level · Multi-domain · Globally Crawled*

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![Tests](https://img.shields.io/badge/Tests-94%20passing-brightgreen)](./tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io)

</div>

---

## 🌟 What It Does

Global Scholarship Scout **crawls authoritative scholarship portals worldwide**, normalizes heterogeneous data into a unified schema, stores it in **SQLite + FTS5**, and uses **LLM intelligence** (your own API key) to rank, filter, and explain the best-fit opportunities for each individual user profile.

| Feature | Description |
|---------|-------------|
| 🕸️ **Multi-Source Crawling** | 12 Tier-1 portals + QS Top 100 universities via crawl4ai |
| 🔍 **Full-Text + Semantic Search** | FTS5 keyword search + ChromaDB vector similarity (hybrid RRF) |
| 🤖 **LLM-Powered Intelligence** | Natural language queries, eligibility checking, ranking (Claude/GPT-4o/Gemini/Ollama) |
| 📊 **8-Filter Search Engine** | Level, field, country, funding, deadline, GPA, IELTS, TOEFL |
| 👤 **User Profiles** | Personalized matching with saved scholarships & deadline alerts |
| 🖥️ **3 Interfaces** | CLI (Typer+Rich), REST API (FastAPI), Web UI (Streamlit) |
| 🔄 **Scheduled Crawling** | APScheduler for daily/weekly automated re-crawls |
| 🧠 **Self-Improving** | Auto-updates knowledge base from ArXiv papers |

---

## 🏗️ Architecture

`
┌─────────────────────────────────────────────────────────┐
│                  USER INTERFACE LAYER                    │
│         CLI (Typer+Rich) · REST API · Streamlit          │
└──────────────────────────┬──────────────────────────────┘
                           │  query + profile + API key
┌──────────────────────────▼──────────────────────────────┐
│                  LLM INTELLIGENCE LAYER                  │
│  Query Parser → Structured Filters                       │
│  Eligibility Scorer (profile × scholarship requirements) │
│  Result Ranker & Summarizer                              │
│  Provider: Claude / GPT-4o / Gemini / Ollama            │
└──────────────────────────┬──────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│                  SEARCH ENGINE LAYER                     │
│  SQLite FTS5 (keyword + structured filter)               │
│  ChromaDB + all-MiniLM-L6-v2 (semantic, optional)      │
│  Multi-filter: level · field · country · deadline · GPA │
└──────────────────────────┬──────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│                    STORAGE LAYER                          │
│  SQLite: scholarships, sources, crawl_log, profiles       │
│  ChromaDB: embedding vectors (optional)                  │
└──────────────────────────┬──────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│                NORMALIZE / PARSE LAYER                   │
│  Field extractor · Language tagger · GPA/IELTS thresholds│
│  JSON schema validator · Dirty data quarantine           │
│  Deduplication (URL + content hash SHA-256)              │
└──────────────────────────┬──────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│                    CRAWLER LAYER                          │
│  crawl4ai async batch crawler + Playwright JS rendering  │
│  5 specific + 7 generic extractors · Rate limiting       │
│  APScheduler: daily/weekly per source                    │
└─────────────────────────────────────────────────────────┘
`

---

## ⚡ Quick Start

### Prerequisites

- **Python 3.11+** and [uv](https://github.com/astral-sh/uv) package manager
- **Playwright** for JS-rendered pages (installed automatically)

### Installation

```bash
# Clone the repository
git clone https://github.com/dungnotnull/global-scholarship-scout-agent.git
cd global-scholarship-scout

# Create virtual environment and install dependencies
uv venv --python 3.11
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/Mac

uv pip install -e ".[dev,web]"

# Install Playwright browsers
python -m playwright install chromium

# Configure environment
cp .env.example .env
# Edit .env — add your LLM API keys (optional for basic search)

# Initialize database and run tests
python -c "from src.storage.database import init_db; init_db()"
pytest tests/ -v
```

### First Crawl

```bash
# Crawl scholarship sources (populates the database)
python scripts/deep_crawl.py
```

### Search Scholarships

```bash
# CLI search
scout search "fully funded master scholarship in Germany" --funding full --level master --country DE

# Natural language query (requires LLM API key)
scout ask "find me PhD scholarships in data science in Europe"

# Check database status
scout status
```

### Launch Services

```bash
# REST API server (port 8000)
uvicorn src.api.main:app --reload

# Streamlit web UI (port 8501)
streamlit run src/ui/app.py

# Scheduler daemon (runs in foreground)
python -m src.scheduler.daemon

# Docker
docker-compose up
```

---

## 📁 Project Structure

```
global-scholarship-scout/
├── src/
│   ├── config.py                         # Settings from .env (pydantic-settings)
│   ├── api/
│   │   └── main.py                       # FastAPI REST API (9 endpoints)
│   ├── ui/
│   │   └── app.py                        # Streamlit Web UI
│   ├── scheduler/
│   │   └── daemon.py                     # APScheduler: daily/weekly crawl + alerts
│   ├── cli/
│   │   └── main.py                       # Typer CLI (8 commands)
│   ├── crawler/
│   │   ├── manager.py                    # CrawlerManager: async batch, dedup, quarantine
│   │   ├── extractors.py                 # 5 specific + 7 generic extractors (12 sources)
│   │   ├── detail_crawler.py             # Detail page: deadlines, eligibility, descriptions
│   │   └── source_registry.py            # SourceRegistry: JSON config, 12 sources
│   ├── normalizer/
│   │   ├── schemas.py                    # Pydantic v2 strict: Scholarship, UserProfile, SourceConfig
│   │   └── processor.py                  # Normalizer: field/tag/level detection, deadline parsing
│   ├── storage/
│   │   ├── database.py                   # SQLite: 6 tables + FTS5 + triggers
│   │   ├── manager.py                    # StorageManager: CRUD, search, export, profiles
│   │   └── models.py                     # UserProfile, SavedScholarship models
│   ├── search/
│   │   ├── filter_engine.py              # FTS5 + SQL WHERE (8 filter dimensions)
│   │   ├── alert_manager.py              # Deadline checking + email alerts
│   │   └── semantic.py                   # ChromaDB + all-MiniLM-L6-v2 + hybrid RRF
│   ├── llm/
│   │   ├── provider.py                   # 4 LLM providers + get_provider() factory
│   │   ├── token_tracker.py              # SQLite token logging + cost estimation
│   │   └── prompts/                      # parse_query, check_eligibility, rank, summarize
│   └── knowledge/
│       └── knowledge_updater.py           # ArXiv → SECOND-KNOWLEDGE-BRAIN.md
├── tests/                                # 94 tests passing
│   ├── test_schemas_and_db.py             # Schema + DB + FTS5 tests
│   ├── test_all_modules.py                # Normalizer, storage, filter, source tests
│   ├── test_api.py                         # FastAPI endpoint tests
│   ├── test_llm_providers.py              # LLM provider mock tests + token tracker
│   └── test_modules_extra.py              # Detail crawler, alert manager tests
├── scripts/
│   ├── validate_crawl.py                  # Crawl validation against 5 sources
│   └── deep_crawl.py                      # Deep crawl extraction (3 sources)
├── .github/workflows/ci.yml               # GitHub Actions CI
├── Dockerfile + docker-compose.yml
├── .env.example
├── pyproject.toml
└── data/
    ├── scholarships.db                    # SQLite database (58 seed records)
    └── sources.json                       # 12 source configurations
```

---

## 🔌 LLM Providers

| Provider | Default Model | Config Key | Notes |
|----------|--------------|------------|-------|
| 🟠 Anthropic Claude | claude-sonnet-4-6 | ANTHROPIC_API_KEY | User-supplied |
| 🟢 OpenAI GPT-4o | gpt-4o | OPENAI_API_KEY | User-supplied |
| 🔵 Google Gemini | gemini-1.5-pro | GOOGLE_API_KEY | User-supplied |
| 🟣 Local Ollama | llama3.2:3b | OLLAMA_BASE_URL | No key required |

Provider selection: LLM_PROVIDER=claude|openai|gemini|ollama in .env

---

## 🔍 Search Filters

| Filter | CLI Flag | Example |
|--------|----------|---------|
| Academic Level | --level | master, phd, achelor |
| Field of Study | --field | computer_science,data_science |
| Country | --country | DE,US,JP |
| Funding Type | --funding | ull, partial, 	uition_only |
| Deadline Window | --deadline | 90 (days) |
| Min Funding USD | --min-funding | 20000 |
| GPA Threshold | (via profile) | 3.5 |
| IELTS Score | (via profile) | 7.0 |

---

## 📡 REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | / | API info |
| GET | /scholarships | List with filters |
| POST | /scholarships/search | NL or structured search |
| GET | /scholarships/{id} | Scholarship detail |
| GET | /scholarships/{id}/eligibility | LLM eligibility check |
| POST | /profiles | Create user profile |
| GET | /profiles | List profiles |
| GET | /profiles/{id} | Get profile |
| GET | /status | Database status |
| GET | /export | Export JSON/CSV |

> Full interactive docs at /docs (Swagger UI) when running the API server.

---

## 🗃️ Database Schema

**6 tables** in SQLite with FTS5 full-text search:

| Table | Purpose |
|-------|---------|
| scholarships | Main scholarship records (25 fields) |
| scholarships_fts | FTS5 virtual table (title, description, eligibility, fields, tags) |
| sources | Crawl source registry (12 sources) |
| crawl_log | Crawl run history |
| quarantine | Records that failed validation |
| user_profiles | User profiles for matching |
| saved_scholarships | Bookmarked scholarships per profile |
| 	oken_usage | LLM API token usage + cost tracking |

---

## 🧪 Test Suite

**94 tests** across 5 test files, all passing:

```
pytest tests/ -v                    # Run all tests
pytest tests/ -v --tb=short        # Run with short tracebacks
pytest tests/ -k "test_api"        # Run only API tests
pytest tests/ -k "test_llm"        # Run only LLM provider tests
```

| Category | Count | Coverage |
|----------|-------|---------|
| Schema validation (Pydantic) | 14 | Scholarship, UserProfile, SourceConfig, CrawlLog |
| Database (SQLite + FTS5) | 5 | Tables, indexes, triggers, FTS5 search |
| Normalizer | 15 | Fields, tags, deadlines, language, GPA, funding |
| StorageManager | 3 | CRUD operations |
| FilterEngine | 2 | Keyword + structured search |
| SourceRegistry | 5 | Load, get, add, remove, update |
| AlertManager | 2 | Format alerts |
| Detail Crawler | 5 | Deadline, funding, eligibility extraction |
| FastAPI API | 11 | All 9+ endpoints |
| LLM Providers | 8 | Factory, mocked calls, cost estimation |
| Token Tracker | 4 | Logging, summary, cost calculation |

---

## 🐳 Docker Deployment

```bash
# Build and run all services
docker-compose up --build

# API available at http://localhost:8000
# Streamlit UI at http://localhost:8501
# Crawler runs as batch job
```

---

## 🔧 Configuration

All settings are configured via .env (copy from .env.example):

| Key | Default | Description |
|-----|---------|-------------|
| LLM_PROVIDER | claude | claude \| openai \| gemini \| ollama |
| ANTHROPIC_API_KEY | — | Required for Claude |
| OPENAI_API_KEY | — | Required for GPT-4o |
| GOOGLE_API_KEY | — | Required for Gemini |
| OLLAMA_BASE_URL | http://localhost:11434 | Local Ollama |
| DB_PATH | data/scholarships.db | SQLite database path |
| ENABLE_SEMANTIC_SEARCH | alse | Enable ChromaDB vector search |
| EMBEDDING_MODEL | sentence-transformers/all-MiniLM-L6-v2 | Embedding model |
| CRAWL_DELAY_SECONDS | 2 | Delay between requests |
| CRAWL_MAX_CONCURRENT | 3 | Max concurrent crawls |
| SCHEDULER_DAILY_HOUR | 3 | Hour for daily crawl (0-23) |
| ALERT_EMAIL_ENABLED | alse | Enable email alerts |

---

## 📊 Crawl Sources

### Tier 1 — Major Global Portals (12 sources)

| Source | URL | Extractor | Status |
|--------|-----|-----------|--------|
| Scholars4Dev | scholars4dev.com | Specific | ✅ Enabled |
| Opportunity Desk | opportunitydesk.org | Specific | ✅ Enabled |
| DAAD | daad.de | Specific | ✅ Enabled |
| Chevening | chevening.org | Specific | ✅ Enabled |
| StudyPortals | studyportals.com | Specific | ✅ Enabled |
| Fulbright | fulbrightprogram.org | Generic | ⏸ Disabled |
| MEXT | studyinjapan.go.jp | Generic | ⏸ Disabled |
| CSC | campuschina.org | Generic | ⏸ Disabled |
| Erasmus+ | erasmus-plus.ec.europa.eu | Generic | ⏸ Disabled |
| Commonwealth | cscuk.fcdo.gov.uk | Generic | ⏸ Disabled |
| ADB | adb.org | Generic | ⏸ Disabled |
| AAUW | aauw.org | Generic | ⏸ Disabled |

---

## 🎯 Scholarship Schema

Every record is normalized to a unified Pydantic v2 strict schema:

| Field | Type | Description |
|-------|------|-------------|
| id | SHA-256 | Canonical identifier (hash of source_url) |
| 	itle | str | Scholarship title |
| provider | str | Funding organization |
| source_url | str | Canonical URL |
| levels | enum | bachelor, master, phd, postdoc, short_course |
| ields | list[str] | Field tags (75+ canonical tags) |
| countries_of_study | list[str] | ISO-3166 alpha-2 |
| unding_type | enum | full, partial, tuition_only, stipend_only, travel |
| unding_amount_usd | int | USD amount |
| deadline | date | ISO-8601 |
| language_requirements | object | IELTS, TOEFL, Duolingo scores |
| gpa_requirement | float | 4.0 scale |
| description | str | Full description |
| eligibility_summary | str | Short eligibility |
| 	ags | list[str] | STEM, women-only, developing-countries, etc. |

---

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (git checkout -b feature/amazing-feature)
3. Commit your changes (git commit -m 'Add amazing feature')
4. Push to the branch (git push origin feature/amazing-feature)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<div align="center">

**Built with ❤️ by dungnotnull + Claude**

*Empowering students worldwide to find their perfect scholarship match*

</div>
