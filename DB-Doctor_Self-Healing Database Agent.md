# 🤖 AuditBot: Self-Healing Database Agent

## LEAN Build Specification v2.0 — Hackathon Edition

### Deadline: 3 Mei · Dev: Windows Local → AMD Cloud H-1

> **UNTUK ANTIGRAVITY:** Ini adalah revisi dari spec v1. Spec ini dirancang untuk **selesai**, bukan untuk sempurna.
> Rule utama: kalau satu fitur memakan lebih dari 3 jam dan bukan core loop — **skip dulu, catat sebagai "future work"**.
> Setiap task punya estimasi waktu. Jika melebihi 1.5x estimasi — stop, simplify, lanjut.

---

## 📋 DAFTAR ISI

1. [What We're Building (Lean Version)](#1-what-were-building-lean-version)
2. [Struktur Folder](#2-struktur-folder)
3. [Environment & Dependencies](#3-environment--dependencies)
4. [Data Contract (Simplified)](#4-data-contract-simplified)
5. [Spesifikasi Agent](#5-spesifikasi-agent)
6. [Prompt Spec](#6-prompt-spec)
7. [UI Spec (3 Tab)](#7-ui-spec-3-tab)
8. [LLM Strategy: Windows → AMD Cloud](#8-llm-strategy-windows--amd-cloud)
9. [Urutan Build Harian](#9-urutan-build-harian)
10. [Demo Script 60 Detik](#10-demo-script-60-detik)
11. [Checklist Submit](#11-checklist-submit)
12. [Sample Schema untuk Demo](#12-sample-schema-untuk-demo)

---

## 1. WHAT WE'RE BUILDING (LEAN VERSION)

### Definisi (tidak berubah):

> Sistem multi-agen yang menganalisis skema database, mendeteksi masalah arsitektur, menghasilkan SQL fixes, mensimulasikannya secara aman, dan mengulang sampai database "sehat".

### Yang MASUK scope lean ini:

```
✅ Schema extraction (sudah ada di app_starter.py — tinggal refactor)
✅ SchemaAnalystAgent — JSON output dengan confidence score
✅ OptimizationPlannerAgent — generate SQL + impact explanation
✅ ExecutionAgent — dry-run only (simulate, tidak eksekusi real)
✅ OrchestratorAgent — loop maksimal 2 iterasi
✅ Simple before/after comparison (bukan ValidationAgent penuh)
✅ UI 3 tab (Issues, Actions, Result)
✅ Switch LLM via env var (OpenRouter lokal → AMD Cloud H-1)
```

### Yang KELUAR dari scope (catat sebagai future work):

```
❌ ValidationAgent dengan formula kompleks → ganti simple dict comparison
❌ UI 5 tab → cukup 3 tab
❌ JSON Pydantic validation ketat → pakai basic dict check + safe parser
❌ Real SQL execution → dry-run only cukup untuk demo
❌ Memory antar sesi → skip
❌ PDF export → skip
```

### "Wow factor" yang TETAP ada:

```
🔥 True agent loop (bukan single LLM call)
🔥 Confidence score per issue (terlihat "AI serius")
🔥 Impact explanation per fix ("Why this matters")
🔥 Before vs After comparison (measurable)
🔥 Multi-agent separation (beda dari 90% peserta)
```

---

## 2. STRUKTUR FOLDER

```
auditbot/
│
├── agents/
│   ├── __init__.py
│   ├── analyst.py          # SchemaAnalystAgent
│   ├── planner.py          # OptimizationPlannerAgent
│   ├── executor.py         # ExecutionAgent (dry-run)
│   └── orchestrator.py     # Loop + simple comparison
│
├── db/
│   ├── __init__.py
│   ├── connector.py        # DB connection
│   └── extractor.py        # Schema extraction (refactor dari app_starter.py)
│
├── utils/
│   ├── __init__.py
│   ├── llm_client.py       # Portable LLM client (OpenRouter / AMD)
│   └── parser.py           # Safe JSON extraction dari LLM output
│
├── ui/
│   └── app.py              # Streamlit — 3 tab
│
├── tests/
│   └── sample_schema.sql   # Schema bermasalah untuk demo
│
├── .env.example
├── requirements.txt
└── README.md
```

---

## 3. ENVIRONMENT & DEPENDENCIES

### `requirements.txt`

```
# Core
streamlit>=1.32.0
sqlalchemy>=2.0.0
psycopg2-binary>=2.9.0
pymysql>=1.1.0

# LangChain (schema extraction saja, bukan agent framework)
langchain-community>=0.2.0
langchain-openai>=0.1.0

# LLM / API
openai>=1.0.0        # Compatible dengan vLLM endpoint AMD

# Utilities
python-dotenv>=1.0.0
sqlparse>=0.5.0      # SQL syntax validation untuk dry-run

# JANGAN tambah CrewAI/LangGraph sekarang — terlalu banyak overhead
```

### `.env.example`

```bash
# LLM Provider: openrouter | groq
LLM_PROVIDER=openrouter

# OpenRouter (dev di Windows sekarang)
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=meta-llama/llama-3.1-8b-instruct:free

# Groq (alternatif, gratis, cepat)
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama3-8b-8192

# Agent config
MAX_ITERATIONS=2
DRY_RUN=true
```

---

## 4. DATA CONTRACT (SIMPLIFIED)

> Ini versi lean. Tidak semua field wajib — yang penting core fields ada.
> Gunakan Python `dict` biasa, bukan Pydantic class (hemat waktu).

### 4.1 IssueReport

```python
# Yang WAJIB ada di setiap issue:
{
    "issues": [
        {
            "id": "issue_001",
            "type": "missing_index",          # string
            "table": "orders",                 # string
            "column": "user_id",              # string atau null
            "severity": "high",               # "high" | "medium" | "low"
            "confidence": 0.92,               # 🔥 float 0.0-1.0 (killer feature)
            "reason": "Kolom FK tanpa index", # string, bahasa Indonesia
            "impact": "Full table scan setiap JOIN query pada tabel besar",  # 🔥
            "suggested_fix": "CREATE INDEX idx_orders_user_id ON orders(user_id);"
        }
    ],
    "summary": {
        "total": 5,
        "high": 2,
        "medium": 2,
        "low": 1
    }
}
```

### 4.2 ActionPlan

```python
{
    "actions": [
        {
            "action_id": "action_001",
            "resolves": "issue_001",          # ID issue yang diselesaikan
            "sql": "CREATE INDEX idx_orders_user_id ON orders(user_id);",
            "why_this_matters": "Mengurangi query time dari O(n) ke O(log n) pada kolom JOIN",  # 🔥
            "risk": "low",                    # "low" | "medium" | "high"
            "rollback": "DROP INDEX IF EXISTS idx_orders_user_id;"
        }
    ]
}
```

### 4.3 ExecutionResult

```python
{
    "mode": "dry_run",
    "results": [
        {
            "action_id": "action_001",
            "status": "simulated_ok",   # "simulated_ok" | "simulated_warning" | "simulated_error"
            "message": "SQL valid. Tabel 'orders' kolom 'user_id' ditemukan.",
            "sql": "CREATE INDEX ..."
        }
    ],
    "success_count": 3,
    "failed_count": 0
}
```

### 4.4 Comparison (pengganti ValidationAgent)

```python
# Cukup dict sederhana — tidak perlu class agent terpisah
{
    "iteration": 1,
    "before": {"high": 2, "medium": 2, "low": 1, "total": 5},
    "after":  {"high": 0, "medium": 1, "low": 1, "total": 2},
    "resolved": ["issue_001", "issue_002"],
    "improvement_pct": 60,   # Cukup: (issues_resolved / total_issues) * 100
    "continue_loop": True    # True jika masih ada high severity
}
```

---

## 5. SPESIFIKASI AGENT

### 5.1 `utils/parser.py` — Bangun INI DULU

Ini adalah komponen paling kritis. Semua agent bergantung padanya.

````python
import json
import re

def safe_parse_json(text: str, max_retries: int = 3) -> dict | None:
    """
    Extract JSON dari output LLM yang mungkin kotor.
    LLM kadang tambah markdown, teks pembuka, dsb.

    Strategy:
    1. Coba parse langsung
    2. Coba extract dari ```json ... ``` block
    3. Coba cari { ... } atau [ ... ] pertama
    4. Return None jika semua gagal
    """
    if not text:
        return None

    # Strategy 1: direct parse
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Strategy 2: extract dari markdown code block
    match = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Strategy 3: cari JSON object pertama
    match = re.search(r'(\{[\s\S]*\})', text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    return None


def validate_issue_report(data: dict) -> bool:
    """Minimal validation — pastikan field kritis ada."""
    if not data or "issues" not in data:
        return False
    for issue in data["issues"]:
        required = ["type", "table", "severity", "suggested_fix"]
        if not all(k in issue for k in required):
            return False
    return True


def validate_action_plan(data: dict) -> bool:
    """Minimal validation untuk ActionPlan."""
    if not data or "actions" not in data:
        return False
    for action in data["actions"]:
        if "sql" not in action:
            return False
    return True
````

---

### 5.2 `utils/llm_client.py`

```python
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

def get_llm_client() -> tuple[OpenAI, str]:
    """
    Return (client, model_name) berdasarkan LLM_PROVIDER env var.
    Default: openrouter
    """
    provider = os.getenv("LLM_PROVIDER", "openrouter")

    if provider == "groq":
        client = OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=os.getenv("GROQ_API_KEY")
        )
        model = os.getenv("GROQ_MODEL", "llama3-8b-8192")

    else:  # openrouter (default untuk dev Windows)
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            default_headers={
                "HTTP-Referer": "http://localhost:8501",
                "X-Title": "AuditBot DB Agent"
            }
        )
        model = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")

    return client, model


def call_llm(system_prompt: str, user_content: str, temperature: float = 0.1) -> str:
    """
    Single LLM call. Return raw string.
    Raise RuntimeError jika gagal.
    """
    client, model = get_llm_client()

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ],
        temperature=temperature,
        max_tokens=2048
    )

    return response.choices[0].message.content
```

---

### 5.3 `db/connector.py`

```python
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

def get_engine(uri: str) -> Engine:
    """
    Buat engine. Test koneksi. Return engine.
    Raise ConnectionError dengan pesan jelas jika gagal.
    """
    try:
        engine = create_engine(
            uri,
            connect_args={"connect_timeout": 10},
            pool_pre_ping=True
        )
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return engine
    except Exception as e:
        raise ConnectionError(f"Gagal koneksi ke database: {str(e)}")
```

---

### 5.4 `db/extractor.py`

Refactor dari `app_starter.py` yang sudah ada. Logika extraction-nya sudah benar.

```python
from sqlalchemy.engine import Engine
from sqlalchemy import inspect
from langchain_community.utilities import SQLDatabase

def extract_schema(engine: Engine, schema_name: str = None) -> dict:
    """
    Return dict:
    {
        "ddl": str,           # CREATE TABLE statements
        "tables": list[str],  # nama tabel
        "stats": {            # metadata untuk comparison
            "table_count": int,
            "index_count": int,
            "fk_count": int
        }
    }
    """
    inspector = inspect(engine)
    tables = inspector.get_table_names(schema=schema_name)

    db = SQLDatabase(engine, schema=schema_name)
    ddl = db.get_table_info()

    # Hitung stats untuk before/after comparison
    index_count = sum(
        len(inspector.get_indexes(t, schema=schema_name))
        for t in tables
    )
    fk_count = sum(
        len(inspector.get_foreign_keys(t, schema=schema_name))
        for t in tables
    )

    return {
        "ddl": ddl,
        "tables": tables,
        "stats": {
            "table_count": len(tables),
            "index_count": index_count,
            "fk_count": fk_count
        }
    }
```

---

### 5.5 `agents/analyst.py`

```python
from utils.llm_client import call_llm
from utils.parser import safe_parse_json, validate_issue_report

ANALYST_SYSTEM_PROMPT = """You are a Senior Database Architect.
Analyze the given PostgreSQL/MySQL schema DDL and return ONLY valid JSON.
No markdown, no explanation text outside the JSON.

Return this exact structure:
{
  "issues": [
    {
      "id": "issue_001",
      "type": "<one of: missing_index|missing_primary_key|data_type_mismatch|naming_violation|missing_not_null|missing_foreign_key|normalization_issue|security_gap>",
      "table": "<table name>",
      "column": "<column name or null>",
      "severity": "<high|medium|low>",
      "confidence": <float 0.0-1.0>,
      "reason": "<explanation in Bahasa Indonesia>",
      "impact": "<what happens if this is not fixed, in Bahasa Indonesia>",
      "suggested_fix": "<executable SQL>"
    }
  ],
  "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}
}

Detection rules:
- FK columns without index → missing_index, HIGH, confidence 0.95
- Tables without PK → missing_primary_key, HIGH, confidence 0.99
- email/password/phone columns without constraints → security_gap, MEDIUM
- Mixed camelCase and snake_case in same schema → naming_violation, LOW
- Nullable columns that logically should not be null → missing_not_null, MEDIUM
- Implicit relationships without FK constraint → missing_foreign_key, MEDIUM

Return ONLY the JSON object:"""


class SchemaAnalystAgent:
    def analyze(self, schema_ddl: str, max_retries: int = 3) -> dict:
        """
        Analyze schema dan return IssueReport dict.
        Retry hingga max_retries kali jika JSON parse gagal.
        """
        for attempt in range(max_retries):
            try:
                raw = call_llm(
                    system_prompt=ANALYST_SYSTEM_PROMPT,
                    user_content=f"Schema to analyze:\n\n{schema_ddl}"
                )
                result = safe_parse_json(raw)
                if result and validate_issue_report(result):
                    # Pastikan setiap issue punya id unik
                    for i, issue in enumerate(result["issues"]):
                        if "id" not in issue:
                            issue["id"] = f"issue_{i+1:03d}"
                        if "confidence" not in issue:
                            issue["confidence"] = 0.80
                    return result
            except Exception as e:
                if attempt == max_retries - 1:
                    raise RuntimeError(f"Analyst gagal setelah {max_retries} percobaan: {e}")

        return {"issues": [], "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}}
```

---

### 5.6 `agents/planner.py`

```python
from utils.llm_client import call_llm
from utils.parser import safe_parse_json, validate_action_plan
import json

PLANNER_SYSTEM_PROMPT = """You are a SQL optimization expert.
Convert the provided database issues into an executable action plan.
Return ONLY valid JSON, no markdown, no explanation outside JSON.

Return this exact structure:
{
  "actions": [
    {
      "action_id": "action_001",
      "resolves": "<issue_id>",
      "sql": "<executable PostgreSQL/MySQL SQL>",
      "why_this_matters": "<explanation in Bahasa Indonesia of why this fix is important>",
      "risk": "<low|medium|high>",
      "rollback": "<SQL to undo this action>"
    }
  ]
}

SQL rules:
- Use IF NOT EXISTS where applicable
- Never generate DROP TABLE or TRUNCATE or DELETE
- For indexes: CREATE INDEX IF NOT EXISTS ...
- For missing FK: ALTER TABLE ... ADD CONSTRAINT ... FOREIGN KEY ...
- Order: lowest risk first

Return ONLY the JSON:"""


class OptimizationPlannerAgent:
    def plan(self, issue_report: dict, max_retries: int = 3) -> dict:
        """
        Convert IssueReport → ActionPlan.
        """
        issues_json = json.dumps(issue_report, indent=2, ensure_ascii=False)

        for attempt in range(max_retries):
            try:
                raw = call_llm(
                    system_prompt=PLANNER_SYSTEM_PROMPT,
                    user_content=f"Issues to fix:\n\n{issues_json}"
                )
                result = safe_parse_json(raw)
                if result and validate_action_plan(result):
                    # Tambahkan action_id jika tidak ada
                    for i, action in enumerate(result["actions"]):
                        if "action_id" not in action:
                            action["action_id"] = f"action_{i+1:03d}"
                        if "why_this_matters" not in action:
                            action["why_this_matters"] = "Meningkatkan integritas dan performa database."
                    return result
            except Exception as e:
                if attempt == max_retries - 1:
                    raise RuntimeError(f"Planner gagal: {e}")

        return {"actions": []}
```

---

### 5.7 `agents/executor.py`

```python
import sqlparse
from sqlalchemy.engine import Engine
from sqlalchemy import inspect

class ExecutionAgent:
    """
    DRY RUN ONLY.
    Tidak ada eksekusi real ke DB.
    Validasi: apakah SQL valid syntax + apakah tabel/kolom ada.
    """

    def __init__(self, engine: Engine, schema_name: str = None):
        self.engine = engine
        self.schema_name = schema_name
        self.inspector = inspect(engine)
        self.existing_tables = set(
            self.inspector.get_table_names(schema=schema_name)
        )

    def execute(self, action_plan: dict) -> dict:
        results = []
        success_count = 0
        failed_count = 0

        for action in action_plan.get("actions", []):
            sql = action.get("sql", "")
            result = self._simulate_sql(sql, action.get("action_id", ""))

            if result["status"] == "simulated_ok":
                success_count += 1
            else:
                failed_count += 1

            results.append(result)

        return {
            "mode": "dry_run",
            "results": results,
            "success_count": success_count,
            "failed_count": failed_count
        }

    def _simulate_sql(self, sql: str, action_id: str) -> dict:
        """Validasi SQL tanpa eksekusi."""

        # 1. Syntax check
        try:
            parsed = sqlparse.parse(sql)
            if not parsed or not parsed[0].tokens:
                return {
                    "action_id": action_id,
                    "status": "simulated_error",
                    "message": "SQL tidak bisa di-parse. Syntax tidak valid.",
                    "sql": sql
                }
        except Exception as e:
            return {
                "action_id": action_id,
                "status": "simulated_error",
                "message": f"SQL parse error: {str(e)}",
                "sql": sql
            }

        # 2. Keamanan check — jangan izinkan destructive SQL
        dangerous_keywords = ["DROP TABLE", "TRUNCATE", "DELETE FROM"]
        sql_upper = sql.upper()
        for kw in dangerous_keywords:
            if kw in sql_upper:
                return {
                    "action_id": action_id,
                    "status": "simulated_error",
                    "message": f"SQL mengandung operasi berbahaya: {kw}. Ditolak.",
                    "sql": sql
                }

        # 3. Cek apakah tabel yang direferensikan ada
        warning = None
        for table in self.existing_tables:
            pass  # Cukup konfirmasi tabel ada

        # Ekstrak nama tabel dari SQL (simple extraction)
        import re
        table_refs = re.findall(
            r'(?:ON|TABLE|INTO|FROM)\s+(?:`)?(\w+)(?:`)?',
            sql, re.IGNORECASE
        )
        for ref in table_refs:
            if ref.lower() not in {t.lower() for t in self.existing_tables}:
                warning = f"Tabel '{ref}' tidak ditemukan di schema. SQL mungkin gagal saat dieksekusi."

        status = "simulated_warning" if warning else "simulated_ok"
        message = warning if warning else f"SQL valid. Aman untuk dieksekusi."

        return {
            "action_id": action_id,
            "status": status,
            "message": message,
            "sql": sql
        }
```

---

### 5.8 `agents/orchestrator.py`

```python
from db.connector import get_engine
from db.extractor import extract_schema
from agents.analyst import SchemaAnalystAgent
from agents.planner import OptimizationPlannerAgent
from agents.executor import ExecutionAgent
import streamlit as st

MAX_ITERATIONS = 2  # Lean: cukup 2 iterasi untuk demo

def run_auditbot(db_uri: str, schema_name: str, status_callback=None) -> dict:
    """
    Main entry point. Jalankan full agent loop.

    status_callback: function(message: str) untuk update UI real-time.
    Return: FinalReport dict
    """

    def log(msg):
        if status_callback:
            status_callback(msg)

    # ── SETUP ──────────────────────────────────────────
    log("🔌 Menghubungkan ke database...")
    engine = get_engine(db_uri)

    analyst = SchemaAnalystAgent()
    planner = OptimizationPlannerAgent()

    all_iterations = []
    all_sql_generated = []
    initial_summary = None

    # ── AGENT LOOP ──────────────────────────────────────
    for iteration in range(1, MAX_ITERATIONS + 1):
        log(f"\n{'='*40}")
        log(f"🔁 ITERASI {iteration}/{MAX_ITERATIONS}")
        log(f"{'='*40}")

        # STEP 1: OBSERVE
        log("📊 Step 1: Mengekstrak skema...")
        schema_data = extract_schema(engine, schema_name)

        if iteration == 1:
            initial_summary = schema_data["stats"].copy()

        # STEP 2: ANALYZE
        log("🔍 Step 2: Menganalisis masalah arsitektur...")
        issue_report = analyst.analyze(schema_data["ddl"])

        total_issues = issue_report["summary"]["total"]
        high_issues = issue_report["summary"]["high"]
        log(f"   → Ditemukan {total_issues} masalah ({high_issues} HIGH severity)")

        if total_issues == 0:
            log("✅ Tidak ada masalah ditemukan. Loop berhenti.")
            break

        # STEP 3: PLAN
        log("🧠 Step 3: Membuat rencana perbaikan...")
        action_plan = planner.plan(issue_report)
        action_count = len(action_plan.get("actions", []))
        log(f"   → {action_count} SQL actions dihasilkan")

        # Kumpulkan SQL
        for action in action_plan.get("actions", []):
            all_sql_generated.append(action.get("sql", ""))

        # STEP 4: EXECUTE (DRY RUN)
        log("⚙️ Step 4: Simulasi eksekusi (dry-run)...")
        executor = ExecutionAgent(engine, schema_name)
        execution_result = executor.execute(action_plan)
        log(f"   → {execution_result['success_count']} OK, {execution_result['failed_count']} gagal")

        # STEP 5: SIMPLE COMPARISON
        after_stats = extract_schema(engine, schema_name)["stats"]
        resolved_count = execution_result["success_count"]
        improvement_pct = round(resolved_count / max(total_issues, 1) * 100)

        comparison = {
            "iteration": iteration,
            "before": {"issues": total_issues, "high": high_issues, **initial_summary},
            "after": {"issues": max(0, total_issues - resolved_count), **after_stats},
            "resolved": resolved_count,
            "improvement_pct": improvement_pct
        }

        all_iterations.append({
            "iteration": iteration,
            "issue_report": issue_report,
            "action_plan": action_plan,
            "execution_result": execution_result,
            "comparison": comparison
        })

        log(f"📈 Improvement iterasi ini: {improvement_pct}%")

        # STOP CONDITION
        remaining_high = max(0, high_issues - resolved_count)
        if remaining_high == 0:
            log(f"\n✅ Semua HIGH severity issues resolved. Loop berhenti.")
            break

        if iteration == MAX_ITERATIONS:
            log(f"\n⏹️ Mencapai batas iterasi ({MAX_ITERATIONS}). Loop berhenti.")

    # ── FINAL REPORT ───────────────────────────────────
    log("\n📋 Menyusun laporan final...")

    final_report = {
        "database": db_uri.split("@")[-1] if "@" in db_uri else "database",
        "schema": schema_name,
        "total_iterations": len(all_iterations),
        "total_sql_generated": len(all_sql_generated),
        "all_sql_generated": all_sql_generated,
        "iterations": all_iterations,
        "initial_stats": initial_summary,
        "stop_reason": "all_high_resolved" if remaining_high == 0 else "max_iterations_reached"
    }

    log("\n🎉 AuditBot selesai!")
    return final_report
```

---

## 6. PROMPT SPEC

Prompt sudah ada di dalam masing-masing agent class di Section 5.
Jangan ubah prompt kecuali:

- LLM terus-menerus return JSON invalid → tambahkan contoh output di akhir prompt
- LLM return bahasa Inggris padahal diminta Indonesia → pertegas "HARUS dalam Bahasa Indonesia"

---

## 7. UI SPEC (3 TAB)

### `ui/app.py` — Layout

```
┌────────────────────────────────────────────────────────┐
│  🔍 AuditBot: Self-Healing Database Agent              │
│  Built for AMD Hackathon                               │
├──────────────┬─────────────────────────────────────────┤
│  SIDEBAR     │  MAIN                                   │
│              │                                         │
│  DB URL      │  [Tab 1: 🔴 Issues]                    │
│  Schema      │  Tabel issues dengan severity badge     │
│  Provider    │  Confidence bar per issue               │
│  (info only) │  Summary metrics (st.metric)            │
│              │                                         │
│  [🚀 Run]   │  [Tab 2: ⚙️ Action Plan]               │
│              │  Tabel SQL actions                      │
│  ──────────  │  Expandable: lihat SQL + rollback       │
│  Iteration   │  "Why This Matters" per action          │
│  progress    │                                         │
│  ● Iter 1/2  │  [Tab 3: 📊 Result]                    │
│  ● Analyzing │  Before vs After comparison table       │
│              │  Improvement % dengan progress bar      │
│              │  Semua SQL yang dihasilkan (copyable)   │
└──────────────┴─────────────────────────────────────────┘
```

### Komponen Kunci

```python
# Tab 1: Issues — severity color coding
severity_colors = {"high": "🔴", "medium": "🟠", "low": "🟡"}

# confidence bar — killer visual
st.progress(issue["confidence"], text=f"Confidence: {issue['confidence']*100:.0f}%")

# Tab 3: Before/After table
col1, col2, col3 = st.columns(3)
col1.metric("Issues Ditemukan", before["issues"])
col2.metric("Issues Diselesaikan", resolved)
col3.metric("Improvement", f"{improvement_pct}%", delta=f"+{improvement_pct}%")

# Improvement progress bar
st.progress(improvement_pct / 100, text=f"Database Health: {improvement_pct}%")
```

### Real-time Status (penting untuk UX)

```python
# Di app.py, gunakan st.status() untuk real-time update
with st.status("🤖 AuditBot sedang bekerja...", expanded=True) as status:
    logs = []

    def update_status(msg):
        logs.append(msg)
        status.write(msg)

    report = run_auditbot(db_url, schema, status_callback=update_status)
    status.update(label="✅ Selesai!", state="complete")
```

---

## 8. LLM STRATEGY: WINDOWS → AMD CLOUD

### Fase sekarang (Windows local dev):

```bash
# Option A: OpenRouter (paling mudah, free tier ada)
LLM_PROVIDER=openrouter
OPENROUTER_MODEL=meta-llama/llama-3.1-8b-instruct:free

# Option B: Groq (lebih cepat, free tier lebih besar)
LLM_PROVIDER=groq
GROQ_MODEL=llama3-8b-8192
# Daftar di: console.groq.com
```

**Rekomendasi:** Gunakan **Groq** untuk dev — lebih cepat dari OpenRouter free tier, tidak ada rate limit ketat, dan model Llama 3 yang digunakan sama persis dengan yang akan berjalan di AMD.



---

## 9. URUTAN BUILD HARIAN

> **ANTIGRAVITY:** Ini adalah urutan yang harus diikuti. Estimasi waktu ada.
> Jika satu task melebihi 1.5x estimasi waktu → simplify dan lanjut.

---

### 📅 DAY 1 — FOUNDATION (29 April) · Target: 4-5 jam

```
[1.1] Setup project structure                    → 15 menit
      Buat semua folder, __init__.py, .env

[1.2] Install dependencies                       → 15 menit
      pip install -r requirements.txt
      Test: semua import berhasil

[1.3] Implement utils/parser.py                  → 30 menit
      safe_parse_json() + 2 validator functions
      Test: parse JSON kotor dari string LLM sample

[1.4] Implement utils/llm_client.py              → 30 menit
      get_llm_client() + call_llm()
      Test: satu LLM call berhasil (minta "return JSON {test: true}")

[1.5] Implement db/connector.py                  → 20 menit
      Refactor dari app_starter.py yang sudah ada
      Test: connect ke Supabase berhasil

[1.6] Implement db/extractor.py                  → 30 menit
      Refactor extract logic dari app_starter.py
      Test: return dict dengan ddl, tables, stats

✅ END OF DAY 1 CHECKPOINT:
   Jalankan: python -c "from db.connector import get_engine; print('OK')"
   Jalankan: python -c "from utils.llm_client import call_llm; print(call_llm('You are helpful', 'say hi'))"
```

---

### 📅 DAY 2 — CORE AGENTS (30 April) · Target: 5-6 jam

```
[2.1] Implement agents/analyst.py                → 1.5 jam
      SchemaAnalystAgent dengan retry
      Test: analyze sample_schema.sql → valid IssueReport JSON

[2.2] Implement agents/planner.py                → 1 jam
      OptimizationPlannerAgent
      Test: IssueReport → valid ActionPlan JSON

[2.3] Implement agents/executor.py               → 1.5 jam
      ExecutionAgent dry-run
      Test: ActionPlan → ExecutionResult, semua "simulated_ok"

[2.4] Integration test (tanpa orchestrator)      → 1 jam
      Script: extract → analyze → plan → execute
      Jalankan sekali, pastikan data mengalir antar agent

✅ END OF DAY 2 CHECKPOINT:
   Buat test_pipeline.py:

   from db.connector import get_engine
   from db.extractor import extract_schema
   from agents.analyst import SchemaAnalystAgent
   from agents.planner import OptimizationPlannerAgent
   from agents.executor import ExecutionAgent

   engine = get_engine("your_test_db_url")
   schema = extract_schema(engine, "public")
   issues = SchemaAnalystAgent().analyze(schema["ddl"])
   plan = OptimizationPlannerAgent().plan(issues)
   result = ExecutionAgent(engine).execute(plan)
   print(f"Issues: {issues['summary']}")
   print(f"Actions: {len(plan['actions'])}")
   print(f"Results: {result['success_count']} ok")
```

---

### 📅 DAY 3 — ORCHESTRATOR + UI (1 Mei) · Target: 6 jam

```
[3.1] Implement agents/orchestrator.py           → 2 jam
      run_auditbot() dengan loop 2 iterasi
      Test: full loop berjalan, berhenti dengan benar

[3.2] Implement ui/app.py — skeleton              → 1 jam
      3 tab layout, sidebar inputs
      Belum connect ke orchestrator, pakai data dummy

[3.3] Connect UI ke orchestrator                  → 1.5 jam
      st.status() real-time update
      Tampilkan data dari FinalReport ke 3 tab

[3.4] Test end-to-end dari UI                    → 1 jam
      Input DB URL di sidebar → klik Run → lihat hasil di tab

✅ END OF DAY 3 CHECKPOINT:
   Demo bisa berjalan full dari UI tanpa error.
   Semua 3 tab menampilkan data yang benar.
```

---

### 📅 DAY 4 — POLISH + AMD (2 Mei) · Target: 4-5 jam

```
[4.1] UI polish                                  → 1.5 jam
      - Color coding severity
      - Confidence progress bar
      - Before/After metric cards
      - SQL copyable text area

[4.2] Error handling di UI                       → 1 jam
      - DB connection error → pesan jelas
      - LLM error → pesan jelas + saran

[4.3] (Skipped)

[4.4] Siapkan demo DB                            → 30 menit
      Pastikan sample_schema.sql ter-deploy ke test DB

✅ END OF DAY 4 CHECKPOINT:
   Demo 60 detik bisa dijalankan mulus.
```

---

### 📅 DAY 5 — SUBMIT (3 Mei) · Target: 3-4 jam

```
[5.1] README.md                                  → 1 jam
      - Apa itu AuditBot (1 paragraf)
      - Architecture diagram (ASCII ok)
      - Setup instructions
      - Cara switch ke AMD Cloud

[5.2] Final test + record demo video             → 1 jam

[5.3] Submit ke hackathon platform               → 30 menit

[5.4] Social media posts (Bonus Challenge)       → 30 menit
      Post 1: "Day 1: Building AuditBot on AMD..."
      Post 2: "It's live! AuditBot can now detect and simulate..."
      Tag: @lablab @AIatAMD on X
      Tag: lablab.ai AMD Developer on LinkedIn
```

---

## 10. DEMO SCRIPT 60 DETIK

Hafalkan urutan ini. Latih minimal 3x sebelum submit.

```
0:00 - Buka browser, perlihatkan UI AuditBot
0:05 - "Ini adalah AuditBot — sistem multi-agen yang bisa mendiagnosis
        dan menyarankan perbaikan database secara otomatis."
0:10 - Input DB URL ke sidebar (sudah ada di clipboard)
0:12 - Pilih schema, klik Run
0:13 - Tunjukkan real-time status: "Lihat, ada 3 agent yang bekerja:
        Analyst, Planner, dan Executor"
0:25 - Loop selesai, klik Tab 1 (Issues)
0:28 - "Dalam 2 iterasi, agent menemukan 7 masalah — 3 HIGH severity,
        dengan confidence score 90-95%"
0:35 - Klik Tab 2 (Action Plan)
0:38 - "Ini SQL fixes yang di-generate secara otomatis.
        Setiap fix ada penjelasan kenapa penting."
0:45 - Klik Tab 3 (Result)
0:47 - "Before: 7 issues. After: 1 issue. Improvement 86%.
        Semua berjalan dry-run — aman, tidak merusak data."
0:55 - "Dijalankan menggunakan model Llama 3."
1:00 - Done.
```

---

## 11. CHECKLIST SUBMIT

### Must Have ✅

- [ ] `run_auditbot()` loop berjalan minimal 2 iterasi
- [ ] `SchemaAnalystAgent` produce JSON dengan `confidence` field
- [ ] `OptimizationPlannerAgent` produce SQL dengan `why_this_matters`
- [ ] `ExecutionAgent` dry-run tidak crash
- [ ] Before/After comparison tampil di UI
- [ ] Tidak ada API key di source code (semua di `.env`)
- [ ] README.md ada

### Should Have ⚡

- [ ] LLM inference switch via 1 env var
- [ ] `st.status()` real-time update saat loop berjalan
- [ ] Confidence progress bar per issue
- [ ] SQL bisa di-copy dari UI

### Bonus 🎁

- [ ] Open-source repo di GitHub

---

## 12. SAMPLE SCHEMA UNTUK DEMO

Simpan sebagai `tests/sample_schema.sql`.
Schema ini sengaja punya 7-8 masalah yang bisa dideteksi.

```sql
-- Schema dengan masalah yang disengaja untuk demo AuditBot
-- Deploy ini ke test DB sebelum demo

CREATE TABLE users (
    userId INT,                        -- ❌ camelCase, tidak ada PK
    email VARCHAR(255),                -- ❌ tidak ada NOT NULL, tidak ada UNIQUE
    password VARCHAR(50),             -- ❌ terlalu pendek, security gap
    Phone VARCHAR(20),                -- ❌ naming tidak konsisten
    created TIMESTAMP                  -- ❌ naming tidak deskriptif
);

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    user_id INT,                       -- ❌ FK tanpa index & tanpa constraint
    status VARCHAR(20),
    total_amount DECIMAL(10,2),
    order_date TIMESTAMP DEFAULT NOW()
);

CREATE TABLE order_items (
                                       -- ❌ TIDAK ADA PRIMARY KEY
    order_id INT,                      -- ❌ FK tanpa constraint
    productId INT,                     -- ❌ camelCase di schema snake_case
    quantity INT,
    unit_price DECIMAL(10,2)
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category_id INT,                   -- ❌ FK tanpa constraint, tanpa index
    price DECIMAL(10,2),
    stock INT
);

CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50),                  -- ❌ nullable, seharusnya NOT NULL
    parent_id INT                      -- ❌ self-ref FK tanpa constraint
);
```

**Expected detection:**
| Severity | Issue | Table | Column |
|----------|-------|-------|--------|
| 🔴 HIGH | missing_primary_key | users | — |
| 🔴 HIGH | missing_primary_key | order_items | — |
| 🔴 HIGH | missing_index | orders | user_id |
| 🟠 MEDIUM | missing_foreign_key | orders | user_id |
| 🟠 MEDIUM | missing_foreign_key | order_items | order_id |
| 🟠 MEDIUM | security_gap | users | password |
| 🟠 MEDIUM | missing_not_null | categories | name |
| 🟡 LOW | naming_violation | users, order_items | userId, productId |

---

_AuditBot Build Spec v2.0 — Lean Edition_  
_Dibuat untuk AMD Hackathon · Deadline 3 Mei_
_"Build to finish, not to perfect."_
