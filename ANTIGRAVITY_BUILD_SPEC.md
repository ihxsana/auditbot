# 🤖 ANTIGRAVITY — AUTONOMOUS SELF-HEALING DATABASE AGENT
## Full Build Specification v2.0
### AMD Hackathon · Deadline: 3 Mei 2025

> **UNTUK AI AGENT (ANTIGRAVITY):** Dokumen ini adalah sumber kebenaran tunggal untuk project ini.
> Baca seluruh spec sebelum menulis satu baris kode. Ikuti urutan implementasi secara ketat.
> Jangan improvisasi di luar scope yang tertulis di sini. Jika ada ambiguitas, tanyakan sebelum eksekusi.

---

## 📋 DAFTAR ISI

1. [Diagnosa Kode Saat Ini](#1-diagnosa-kode-saat-ini)
2. [Visi Akhir Project](#2-visi-akhir-project)
3. [Arsitektur Sistem](#3-arsitektur-sistem)
4. [Struktur Folder Final](#4-struktur-folder-final)
5. [Spesifikasi Setiap Modul](#5-spesifikasi-setiap-modul)
6. [Schema JSON Contract](#6-schema-json-contract)
7. [Prompt Engineering Spec](#7-prompt-engineering-spec)
8. [LLM Provider Switching](#8-llm-provider-switching)
9. [UI Specification (Streamlit)](#9-ui-specification-streamlit)
10. [Urutan Implementasi Harian](#10-urutan-implementasi-harian)
11. [Checklist Sebelum Submit](#11-checklist-sebelum-submit)
12. [Contoh Dataset Demo](#12-contoh-dataset-demo)

---

## 1. DIAGNOSA KODE SAAT INI

### ❌ Critical Issues di `app_starter.py`

| # | Masalah | Severity | Penjelasan |
|---|---------|----------|------------|
| 1 | **API key hardcoded di UI** | 🔴 CRITICAL | `value="sk-or-v1-..."` dalam `st.text_input`. Key bocor ke siapapun yang lihat source. |
| 2 | **Bukan agent — hanya satu LLM call** | 🔴 CRITICAL | Tidak ada loop, tidak ada planning, tidak ada action. Ini hanya "smart prompt wrapper". |
| 3 | **Output unstructured (Markdown bebas)** | 🔴 CRITICAL | Output teks tidak bisa diproses lebih lanjut oleh agen lain. |
| 4 | **Tidak ada SQL action generation** | 🔴 CRITICAL | AI cuma bisa "ngomong" masalahnya, tidak bisa menghasilkan fix. |
| 5 | **Tidak ada dry-run simulation** | 🟠 HIGH | Tanpa ini, project terlihat tidak production-ready. |
| 6 | **Tidak ada agent loop** | 🟠 HIGH | Tanpa loop: bukan agentic workflow, hanya pipeline satu arah. |
| 7 | **Model: Gemma via OpenRouter** | 🟡 MEDIUM | Menggunakan model open-source di OpenRouter/Groq. |
| 8 | **Semua logika dalam 1 file** | 🟡 MEDIUM | Tidak modular, tidak bisa ditest per komponen. |

### ✅ Yang Sudah Bagus (Pertahankan)

- SQLAlchemy connection + schema extraction → solid, pertahankan logikanya
- LangChain `SQLDatabase` untuk DDL extraction → efisien
- Streamlit sebagai UI → tepat untuk hackathon
- OS-agnostic design mindset → lanjutkan

---

## 2. VISI AKHIR PROJECT

### Nama: **AuditBot — Autonomous Self-Healing Database Agent**

### Definisi dalam satu kalimat:
> Sistem multi-agen yang secara otonom menganalisis skema database, mendeteksi masalah arsitektur & keamanan, menghasilkan SQL fixes, mensimulasikannya tanpa merusak data, mengevaluasi hasilnya, dan mengulang sampai database "sehat".

### Yang membedakan dari proyek lain:
1. **True agentic loop** — bukan pipeline satu arah
2. **Generates real SQL** — bukan rekomendasi teks
3. **Self-healing** — agent re-runs sampai masalah resolved
4. **Dry-run safe** — tidak merusak production DB
5. **Before/After comparison** — measurable improvement

---

## 3. ARSITEKTUR SISTEM

### 3.1 Agent Loop (INTI — WAJIB IMPLEMENT)

```
┌─────────────────────────────────────────────────────┐
│                    ENTRY POINT                      │
│              User provides DB URL                   │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│               ORCHESTRATOR AGENT                    │
│   • Koordinasi semua sub-agent                      │
│   • Manage iteration counter                        │
│   • Decide: CONTINUE LOOP or STOP                   │
└──┬──────────┬──────────┬──────────┬─────────────────┘
   │          │          │          │
   ▼          ▼          ▼          ▼
[STEP 1]  [STEP 2]  [STEP 3]  [STEP 4]  [STEP 5]
OBSERVE   ANALYZE    PLAN      ACT      VALIDATE
   │          │          │          │          │
   ▼          ▼          ▼          ▼          ▼
Schema    Issues     Action     Dry-run   Compare
 DDL      JSON       JSON       SQL log   Before/After
                                          │
                                          ▼
                                   Any HIGH severity
                                   issues remaining?
                                     │         │
                                    YES        NO
                                     │         │
                                  Loop+1    ✅ DONE
                                  (max 3)
```

### 3.2 Agent Responsibilities

```
SchemaAnalystAgent
├── Input  : DDL string (raw CREATE TABLE statements)
├── Output : IssueReport JSON
└── Tools  : read-only DB connection

OptimizationPlannerAgent  
├── Input  : IssueReport JSON
├── Output : ActionPlan JSON  
└── Tools  : none (pure reasoning)

ExecutionAgent
├── Input  : ActionPlan JSON + mode (dry/real)
├── Output : ExecutionResult JSON
└── Tools  : DB write connection (for real mode only)

ValidationAgent
├── Input  : ExecutionResult JSON + original schema
├── Output : ValidationReport JSON
└── Tools  : DB inspector

OrchestratorAgent
├── Input  : ValidationReport JSON + iteration count
├── Output : CONTINUE | STOP decision
└── Controls: entire loop
```

### 3.3 Data Flow

```
DB ──→ SchemaExtractor ──→ SchemaAnalystAgent
                                    │
                                    ▼ IssueReport (JSON)
                          OptimizationPlannerAgent
                                    │
                                    ▼ ActionPlan (JSON)
                              ExecutionAgent
                                    │
                                    ▼ ExecutionResult (JSON)
                             ValidationAgent
                                    │
                                    ▼ ValidationReport (JSON)
                            OrchestratorAgent
                                    │
                           ┌────────┴────────┐
                         STOP           CONTINUE (iter++)
                           │
                    Final Report (PDF/UI)
```

---

## 4. STRUKTUR FOLDER FINAL

```
auditbot/
│
├── agent_core/
│   ├── __init__.py
│   ├── analyst.py          # SchemaAnalystAgent
│   ├── planner.py          # OptimizationPlannerAgent
│   ├── executor.py         # ExecutionAgent
│   ├── validator.py        # ValidationAgent
│   └── orchestrator.py     # OrchestratorAgent + main loop
│
├── db/
│   ├── __init__.py
│   ├── connector.py        # DB connection + validation
│   └── schema_extractor.py # Extract DDL + metadata
│
├── utils/
│   ├── __init__.py
│   ├── logger.py           # Structured logging
│   ├── config.py           # Env vars, constants
│   └── json_parser.py      # Safe JSON extraction from LLM output
│
├── ui/
│   └── app.py              # Streamlit dashboard
│
├── tests/
│   ├── test_analyst.py
│   └── sample_schema.sql   # Test schema untuk demo
│
├── .env.example
├── requirements.txt
└── README.md
```

---

## 5. SPESIFIKASI SETIAP MODUL

### 5.1 `db/connector.py`

**Tujuan:** Buat koneksi database yang aman dan validasi akses.

```python
# Interface yang harus diimplementasikan:

def create_readonly_engine(uri: str) -> Engine:
    """
    Buat SQLAlchemy engine.
    WAJIB: Validasi bahwa koneksi berhasil sebelum return.
    WAJIB: Handle timeout (connect_args={"connect_timeout": 10})
    RAISE: ConnectionError jika gagal.
    """

def validate_connection(engine: Engine) -> tuple[bool, str]:
    """
    Test koneksi dengan SELECT 1.
    Return: (True, "OK") atau (False, error_message)
    """
```

**Catatan keamanan:**
- Jangan log URI yang mengandung password
- Gunakan `engine.dispose()` setelah selesai

---

### 5.2 `db/schema_extractor.py`

**Tujuan:** Extract DDL dan metadata tanpa query data sensitif.

```python
# Interface yang harus diimplementasikan:

def extract_schema(engine: Engine, schema_name: str = None) -> SchemaInfo:
    """
    Return SchemaInfo dataclass:
    {
        "tables": [...],
        "ddl": "CREATE TABLE ...",
        "table_count": int,
        "column_count": int,
        "index_count": int,
        "foreign_key_count": int
    }
    GUNAKAN: SQLAlchemy inspector (bukan raw SQL)
    JANGAN: Query isi data tabel
    """
```

---

### 5.3 `agent_core/analyst.py`

**Tujuan:** Analisis DDL dan hasilkan structured issues.

```python
class SchemaAnalystAgent:
    """
    RULE 1: Output HARUS valid JSON — tidak boleh ada teks di luar JSON
    RULE 2: Gunakan LLM temperature=0.1 (deterministik)
    RULE 3: Retry sampai 3x jika JSON parse gagal
    RULE 4: Setiap issue WAJIB punya: type, table, column (nullable), 
            severity, reason, suggested_fix
    
    Issue types yang WAJIB dideteksi:
    - missing_index         : kolom FK atau WHERE clause umum tanpa index
    - missing_primary_key   : tabel tanpa PK
    - data_type_mismatch    : FK dengan tipe berbeda (int vs varchar)
    - naming_violation      : nama kolom tidak konsisten (camelCase vs snake_case)
    - missing_not_null      : kolom kritikal yang nullable
    - missing_foreign_key   : relasi implisit tanpa constraint
    - normalization_issue   : potensi denormalisasi atau data duplikasi
    - security_gap          : kolom sensitif tanpa enkripsi (email, phone, dsb)
    """
    
    def analyze(self, schema_ddl: str) -> IssueReport:
        """Return IssueReport JSON. Raise AnalysisError jika gagal 3x."""
```

---

### 5.4 `agent_core/planner.py`

**Tujuan:** Konversi issues menjadi executable SQL actions.

```python
class OptimizationPlannerAgent:
    """
    RULE 1: Setiap issue HARUS punya setidaknya 1 action
    RULE 2: Action WAJIB punya SQL yang executable
    RULE 3: Risk level WAJIB diisi: low/medium/high
    RULE 4: Actions diurutkan: high_impact dulu, high_risk belakangan
    RULE 5: Untuk normalization issues — generate ALTER TABLE, bukan DROP
    
    SQL yang bisa di-generate:
    - CREATE INDEX ...
    - ALTER TABLE ... ADD CONSTRAINT ...
    - ALTER TABLE ... ALTER COLUMN ... SET NOT NULL
    - ALTER TABLE ... ADD FOREIGN KEY ...
    - COMMENT ON COLUMN ... (untuk dokumentasi)
    """
    
    def plan(self, issue_report: IssueReport) -> ActionPlan:
        """Return ActionPlan JSON."""
```

---

### 5.5 `agent_core/executor.py`

**Tujuan:** Eksekusi atau simulasi SQL actions.

```python
class ExecutionAgent:
    """
    DUA MODE — mode default WAJIB dry_run:
    
    MODE 1 (dry_run=True, DEFAULT):
    - Parse dan validasi SQL syntax
    - Cek apakah tabel/kolom yang direferensikan ada
    - JANGAN eksekusi ke DB
    - Log: "SIMULATED: {sql}" + validation result
    
    MODE 2 (dry_run=False, OPSIONAL):
    - Eksekusi dalam satu transaction
    - Jika ada error, ROLLBACK semua
    - Log semua eksekusi
    
    WAJIB: Setiap action punya status: 
    "simulated_ok" | "simulated_warning" | "executed_ok" | "executed_failed"
    """
    
    def execute(self, action_plan: ActionPlan, dry_run: bool = True) -> ExecutionResult:
        """Return ExecutionResult JSON."""
```

---

### 5.6 `agent_core/validator.py`

**Tujuan:** Bandingkan state sebelum dan sesudah, ukur improvement.

```python
class ValidationAgent:
    """
    WAJIB UKUR:
    - index_count: before vs after
    - constraint_count: before vs after  
    - issues_resolved: berapa issue HIGH severity yang closed
    - improvement_score: 0-100 (custom metric)
    
    improvement_score formula:
    = (high_resolved * 3 + medium_resolved * 2 + low_resolved * 1) 
      / (total_high * 3 + total_medium * 2 + total_low * 1) * 100
    """
    
    def validate(self, before: SchemaInfo, execution_result: ExecutionResult, 
                 original_issues: IssueReport) -> ValidationReport:
        """Return ValidationReport JSON."""
```

---

### 5.7 `agent_core/orchestrator.py`

**Tujuan:** Koordinasi semua agent + manage loop.

```python
class OrchestratorAgent:
    """
    STOP CONDITIONS (salah satu terpenuhi):
    1. Tidak ada issue HIGH severity tersisa
    2. Iteration count >= MAX_ITERATIONS (default: 3)
    3. improvement_score >= 85 (configurable)
    
    LOOP CONTRACT:
    - Setiap iterasi dimulai dari schema state terbaru
    - History semua iterasi disimpan
    - Log setiap transisi state
    
    WAJIB PRODUCE di akhir:
    - Final summary per iterasi
    - Total improvement score
    - List semua SQL yang dieksekusi/disimulasikan
    """
    
    def run(self, db_uri: str, schema_name: str, dry_run: bool = True) -> FinalReport:
        """
        Entry point utama. Return FinalReport JSON.
        Panggil urutan: extract → analyze → plan → execute → validate → loop
        """
```

---

## 6. SCHEMA JSON CONTRACT

> **PENTING UNTUK ANTIGRAVITY:** Ini adalah data contract antara semua agents.
> Setiap agent WAJIB produce output yang conform dengan schema ini.
> Gunakan Pydantic models untuk validasi.

### 6.1 IssueReport

```json
{
  "schema_name": "public",
  "analyzed_at": "2025-05-01T10:00:00Z",
  "total_issues": 5,
  "severity_summary": {
    "high": 2,
    "medium": 2,
    "low": 1
  },
  "issues": [
    {
      "id": "issue_001",
      "type": "missing_index",
      "table": "orders",
      "column": "user_id",
      "severity": "high",
      "reason": "Kolom user_id digunakan sebagai FK tapi tidak memiliki index. Query JOIN akan full scan.",
      "suggested_fix": "CREATE INDEX idx_orders_user_id ON orders(user_id);"
    },
    {
      "id": "issue_002",
      "type": "missing_primary_key",
      "table": "order_items",
      "column": null,
      "severity": "high",
      "reason": "Tabel order_items tidak memiliki PRIMARY KEY.",
      "suggested_fix": "ALTER TABLE order_items ADD COLUMN id SERIAL PRIMARY KEY;"
    }
  ]
}
```

### 6.2 ActionPlan

```json
{
  "plan_id": "plan_20250501_001",
  "created_at": "2025-05-01T10:01:00Z",
  "total_actions": 3,
  "estimated_risk": "low",
  "actions": [
    {
      "action_id": "action_001",
      "resolves_issue": "issue_001",
      "type": "create_index",
      "sql": "CREATE INDEX idx_orders_user_id ON orders(user_id);",
      "impact": "Reduces full table scan on JOIN queries. Estimated 10-100x speedup on large tables.",
      "risk": "low",
      "reversible": true,
      "rollback_sql": "DROP INDEX idx_orders_user_id;"
    }
  ]
}
```

### 6.3 ExecutionResult

```json
{
  "execution_id": "exec_20250501_001",
  "mode": "dry_run",
  "executed_at": "2025-05-01T10:02:00Z",
  "total_actions": 3,
  "successful": 3,
  "failed": 0,
  "results": [
    {
      "action_id": "action_001",
      "status": "simulated_ok",
      "sql_executed": "CREATE INDEX idx_orders_user_id ON orders(user_id);",
      "message": "SQL valid. Tabel 'orders' dan kolom 'user_id' ditemukan.",
      "duration_ms": 12
    }
  ]
}
```

### 6.4 ValidationReport

```json
{
  "validation_id": "val_20250501_001",
  "iteration": 1,
  "before": {
    "index_count": 2,
    "constraint_count": 1,
    "high_severity_issues": 2
  },
  "after": {
    "index_count": 3,
    "constraint_count": 2,
    "high_severity_issues": 0
  },
  "issues_resolved": ["issue_001", "issue_002"],
  "issues_remaining": ["issue_003"],
  "improvement_score": 75,
  "recommendation": "CONTINUE"
}
```

### 6.5 FinalReport

```json
{
  "report_id": "final_20250501",
  "database": "postgresql://.../@.../mydb",
  "schema": "public",
  "total_iterations": 2,
  "total_issues_found": 5,
  "total_issues_resolved": 4,
  "final_improvement_score": 88,
  "mode": "dry_run",
  "iterations": [
    {
      "iteration": 1,
      "issues_found": 5,
      "actions_taken": 3,
      "improvement_score": 60
    },
    {
      "iteration": 2,
      "issues_found": 2,
      "actions_taken": 2,
      "improvement_score": 88
    }
  ],
  "all_sql_generated": [
    "CREATE INDEX idx_orders_user_id ON orders(user_id);",
    "ALTER TABLE order_items ADD COLUMN id SERIAL PRIMARY KEY;"
  ],
  "stop_reason": "improvement_score_threshold_reached"
}
```

---

## 7. PROMPT ENGINEERING SPEC

> **ANTIGRAVITY:** Gunakan prompt ini PERSIS seperti yang tertulis.
> Jangan tambah atau kurangi instruksi tanpa izin eksplisit.

### 7.1 System Prompt: SchemaAnalystAgent

```
You are a Senior Database Architect with 15+ years of experience in PostgreSQL and MySQL.

Your task is to audit the given database schema DDL and identify architectural issues.

STRICT RULES:
1. Return ONLY valid JSON — no markdown, no explanation text, no code blocks
2. The JSON MUST conform exactly to the IssueReport schema
3. If you cannot identify any issues, return an empty issues array
4. severity MUST be one of: "high", "medium", "low"
5. type MUST be one of: "missing_index", "missing_primary_key", "data_type_mismatch", 
   "naming_violation", "missing_not_null", "missing_foreign_key", 
   "normalization_issue", "security_gap"
6. suggested_fix MUST be executable SQL

DETECTION CHECKLIST:
- Every FK column without an index → missing_index (HIGH)
- Tables without PK → missing_primary_key (HIGH)
- FK columns with mismatched types (e.g., INT references VARCHAR) → data_type_mismatch (HIGH)
- Columns named *email*, *phone*, *password* without proper constraints → security_gap (MEDIUM)
- Mixed naming conventions in same schema → naming_violation (LOW)
- Columns that should be NOT NULL but are nullable → missing_not_null (MEDIUM)
- Implicit relationships without FK constraints → missing_foreign_key (MEDIUM)

DATABASE SCHEMA TO ANALYZE:
{schema_ddl}

Return ONLY the JSON:
```

### 7.2 System Prompt: OptimizationPlannerAgent

```
You are a SQL optimization expert. Convert the provided database issues into an executable action plan.

STRICT RULES:
1. Return ONLY valid JSON — no markdown, no explanation text, no code blocks
2. The JSON MUST conform exactly to the ActionPlan schema
3. Every issue MUST have at least one action
4. SQL MUST be syntactically valid for PostgreSQL
5. risk MUST be one of: "low", "medium", "high"
6. Always provide rollback_sql for every action
7. Order actions: lowest risk first, highest impact first

SQL GENERATION RULES:
- Use IF NOT EXISTS for CREATE INDEX and CREATE TABLE
- Never generate DROP TABLE or TRUNCATE
- Never generate DELETE or UPDATE on data
- For normalization: suggest ALTER TABLE ADD COLUMN, never restructure destructively
- For missing FK: use ALTER TABLE ADD CONSTRAINT ... FOREIGN KEY

ISSUES TO CONVERT:
{issue_report_json}

Return ONLY the JSON:
```

### 7.3 System Prompt: ValidationAgent

```
You are a database quality assurance engineer. Evaluate whether the executed actions resolved the identified issues.

STRICT RULES:
1. Return ONLY valid JSON — no markdown, no explanation text
2. The JSON MUST conform exactly to the ValidationReport schema
3. improvement_score: integer 0-100 calculated as:
   (high_resolved * 3 + medium_resolved * 2 + low_resolved * 1) / 
   (total_high * 3 + total_medium * 2 + total_low * 1) * 100
4. recommendation MUST be "CONTINUE" or "STOP"
5. Set recommendation to "STOP" if:
   - improvement_score >= 85, OR
   - No HIGH severity issues remain, OR
   - No new issues can be resolved

ORIGINAL ISSUES:
{original_issues_json}

EXECUTION RESULTS:
{execution_result_json}

Return ONLY the JSON:
```

---

## 8. LLM PROVIDER SWITCHING

### 8.1 Environment Variables (.env)

```bash
# .env.example (commit ini, bukan .env yang asli!)

# Provider: openrouter | groq
LLM_PROVIDER=openrouter

# OpenRouter (untuk development lokal)
OPENROUTER_API_KEY=your_key_here

# Database
DEFAULT_SCHEMA=public
MAX_ITERATIONS=3
IMPROVEMENT_THRESHOLD=85
DRY_RUN_DEFAULT=true
```

---

## 9. UI SPECIFICATION (STREAMLIT)

### 9.1 Layout

```
┌─────────────────────────────────────────────────────┐
│  🔍 AuditBot — Autonomous DB Self-Healing Agent      │
├─────────────────────────────────────────────────────┤
│ SIDEBAR                    │  MAIN CONTENT           │
│ ─────────                  │  ──────────────         │
│ DB URL (password)          │  [Tab 1] Analysis       │
│ Schema selector            │  [Tab 2] Action Plan    │
│ Mode: Dry Run / Real       │  [Tab 3] Execution Log  │
│ Max iterations: [1-5]      │  [Tab 4] Before/After   │
│                            │  [Tab 5] Final Report   │
│ [🚀 Run AuditBot]          │                         │
│                            │                         │
│ Status:                    │                         │
│ ● Iteration 1/3            │                         │
│ ● Analyzing...             │                         │
└────────────────────────────┴─────────────────────────┘
```

### 9.2 Tab Content Specification

#### Tab 1: Analysis
- Tabel issues dengan kolom: Severity (🔴🟠🟡), Type, Table, Column, Reason
- Color coding: HIGH=red, MEDIUM=orange, LOW=yellow
- Summary metrics: `st.metric()` cards di atas

#### Tab 2: Action Plan
- Tabel actions dengan kolom: Risk, Type, SQL, Impact
- Expandable untuk lihat full SQL
- Tombol "Copy All SQL"

#### Tab 3: Execution Log
- Real-time log setiap action
- Status badge: ✅ Simulated OK / ⚠️ Warning / ❌ Failed
- Timestamp setiap action

#### Tab 4: Before vs After
- Side-by-side comparison table
- Delta indicators: ↑ improvement, ↓ degradation
- Progress bar untuk improvement_score
- Chart: bar chart issues per severity before/after

#### Tab 5: Final Report
- Summary semua iterasi
- Total SQL generated (copyable)
- Download button (JSON report)

### 9.3 UX Rules
- Gunakan `st.status()` untuk real-time progress (bukan hanya spinner)
- Tambahkan progress bar per iterasi
- Setiap tab bisa dilihat SETELAH run selesai (jangan lock)
- Handle error dengan `st.error()` yang informatif (bukan traceback mentah)

---

## 10. URUTAN IMPLEMENTASI HARIAN

### ⚠️ ANTIGRAVITY: Implementasi HARUS mengikuti urutan ini. Jangan melompat.

---

### DAY 1 — FOUNDATION (29 April)
**Target: Sistem bisa connect DB dan extract schema dengan benar**

```
TASK 1.1: Setup project structure
- Buat semua folder dan file __init__.py
- Setup .env dan requirements.txt
- DONE when: `tree auditbot/` menampilkan struktur lengkap

TASK 1.2: Implement db/connector.py
- create_readonly_engine()
- validate_connection()
- DONE when: unit test connect ke Supabase berhasil

TASK 1.3: Implement db/schema_extractor.py
- extract_schema() yang return SchemaInfo
- DONE when: output SchemaInfo valid JSON dengan ddl, tables, counts

TASK 1.4: Implement utils/config.py dan utils/json_parser.py
- get_llm_config() dengan 3 provider
- safe_parse_json() dengan retry logic
- DONE when: bisa switch provider via env var

TASK 1.5: Implement utils/logger.py
- Structured logging ke file + console
- Log level dari env var
- DONE when: semua modul bisa import dan gunakan logger
```

---

### DAY 2 — CORE AGENTS (30 April)
**Target: analyst + planner berjalan dan produce valid JSON**

```
TASK 2.1: Implement agent_core/analyst.py
- SchemaAnalystAgent.analyze() dengan retry
- Validasi output dengan Pydantic
- DONE when: dengan schema sample, produce valid IssueReport JSON

TASK 2.2: Implement agent_core/planner.py
- OptimizationPlannerAgent.plan()
- DONE when: IssueReport → valid ActionPlan JSON

TASK 2.3: Implement agent_core/executor.py
- ExecutionAgent.execute() — DRY RUN ONLY dulu
- SQL syntax validation dengan sqlparse library
- DONE when: ActionPlan → ExecutionResult dengan status "simulated_ok"

TASK 2.4: Test pipeline parsial
- connect → extract → analyze → plan → execute (dry)
- DONE when: pipeline berjalan end-to-end tanpa error
```

---

### DAY 3 — LOOP & VALIDATION (1 Mei)
**Target: Agent loop berjalan 2-3 iterasi dengan stop condition**

```
TASK 3.1: Implement agent_core/validator.py
- ValidationAgent.validate()
- Hitung improvement_score
- DONE when: produce ValidationReport dengan recommendation CONTINUE/STOP

TASK 3.2: Implement agent_core/orchestrator.py
- OrchestratorAgent.run() dengan loop
- Handle semua stop conditions
- DONE when: full loop berjalan, berhenti di iterasi 2-3

TASK 3.3: End-to-end test dengan sample schema
- Gunakan tests/sample_schema.sql
- Pastikan loop berhenti dengan benar
- DONE when: FinalReport JSON dihasilkan dengan benar
```

---

### DAY 4 — UI + POLISH (2 Mei)
**Target: Streamlit UI berjalan, demo siap**

```
TASK 4.1: Implement ui/app.py
- Layout sesuai spec 9.1
- 5 tabs sesuai spec 9.2
- DONE when: bisa run dari UI tanpa error

TASK 4.2: Connect UI ke orchestrator
- Sidebar inputs → OrchestratorAgent.run()
- Real-time status update
- DONE when: full demo berjalan dari UI

TASK 4.3: (Skipped)

TASK 4.4: Demo script preparation
- Siapkan sample DB yang "bermasalah" untuk demo
- Latih demo 60 detik: connect → detect → fix → show improvement
```

---

### DAY 5 — SUBMIT (3 Mei)
**Target: Submit + social media posts**

```
TASK 5.1: Final testing
- Full end-to-end test
- Screenshot/record demo

TASK 5.2: README.md
- Tulis README yang jelas: apa, kenapa, cara pakai
- Sertakan architecture diagram (bisa ASCII)
- Cara setup local dev

TASK 5.3: Social media posts (Bonus Challenge)
- Post 1: "Building an Autonomous DB Healing Agent..."
- Post 2: "Day 2 update: Multi-agent loop working..."

TASK 5.4: Submit ke hackathon platform
```

---

## 11. CHECKLIST SEBELUM SUBMIT

> **ANTIGRAVITY:** Verifikasi SETIAP item ini sebelum submit. Jangan skip.

### Must Have (WAJIB)
- [ ] Agent loop berjalan minimal 2 iterasi
- [ ] Analyst agent produce valid IssueReport JSON
- [ ] Planner agent produce valid ActionPlan JSON  
- [ ] Executor dry-run berjalan tanpa crash
- [ ] Validator produce ValidationReport dengan improvement_score
- [ ] Orchestrator berhenti dengan benar (tidak infinite loop)
- [ ] UI bisa diakses dan fungsional
- [ ] Tidak ada API key di source code
- [ ] README.md ada dan jelas

### Should Have (PENTING UNTUK MENANG)
- [ ] Before/After comparison visible di UI
- [ ] improvement_score ditampilkan
- [ ] Semua LLM inference switch via env var
- [ ] Log per iterasi tersedia
- [ ] Demo bisa dijalankan dalam 60 detik

### Nice to Have (BONUS)
- [ ] Memory antar sesi (simpan history issues)
- [ ] Confidence score per issue
- [ ] Export laporan ke PDF/JSON
- [ ] Social media posts (bonus prize pool)

---

## 12. CONTOH DATASET DEMO

Gunakan schema ini untuk demo. Schema ini dirancang punya banyak masalah yang bisa dideteksi dan difix.

```sql
-- tests/sample_schema.sql
-- Schema dengan masalah arsitektur yang disengaja untuk demo

CREATE TABLE users (
    userId INT,                    -- ❌ camelCase, tidak ada PK
    email VARCHAR(255),            -- ❌ tidak ada NOT NULL, tidak ada UNIQUE
    password VARCHAR(50),          -- ❌ terlalu pendek untuk hash, plaintext risk
    created TIMESTAMP              -- ❌ naming tidak konsisten
);

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    user_id INT,                   -- ❌ FK tanpa index, tanpa constraint
    status VARCHAR(20),
    total_amount DECIMAL(10,2),
    order_date TIMESTAMP DEFAULT NOW()
);

CREATE TABLE order_items (
    -- ❌ Tidak ada PRIMARY KEY sama sekali
    order_id INT,                  -- ❌ FK tanpa constraint
    productId INT,                 -- ❌ camelCase di tengah snake_case schema
    quantity INT,
    price DECIMAL(10,2)
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category_id INT,               -- ❌ FK tanpa constraint, tanpa index
    price DECIMAL(10,2),
    stock_count INT
);

CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50),
    parent_id INT                  -- ❌ self-referencing FK tanpa constraint
);
```

**Issues yang seharusnya terdeteksi:**
1. 🔴 HIGH: `users.userId` — missing PRIMARY KEY
2. 🔴 HIGH: `order_items` — no PRIMARY KEY
3. 🔴 HIGH: `orders.user_id` — missing index + missing FK constraint
4. 🔴 HIGH: `order_items.order_id` — missing FK constraint
5. 🟠 MEDIUM: `users.email` — missing NOT NULL + UNIQUE
6. 🟠 MEDIUM: `users.password` — security gap (too short for hash)
7. 🟠 MEDIUM: `products.category_id` — missing FK constraint
8. 🟡 LOW: `users.userId` + `order_items.productId` — naming violation (camelCase)

**Expected fixes yang di-generate:**
```sql
-- Iteration 1:
ALTER TABLE users ADD COLUMN id SERIAL PRIMARY KEY;
ALTER TABLE order_items ADD COLUMN id SERIAL PRIMARY KEY;
CREATE INDEX idx_orders_user_id ON orders(user_id);
ALTER TABLE orders ADD CONSTRAINT fk_orders_users FOREIGN KEY (user_id) REFERENCES users(id);

-- Iteration 2 (jika ada):
ALTER TABLE users ALTER COLUMN email SET NOT NULL;
CREATE UNIQUE INDEX idx_users_email ON users(email);
ALTER TABLE products ADD CONSTRAINT fk_products_categories FOREIGN KEY (category_id) REFERENCES categories(id);
```

---

## PENUTUP UNTUK ANTIGRAVITY

Kamu sekarang punya spec lengkap. Berikut prioritas eksekusi:

1. **Jangan pernah skip validation JSON** — output agent yang tidak valid JSON akan merusak seluruh pipeline
2. **Dry-run adalah default** — jangan pernah eksekusi SQL ke DB tanpa konfirmasi eksplisit
3. **Loop adalah inti** — tanpa loop yang berjalan, ini bukan "agentic system"
4. **Switchable** — pastikan LLM_PROVIDER bisa diswitch dengan satu env var

**Kalau ada yang ambigu di spec ini, tanyakan sebelum implement.**
**Kalau ada error yang tidak ter-handle di spec ini, log dan report, jangan silent fail.**

Selamat build. 🚀
