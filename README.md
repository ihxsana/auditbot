# 🩺 DB-Doctor: Autonomous Self-Healing Database Agent

> A multi-agent system that analyzes your database schema, detects architectural issues, generates SQL fixes, safely simulates them via dry-run, and iterates until the database is "healthy".

Built for **AMD Pervasive AI Developer Contest**

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                   ORCHESTRATOR                       │
│         (Loop: Observe → Analyze → Plan → Execute)  │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │ ANALYST  │→│ PLANNER  │→│ EXECUTOR │          │
│  │ Agent    │  │ Agent    │  │ Agent    │          │
│  │          │  │          │  │ (dry-run)│          │
│  └──────────┘  └──────────┘  └──────────┘          │
│       ↑                            │                 │
│       └────────────────────────────┘                 │
│              (loop if HIGH issues remain)            │
├─────────────────────────────────────────────────────┤
│         LLM Client (OpenRouter / Groq)              │
├─────────────────────────────────────────────────────┤
│  Database Layer (PostgreSQL / MySQL via SQLAlchemy) │
└─────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Clone & Setup

```bash
cd auditbot
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your API key and database URL
```

### 3. Run

```bash
streamlit run ui/app.py
```

Open browser at `http://localhost:8501`

---

## 🔧 LLM Provider Switching

DB-Doctor supports multiple LLM providers, switchable via **one env var**:

| Provider | Environment Variable | Use Case |
|----------|---------------------|----------|
| OpenRouter | `LLM_PROVIDER=openrouter` | Development (free tier) |
| Groq | `LLM_PROVIDER=groq` | Fast development |

---

## 📂 Project Structure

```
auditbot/
├── agents/
│   ├── analyst.py       # SchemaAnalystAgent — detects issues
│   ├── planner.py       # OptimizationPlannerAgent — generates SQL fixes
│   ├── executor.py      # ExecutionAgent — dry-run validation
│   └── orchestrator.py  # Loop controller + comparison
├── db/
│   ├── connector.py     # Database connection
│   └── extractor.py     # Schema DDL extraction
├── utils/
│   ├── llm_client.py    # Portable LLM client
│   └── parser.py        # Safe JSON parser
├── ui/
│   └── app.py           # Streamlit web interface
├── tests/
│   └── sample_schema.sql
├── .env.example
├── requirements.txt
└── README.md
```

---

## ✨ Key Features

- **True Agent Loop** — Not a single LLM call; multiple agents collaborate
- **Confidence Score** — Each issue has a 0-100% confidence rating
- **Impact Explanation** — Every fix explains "why this matters"
- **Before vs After** — Measurable improvement metrics
- **Dry-Run Only** — Safe simulation, no data destruction
- **Multi-Provider** — Switch LLM backends with one env var

---

## 📜 License

MIT

---

_DB-Doctor · AMD Pervasive AI Developer Contest · 2026_
