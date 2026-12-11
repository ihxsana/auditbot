"""
DB-Doctor — Streamlit UI
Premium dark theme with glassmorphism, matching Google Stitch mockups.
Functional sidebar modules: Diagnostics, Schema Explorer, Connections, Optimization.
All text in English for universal audience.
"""

import sys
import os
import hmac
import html as html_mod
import logging
import re
import subprocess
from datetime import datetime

_ui_dir = os.path.dirname(os.path.abspath(__file__))
_auditbot_dir = os.path.dirname(_ui_dir)
_project_dir = os.path.dirname(_auditbot_dir)
for _p in [_project_dir, _auditbot_dir, _ui_dir]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

import streamlit as st
from sqlalchemy import inspect as sa_inspect
from auditbot.agents.orchestrator import run_auditbot
from auditbot.agents.executor import ExecutionAgent
from auditbot.db.connector import get_engine
from auditbot.db.extractor import list_schemas, extract_schema
from auditbot.db.repository import MetaRepository
from auditbot.utils.model_catalog import MODEL_OPTIONS
from auditbot.utils.security import is_public_demo_mode, validate_db_uri

from styles import CUSTOM_CSS
from components import (
    sidebar_brand_html, connection_status_html,
    sidebar_footer_html, welcome_html, page_header_html,
    kpi_card_html, section_header_html, issue_card_html,
    action_card_html, health_bar_html,
)

# Initialize repository (singleton per app)
_repo = MetaRepository()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")


def _mask_db_uri(uri: str) -> str:
    """Mask password in a DB URI for safe UI display."""
    if not uri:
        return ""
    return re.sub(r'(://[^:@/\s]+:)[^@/\s]+(@)', r'\1***\2', uri)


def _is_allowed_db_uri(uri: str) -> tuple[bool, str]:
    """Validate user-supplied DB URI against allowlist & local file exposure rules."""
    return validate_db_uri(uri)


def _dispose_engine_safe(eng) -> None:
    if eng is not None:
        try:
            eng.dispose()
        except Exception:
            pass

# ═══════════════════════════════════════════════════════════
# PAGE CONFIG & CSS
# ═══════════════════════════════════════════════════════════

def generate_report_md(report: dict, strategy: str, execution_result: dict, comparison: dict, all_actions: list) -> str:
    from datetime import datetime
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    before_issues = comparison.get('before', {}).get('issues', 0) if comparison else 0
    resolved = comparison.get('resolved', 0) if comparison else 0
    improvement_pct = comparison.get('improvement_pct', 0) if comparison else 0
    
    # Safely get all_issues
    all_issues = []
    if report and report.get('iterations'):
        latest_iter = report['iterations'][-1]
        if isinstance(latest_iter, dict) and latest_iter.get('issue_report'):
            all_issues = latest_iter['issue_report'].get('issues', [])

    report_md = f"""# 🩺 DB-Doctor — Executive Audit Report

**Generated:** {now}
**Database:** {report.get('database', 'unknown')}
**Schema:** {report.get('schema', 'public')}
**Iterations:** {report.get('total_iterations', 1)}
**Verification Strategy:** {strategy.replace('_', ' ').title()}

---

## 📊 Health Summary

| Metric | Value |
|---|---|
| Issues Detected | {before_issues} |
| Issues Resolved | {resolved} |
| Improvement | {improvement_pct}% |
| SQL Statements Generated | {report.get('total_sql_generated', 0)} |

---

## 🔴 Issues Detected

"""
    for iss in all_issues:
        sev_icon = {'high': '🔴', 'medium': '🟠', 'low': '🟡'}.get(str(iss.get('severity') or '').lower(), '⚪')
        report_md += f"### {sev_icon} {iss.get('id', '?')} — {str(iss.get('type') or '?').replace('_', ' ').title()}\n"
        report_md += f"- **Table:** {iss.get('table', 'N/A')}\n"
        if iss.get('column'):
            report_md += f"- **Column:** {iss.get('column')}\n"
        report_md += f"- **Severity:** {str(iss.get('severity') or 'N/A').upper()}\n"
        report_md += f"- **Confidence:** {iss.get('confidence', 'N/A')}\n"
        report_md += f"- **Reason:** {iss.get('reason', 'N/A')}\n"
        report_md += f"- **Impact:** {iss.get('impact', 'N/A')}\n"
        report_md += f"- **Suggested Fix:** `{iss.get('suggested_fix', 'N/A')}`\n\n"

    report_md += "---\n\n## ⚙️ Action Plan\n\n"
    for a in all_actions:
        risk_icon = {'low': '🟢', 'medium': '🟠', 'high': '🔴'}.get(str(a.get('risk') or 'low').lower(), '⚪')
        report_md += f"### {risk_icon} {a.get('action_id', '?')} (Risk: {str(a.get('risk') or 'low').upper()})\n"
        report_md += f"- **Resolves:** {a.get('resolves', '?')}\n"
        report_md += f"- **Rationale:** {a.get('why_this_matters', 'N/A')}\n"
        report_md += f"- **SQL:**\n```sql\n{a.get('sql', '-- No SQL')}\n```\n"
        report_md += f"- **Rollback:**\n```sql\n{a.get('rollback', '-- No rollback')}\n```\n\n"

    report_md += "---\n\n## 🔒 Dry-Run Validation Results\n\n"
    if execution_result and execution_result.get('results'):
        for res in execution_result.get('results', []):
            r_icon = {
                'simulated_ok': '✅',
                'simulated_warning': '⚠️',
                'failed_requires_manual': '🛠️',
                'failed_unsupported_dialect': '⚠️',
                'simulated_error': '❌',
            }.get(res.get('status'), '❓')
            report_md += f"- {r_icon} **{res.get('action_id', '?')}** — {res.get('message', '')}\n"
    else:
        report_md += "No validation results available.\n"

    report_md += "\n---\n\n*Report generated by DB-Doctor Autonomous Self-Healing Database Agent*\n"
    return report_md


st.set_page_config(page_title="DB-Doctor — Autonomous Self-Healing Database Agent", page_icon="🩺", layout="wide", initial_sidebar_state="expanded")



st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# Optional access gate for public deployments (set AUDITBOT_ACCESS_TOKEN in .env)
_access_token = os.getenv("AUDITBOT_ACCESS_TOKEN", "").strip()
if _access_token and not st.session_state.get("_authenticated"):
    st.markdown(welcome_html(), unsafe_allow_html=True)
    with st.form("access_gate"):
        st.markdown("### 🔒 Authentication Required")
        entered_token = st.text_input("Access Token", type="password")
        if st.form_submit_button("Unlock AuditBot", use_container_width=True):
            if hmac.compare_digest(entered_token, _access_token):
                st.session_state["_authenticated"] = True
                st.rerun()
            else:
                st.error("Invalid access token.")
    st.stop()

_demo_mode = is_public_demo_mode()
if _demo_mode:
    st.info("🔒 Public Demo Mode active — read-only diagnostics only. One-Click Healing and configuration/history mutations are disabled.")

# ═══════════════════════════════════════════════════════════
# SESSION STATE
# ═══════════════════════════════════════════════════════════
for key, default in [("report", None), ("report_db_url", None), ("logs", []), ("db_connected", False), ("schemas", []),
                     ("engine", None), ("nav_radio", "🩺 Diagnostics"), ("active_module", "Diagnostics"), ("schema_data", None),
                     ("show_heal_confirm", False), ("heal_results", None), ("_reconciled_sessions", False)]:
    if key not in st.session_state:
        st.session_state[key] = default

if not st.session_state._reconciled_sessions:
    try:
        _repo.reconcile_stale_running_sessions(max_age_minutes=30)
    except Exception:
        pass
    st.session_state._reconciled_sessions = True

# Auto-connect if default DATABASE_URL is available
if not st.session_state.db_connected and os.getenv("DATABASE_URL"):
    try:
        _default_url = os.getenv("DATABASE_URL")
        _auto_engine = get_engine(_default_url)
        _auto_schemas = list_schemas(_auto_engine)
        st.session_state.db_connected = True
        st.session_state.schemas = _auto_schemas
        st.session_state.engine = _auto_engine
    except Exception:
        pass

# ═══════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown(sidebar_brand_html(), unsafe_allow_html=True)

    # Connection Config
    st.markdown("""
    <div style="background:var(--surface-container-lowest);border:1px solid var(--surface-border);border-radius:12px;padding:14px 16px 6px 16px;margin-bottom:4px;">
        <div style="font-size:0.85rem;font-weight:600;color:var(--text-primary);margin-bottom:2px;">Connection Config</div>
        <div style="font-size:0.75rem;color:var(--text-secondary);margin-bottom:8px;">Enter credentials to begin diagnostics.</div>
    </div>
    """, unsafe_allow_html=True)
    _env_db_url = os.getenv("DATABASE_URL", "")
    use_default_db = False
    if _env_db_url:
        use_default_db = st.checkbox(
            f"Use server default DB ({_mask_db_uri(_env_db_url)})",
            value=True,
            key="use_default_db_chk",
        )
    custom_db_url = st.text_input(
        "Database URL",
        value="",
        type="password",
        help="Format: postgresql+psycopg2://user:pass@host:port/dbname",
        label_visibility="collapsed",
        placeholder="postgresql://user:***@host/db..." if not _env_db_url else "Optional: override Database URL...",
    )
    db_url = custom_db_url.strip() if custom_db_url.strip() else (_env_db_url if use_default_db else "")
    connect_button = st.button("🔌 Connect Database", use_container_width=True)
    if connect_button:
        allowed, uri_err = _is_allowed_db_uri(db_url)
        if not allowed:
            st.error(f"⚠️ {uri_err}")
        else:
            with st.spinner("Connecting..."):
                try:
                    engine = get_engine(db_url)
                    schemas = list_schemas(engine)
                    _dispose_engine_safe(st.session_state.engine)
                    st.session_state.db_connected = True
                    st.session_state.schemas = schemas
                    st.session_state.engine = engine
                    st.success(f"✅ Connected! Found {len(schemas)} schema(s).")
                except Exception as e:
                    st.session_state.db_connected = False
                    st.session_state.schemas = []
                    st.error(f"❌ Connection failed: {e}")

    # Active connection status
    if st.session_state.db_connected:
        dialect = "database"
        try:
            dialect = st.session_state.engine.dialect.name
        except Exception:
            pass
        st.markdown(connection_status_html(f"{dialect}-connected"), unsafe_allow_html=True)

    # Schema selector
    if st.session_state.db_connected and st.session_state.schemas:
        pref_schema = os.getenv("DATABASE_SCHEMA", "benchmark_siakad")
        if pref_schema in st.session_state.schemas:
            schema_idx = st.session_state.schemas.index(pref_schema)
        elif "benchmark_siakad" in st.session_state.schemas:
            schema_idx = st.session_state.schemas.index("benchmark_siakad")
        elif "public" in st.session_state.schemas:
            schema_idx = st.session_state.schemas.index("public")
        else:
            schema_idx = 0
        schema_name = st.selectbox("📁 Select Schema", options=st.session_state.schemas,
                                   index=schema_idx,
                                   help="Choose the schema to analyze")
    else:
        schema_name = st.text_input("📁 Schema Name", value=os.getenv("DATABASE_SCHEMA", "benchmark_siakad"),
                                    help="Connect first to auto-detect schemas, or type manually")

    # ═══════════════════════════════════════════════════════════
    # 9ROUTER MODEL SELECTOR
    # ═══════════════════════════════════════════════════════════
    st.markdown("""
    <div style="background:var(--surface-container-lowest);border:1px solid var(--surface-border);border-radius:12px;padding:14px 16px 6px 16px;margin-top:10px;margin-bottom:4px;">
        <div style="font-size:0.85rem;font-weight:600;color:var(--text-primary);margin-bottom:2px;">LLM Engine Model</div>
        <div style="font-size:0.75rem;color:var(--text-secondary);margin-bottom:8px;">Select AI model for schema audit.</div>
    </div>
    """, unsafe_allow_html=True)

    model_options = MODEL_OPTIONS

    selected_model_name = st.selectbox(
        "LLM Model Selector",
        options=list(model_options.keys()),
        index=0,
        label_visibility="collapsed",
        help="Select the AI engine model to perform diagnostics and optimizations."
    )

    # Resolve selected provider/model without mutating process-wide os.environ
    prov_val, model_val = model_options[selected_model_name]

    # Display active model info
    provider_display = {"openrouter": "🌐 OpenRouter", "groq": "⚡ Groq", "9router": "🚀 9Router"}
    st.markdown(f'<div style="margin:8px 0 12px 0;font-size:0.75rem;color:#8b949e;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;"><b>Active Engine:</b> {provider_display.get(prov_val, prov_val)} · <span style="font-family:\'JetBrains Mono\',monospace;font-size:0.68rem;color:#45aaf2;">{model_val}</span></div>', unsafe_allow_html=True)

    # Run CTA
    run_button = st.button("🚀 Run Autonomous Self-Healing", type="primary", use_container_width=True, disabled=not db_url)
    if run_button:
        st.session_state.nav_radio = "🩺 Diagnostics"

    # Migrate old sessions BEFORE instantiating nav_radio widget
    if st.session_state.get("nav_radio") == "🔒 Audit Trail":
        st.session_state.nav_radio = "📜 History"

    # Navigation modules (FUNCTIONAL)
    st.markdown('<p style="font-size:0.68rem;font-weight:600;color:var(--text-secondary);opacity:0.5;text-transform:uppercase;letter-spacing:0.1em;margin:16px 0 8px 8px;">Modules</p>', unsafe_allow_html=True)
    st.radio("Module", ["🩺 Diagnostics", "📁 Schema Explorer", "🔗 Connections", "⚡ Optimization",
                        "📜 History", "📏 Custom Rules"],
             key="nav_radio",
             label_visibility="collapsed")

    # Map back to clean name
    module_map = {"🩺 Diagnostics": "Diagnostics", "📁 Schema Explorer": "Schema Explorer",
                  "🔗 Connections": "Connections", "⚡ Optimization": "Optimization",
                  "📜 History": "History",
                  "📏 Custom Rules": "Custom Rules"}
    st.session_state.active_module = module_map.get(st.session_state.nav_radio, "Diagnostics")

    # Iteration progress (only shows when data exists)
    iteration_placeholder = st.empty()

    # Footer
    st.markdown(sidebar_footer_html(), unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# RUN AUDITBOT
# ═══════════════════════════════════════════════════════════
if run_button:
    allowed, uri_err = _is_allowed_db_uri(db_url)
    if not allowed:
        st.error(f"⚠️ {uri_err}")
    else:
        st.session_state.report = None
        st.session_state.report_db_url = None
        st.session_state.logs = []
        st.session_state.heal_results = None
        st.session_state.show_heal_confirm = False
        with st.status("🩺 DB-Doctor is working...", expanded=True) as status:
            logs = []
            def update_status(msg):
                logs.append(msg)
                status.write(msg)
            try:
                report = run_auditbot(
                    db_url,
                    schema_name,
                    status_callback=update_status,
                    model_override=model_val,
                    provider_override=prov_val,
                )
                st.session_state.report = report
                st.session_state.report_db_url = db_url
                st.session_state.logs = logs
                try:
                    new_eng = get_engine(db_url)
                    _dispose_engine_safe(st.session_state.engine)
                    st.session_state.engine = new_eng
                    st.session_state.schemas = list_schemas(new_eng)
                    st.session_state.db_connected = True
                except Exception:
                    pass
                status.update(label="✅ DB-Doctor Complete!", state="complete")
            except Exception as e:
                status.update(label="❌ DB-Doctor Failed", state="error")
                st.error(f"**Error:** {type(e).__name__}: {e}")
                logging.getLogger("auditbot.ui").error(f"AuditBot failed: {e}", exc_info=True)

# ═══════════════════════════════════════════════════════════
# MODULE: DIAGNOSTICS
# ═══════════════════════════════════════════════════════════
if st.session_state.active_module == "Diagnostics":
    report = st.session_state.report

    if report is None:
        st.markdown(welcome_html(), unsafe_allow_html=True)
    else:
        # Update sidebar iteration info
        with iteration_placeholder.container():
            for it in report.get("iterations", []):
                st.markdown(f"""**Iteration {it['iteration']}** · Issues: {it['issue_report']['summary']['total']} · Improvement: {it['comparison']['improvement_pct']}%""")

        # Replace native tabs with stateful radio
        if "diag_tab" not in st.session_state:
            st.session_state.diag_tab = "🔴 Issues"
            
        active_tab = st.radio("Diagnostic View", ["🔴 Issues", "⚙️ Action Plan", "📊 Results"], horizontal=True, label_visibility="collapsed", key="diag_tab")

        # TAB 1: ISSUES
        if active_tab == "🔴 Issues":
            if report["iterations"]:
                latest = report["iterations"][-1]
                issue_report = latest["issue_report"]
                issues = issue_report.get("issues", [])
                summary = issue_report.get("summary", {})
                total, high, medium, low = summary.get("total", 0), summary.get("high", 0), summary.get("medium", 0), summary.get("low", 0)

                st.markdown(page_header_html("Diagnostic Results", "Scan complete", f"Analysis completed. {total} issues detected across the schema."), unsafe_allow_html=True)
                st.markdown("<br>", unsafe_allow_html=True)

                c1, c2, c3, c4 = st.columns(4)
                with c1: st.markdown(kpi_card_html("Total Issues", total, "bug_report"), unsafe_allow_html=True)
                with c2: st.markdown(kpi_card_html("High Severity", high, "warning", "high"), unsafe_allow_html=True)
                with c3: st.markdown(kpi_card_html("Medium Risk", medium, "error", "medium"), unsafe_allow_html=True)
                with c4: st.markdown(kpi_card_html("Low Impact", low, "info", "low"), unsafe_allow_html=True)

                st.markdown("<br>", unsafe_allow_html=True)
                if total == 0:
                    st.success("✅ Scan completed, but the active model returned **0 issues**. This is often an LLM/provider failure or empty parse — not proof that the schema is clean. Try another model from the dropdown and re-run.")
                    if st.session_state.get("logs"):
                        with st.expander("▸ Scan log"):
                            st.code("\n".join(st.session_state.logs[-40:]))
                else:
                    st.markdown(section_header_html("crisis_alert", "Critical Interventions Required"), unsafe_allow_html=True)

                    for issue in issues:
                        sev = issue.get("severity", "low")
                        confidence = issue.get("confidence", 0.0)
                        table = issue.get("table", "-")
                        issue_type = issue.get("type", "unknown")
                        reason = issue.get("reason", "Tidak ada alasan spesifik.")
                        impact = issue.get("impact", "Dampak tidak diketahui.")
                        col_name = issue.get("column", "")

                        st.markdown(
                            issue_card_html(table, issue_type, reason, impact, sev, confidence, column=col_name),
                            unsafe_allow_html=True,
                        )
                        with st.expander("▸ 💡 Suggested Fix"):
                            st.code(issue.get("suggested_fix", "-- No fix"), language="sql")
            else:
                st.warning(
                    "Scan finished with **no iteration data** (model returned 0 issues before a plan was built). "
                    "This UI used to show 'No data yet' even though diagnostics ran. "
                    "Re-run with another model, or refresh after the latest server fix."
                )
                if st.session_state.get("logs"):
                    with st.expander("▸ Scan log"):
                        st.code("\n".join(st.session_state.logs[-40:]))

        # TAB 2: ACTION PLAN
        if active_tab == "⚙️ Action Plan":
            if report["iterations"]:
                st.markdown(page_header_html("Prescribed Action Plan", f"{len(report['iterations'])} iteration(s)",
                    "Review the automatically generated SQL operations to resolve identified diagnostic issues."), unsafe_allow_html=True)
                st.markdown("<br>", unsafe_allow_html=True)

                for iter_data in report["iterations"]:
                    iter_num = iter_data["iteration"]
                    actions = iter_data["action_plan"].get("actions", [])
                    issues = iter_data.get("issue_report", {}).get("issues", [])
                    issue_map = {iss.get("id"): iss for iss in issues if "id" in iss}
                    
                    st.markdown(f'<div class="iter-header"><div class="iter-num">{iter_num}</div><h3>Iteration {iter_num} — {len(actions)} Action(s)</h3></div>', unsafe_allow_html=True)

                    for action in actions:
                        action_id = action.get("action_id", "?")
                        resolves_id = action.get("resolves", "?")
                        risk = action.get("risk", "low")
                        why = action.get("why_this_matters", "Improves database integrity.")
                        sql = action.get("sql", "-- No SQL")
                        rollback = action.get("rollback", "-- No rollback")
                        
                        # Translate issue_id to descriptive text
                        target_issue = issue_map.get(resolves_id, {})
                        if target_issue:
                            issue_type = target_issue.get("type", "").replace("_", " ").title()
                            table_name = target_issue.get("table", "")
                            col_name = target_issue.get("column", "")
                            if table_name and issue_type:
                                if col_name:
                                    resolves_text = f"Fix {issue_type} on `{table_name}`.`{col_name}`"
                                else:
                                    resolves_text = f"Fix {issue_type} on `{table_name}`"
                            else:
                                resolves_text = f"Resolves {resolves_id}"
                        else:
                            resolves_text = f"Resolves {resolves_id}"
                        
                        risk_icons = {"low": "🟢", "medium": "🟠", "high": "🔴"}
                        icon = risk_icons.get(risk.lower(), "⚪")
                        
                        with st.expander(f"{icon} **{action_id}** → {resolves_text} (Risk: {risk.upper()})"):
                            st.markdown(f"**💡 Rationale**")
                            st.info(why)
                            st.markdown(f"**📄 Implementation SQL**")
                            st.code(sql, language="sql")
                            st.markdown(f"**🔄 Rollback Plan**")
                            st.code(rollback, language="sql")
                    st.markdown("---")
            else:
                st.info("No data yet. Run DB-Doctor first.")

        # TAB 3: RESULTS
        if active_tab == "📊 Results":
            if report["iterations"]:
                latest = report["iterations"][-1]
                comparison = latest["comparison"]
                execution_result = latest["execution_result"]

                st.markdown(page_header_html("Analysis Results", "Complete", "Before vs After comparison of your database health."), unsafe_allow_html=True)
                st.markdown("<br>", unsafe_allow_html=True)

                before_issues = comparison["before"]["issues"]
                resolved = comparison["resolved"]
                improvement_pct = comparison["improvement_pct"]

                col1, col2, col3 = st.columns(3)
                col1.metric("Issues Found", before_issues)
                col2.metric("Issues Resolved", resolved)
                col3.metric("Improvement", f"{improvement_pct}%", delta=f"+{improvement_pct}%")

                st.markdown(health_bar_html(improvement_pct), unsafe_allow_html=True)
                st.markdown("<br>", unsafe_allow_html=True)

                st.markdown(section_header_html("table_chart", "Schema Statistics", "var(--text-secondary)"), unsafe_allow_html=True)
                stats_col1, stats_col2 = st.columns(2)
                with stats_col1:
                    st.markdown("**Before (Initial)**")
                    if report.get("initial_stats"):
                        for k, v in report["initial_stats"].items():
                            st.metric(k.replace("_", " ").title(), v)
                with stats_col2:
                    st.markdown("**After (Current)**")
                    after_stats = comparison.get("after", {})
                    for k in ["table_count", "index_count", "fk_count"]:
                        if k in after_stats:
                            st.metric(k.replace("_", " ").title(), after_stats[k])

                st.markdown("---")
                st.markdown(section_header_html("science", "Execution Results (Dry-Run)", "var(--severity-medium)"), unsafe_allow_html=True)

                # Show verification strategy badge
                strategy = execution_result.get("strategy", "static_analysis")
                strategy_labels = {
                    "transactional_rollback": ("🔒 Transactional Rollback", "Tested against real data with automatic rollback. 100% accurate.", "#00d97e"),
                    "shadow_schema": ("🧪 Shadow Schema + Data Copy", "Tested in isolated sandbox with real data copy. 100% accurate.", "#00b4d8"),
                    "static_analysis": ("📋 Static Analysis", "Validated SQL syntax and table references. No live execution.", "#f0a500")
                }
                s_label, s_desc, s_color = strategy_labels.get(strategy, ("❓ Unknown", "", "#888"))
                st.markdown(f'<div style="background:rgba(255,255,255,0.03);border:1px solid {s_color}33;border-radius:10px;padding:12px 16px;margin-bottom:16px;display:flex;align-items:center;gap:12px;"><span style="font-size:1.1rem;font-weight:600;color:{s_color};">{s_label}</span><span style="color:var(--text-secondary);font-size:0.85rem;">— {s_desc}</span></div>', unsafe_allow_html=True)

                exec_col1, exec_col2 = st.columns(2)
                exec_col1.metric("✅ Passed", execution_result["success_count"])
                exec_col2.metric("❌ Failed", execution_result["failed_count"])
                manual_cnt = execution_result.get("manual_review_count", 0)
                unsupported_cnt = execution_result.get("unsupported_dialect_count", 0)
                code_err_cnt = execution_result.get("code_error_count", 0)
                if manual_cnt or unsupported_cnt or code_err_cnt:
                    parts = []
                    if manual_cnt:
                        parts.append(f"🛠️ Manual Cleanup Required: **{manual_cnt}**")
                    if unsupported_cnt:
                        parts.append(f"⚠️ Unsupported Dialect: **{unsupported_cnt}**")
                    if code_err_cnt:
                        parts.append(f"❌ SQL Error: **{code_err_cnt}**")
                    st.caption(" · ".join(parts))

                for res in execution_result.get("results", []):
                    icon = {
                        "simulated_ok": "✅",
                        "simulated_warning": "⚠️",
                        "failed_requires_manual": "🛠️",
                        "failed_unsupported_dialect": "⚠️",
                        "simulated_error": "❌",
                    }.get(res["status"], "❓")
                    st.markdown(f"{icon} **{res['action_id']}** — {res['message']}")

                    if res["status"] in ("simulated_error", "failed_requires_manual", "failed_unsupported_dialect"):
                        error_msg = res["message"].lower()
                        if res["status"] == "failed_unsupported_dialect":
                            suggestion = "Unsupported DDL/operator for this database engine — apply an equivalent migration manually for your dialect."
                        elif res["status"] == "failed_requires_manual":
                            suggestion = "Dirty or incompatible existing rows blocked automatic enforcement. Clean/review the offending rows manually before applying this constraint/cast."
                        else:
                            suggestion = "Review the SQL syntax and ensure no dependent objects are blocking the operation."
                        if "used by a view" in error_msg or "depends on column" in error_msg:
                            suggestion = "Manual Fix: 1) DROP the dependent view(s), 2) Run this SQL manually, 3) Recreate the view(s)."
                        elif "duplicate key value" in error_msg or "duplicate entry" in error_msg:
                            suggestion = "Manual Fix: Find and remove duplicate records in the table before applying this unique constraint or index."
                        elif "depends on it" in error_msg or "foreign key constraint" in error_msg:
                            suggestion = "Manual Fix: Review or clean orphan values / temporarily drop dependent foreign key constraints before running this action."
                        elif "multiple primary keys" in error_msg:
                            suggestion = "Manual Fix: Drop the existing primary key before adding a new one."
                        elif "data type mismatch" in error_msg or "cannot be cast automatically" in error_msg or "invalid input syntax for type" in error_msg:
                            suggestion = "Manual Fix: Non-numeric or malformed string values cannot be safely cast automatically. Inspect and clean invalid rows, then apply with an explicit USING/CAST clause."

                        st.info(f"💡 **Recommendation:** {suggestion}")

                st.markdown("---")
                stop_reasons = {"all_high_resolved": "✅ All HIGH severity issues have been resolved.", "max_iterations_reached": "⏹️ Maximum iteration limit reached."}
                st.markdown(f"**Stop Reason:** {stop_reasons.get(report['stop_reason'], report['stop_reason'])}")

                # ═══════════════════════════════════════════
                # FEATURE 1: ONE-CLICK HEALING
                # ═══════════════════════════════════════════
                st.markdown("---")
                st.markdown(section_header_html("healing", "One-Click Healing", "#00d97e"), unsafe_allow_html=True)

                # Collect safe action IDs (actions that passed dry-run)
                safe_ids = set()
                for res in execution_result.get("results", []):
                    if res["status"] in ("simulated_ok", "simulated_warning"):
                        safe_ids.add(res["action_id"])
                failed_ids = set()
                for res in execution_result.get("results", []):
                    if res["status"] in ("simulated_error", "failed_requires_manual", "failed_unsupported_dialect"):
                        failed_ids.add(res["action_id"])

                if _demo_mode:
                    st.info("🔒 One-Click Healing is disabled in Public Demo Mode (`PUBLIC_DEMO_MODE=true`). Download the SQL report above to inspect or apply fixes locally.")
                elif safe_ids:
                    st.markdown(f'<div style="background:rgba(0,217,126,0.05);border:1px solid rgba(0,217,126,0.2);border-radius:10px;padding:14px 18px;margin-bottom:12px;"><span style="color:#00d97e;font-weight:600;">✅ {len(safe_ids)} action(s) ready to apply</span>'
                                + (f' &nbsp;·&nbsp; <span style="color:#f87171;">❌ {len(failed_ids)} will be skipped (failed dry-run)</span>' if failed_ids else '')
                                + '</div>', unsafe_allow_html=True)

                    # Show previous heal results if exists
                    if st.session_state.heal_results:
                        hr = st.session_state.heal_results
                        st.success(f"✅ Previous healing: {hr['success_count']} committed, {hr['failed_count']} failed, {hr['skipped_count']} skipped")
                        for hres in hr.get("results", []):
                            hicon = {
                                "executed_ok": "✅",
                                "executed_error": "❌",
                                "failed_requires_manual": "🛠️",
                                "failed_unsupported_dialect": "⚠️",
                                "simulated_error": "❌",
                                "skipped": "⏭️",
                            }.get(hres["status"], "❓")
                            st.markdown(f"{hicon} **{hres['action_id']}** — {hres['message']}")

                    if not st.session_state.show_heal_confirm:
                        btn_label = "🩺 Run Healing Again (Already Applied)" if st.session_state.heal_results else "🩺 Apply Safe Fixes to Database"
                        btn_type = "secondary" if st.session_state.heal_results else "primary"
                        if st.button(btn_label, type=btn_type, use_container_width=True):
                            st.session_state.show_heal_confirm = True
                            st.rerun()
                    else:
                        st.warning("⚠️ **CONFIRMATION REQUIRED** — This will permanently modify your database. Only dry-run approved actions will be executed. This action cannot be undone.")
                        confirm_col1, confirm_col2 = st.columns(2)
                        with confirm_col1:
                            if st.button("✅ Yes, Apply Fixes Now", type="primary", use_container_width=True):
                                st.session_state.show_heal_confirm = False
                                with st.spinner("🩺 Applying fixes to database..."):
                                    heal_engine = None
                                    created_temp_engine = False
                                    try:
                                        heal_schema_name = report.get("schema", "public")
                                        session_uid = report.get("session_uid", "")
                                        report_db_url = st.session_state.get("report_db_url")
                                        if report_db_url:
                                            heal_engine = get_engine(report_db_url)
                                            created_temp_engine = True
                                        elif st.session_state.engine is not None:
                                            heal_engine = st.session_state.engine
                                        else:
                                            raise RuntimeError("No target database connection bound to this scan report.")

                                        executor = ExecutionAgent(heal_engine, heal_schema_name)
                                        heal_result = executor.execute_real(
                                            latest["action_plan"],
                                            safe_ids,
                                            repo=_repo,
                                            session_uid=session_uid
                                        )
                                        st.session_state.heal_results = heal_result
                                        st.rerun()
                                    except Exception as e:
                                        st.error(f"❌ Healing failed: {e}")
                                    finally:
                                        if created_temp_engine:
                                            _dispose_engine_safe(heal_engine)
                        with confirm_col2:
                            if st.button("❌ Cancel", use_container_width=True):
                                st.session_state.show_heal_confirm = False
                                st.rerun()
                else:
                    st.info("No actions passed the dry-run validation. Manual intervention is required for all issues.")

                # ═══════════════════════════════════════════
                # FEATURE 2: EXPORT SQL MIGRATION FILES
                # ═══════════════════════════════════════════
                st.markdown("---")
                st.markdown(section_header_html("download", "Export Migration Files", "var(--text-secondary)"), unsafe_allow_html=True)

                all_actions = latest["action_plan"].get("actions", [])
                if all_actions:
                    # Build Fixes.sql
                    fixes_lines = [
                        "-- ═══════════════════════════════════════════════════",
                        "-- DB-Doctor: Auto-Generated Migration Fixes",
                        f"-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        f"-- Database: {report.get('database', 'unknown')}",
                        f"-- Schema: {report.get('schema', 'public')}",
                        "-- ═══════════════════════════════════════════════════",
                        ""
                    ]
                    # Build Rollback.sql
                    rollback_lines = [
                        "-- ═══════════════════════════════════════════════════",
                        "-- DB-Doctor: Auto-Generated Rollback Script",
                        f"-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        f"-- Database: {report.get('database', 'unknown')}",
                        f"-- Schema: {report.get('schema', 'public')}",
                        "-- WARNING: Execute these in REVERSE order to undo fixes",
                        "-- ═══════════════════════════════════════════════════",
                        ""
                    ]
                    for a in all_actions:
                        aid = a.get('action_id', '?')
                        resolves = a.get('resolves', '?')
                        risk = (a.get('risk') or 'low').upper()
                        sql = a.get('sql', '') or ''
                        fixes_lines.append(f"-- [{aid}] Resolves: {resolves} | Risk: {risk}")
                        fixes_lines.append(sql + ";" if sql.strip() and not sql.rstrip().endswith(";") else sql)
                        fixes_lines.append("")

                    for a in reversed(all_actions):
                        aid = a.get('action_id', '?')
                        resolves = a.get('resolves', '?')
                        rollback = a.get('rollback', '-- No rollback') or '-- No rollback'
                        rollback_lines.append(f"-- [{aid}] Rollback for: {resolves}")
                        rb_stripped = rollback.strip()
                        if rb_stripped and not rb_stripped.startswith("--") and not rb_stripped.endswith(";"):
                            rollback_lines.append(rollback + ";")
                        else:
                            rollback_lines.append(rollback)
                        rollback_lines.append("")

                    fixes_content = "\n".join(fixes_lines)
                    rollback_content = "\n".join(rollback_lines)

                    dl_col1, dl_col2 = st.columns(2)
                    with dl_col1:
                        st.download_button(
                            label="📥 Download Fixes.sql",
                            data=fixes_content,
                            file_name="dbdoctor_fixes.sql",
                            mime="text/plain",
                            use_container_width=True
                        )
                    with dl_col2:
                        st.download_button(
                            label="🔄 Download Rollback.sql",
                            data=rollback_content,
                            file_name="dbdoctor_rollback.sql",
                            mime="text/plain",
                            use_container_width=True
                        )
                else:
                    st.info("No actions available to export.")

                # ═══════════════════════════════════════════
                # FEATURE 3: DOWNLOAD AUDIT REPORT
                # ═══════════════════════════════════════════
                st.markdown("---")
                st.markdown(section_header_html("description", "Executive Audit Report", "var(--text-secondary)"), unsafe_allow_html=True)

                # Generate markdown report using helper
                report_md = generate_report_md(report, strategy, execution_result, comparison, all_actions)

                st.download_button(
                    label="📄 Download Full Audit Report (.md)",
                    data=report_md,
                    file_name=f"dbdoctor_audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                    mime="text/markdown",
                    use_container_width=True
                )

                # ═══════════════════════════════════════════
                # ALL GENERATED SQL (existing)
                # ═══════════════════════════════════════════
                st.markdown("---")
                st.markdown(section_header_html("code", "All Generated SQL", "var(--text-secondary)"), unsafe_allow_html=True)
                all_sql = report.get("all_sql_generated", [])
                if all_sql:
                    combined_sql = "\n\n".join(f"-- Action {i+1}\n{sql}" for i, sql in enumerate(all_sql))
                    st.code(combined_sql, language="sql")
                    st.caption(f"Total: {len(all_sql)} SQL statement(s)")
                else:
                    st.info("No SQL was generated.")
            else:
                st.info("No data yet. Run DB-Doctor first.")

# ═══════════════════════════════════════════════════════════
# MODULE: SCHEMA EXPLORER
# ═══════════════════════════════════════════════════════════
elif st.session_state.active_module == "Schema Explorer":
    st.markdown(page_header_html("Schema Explorer", "Live", "Browse your database schema structure — tables, columns, indexes, and foreign keys."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    if not st.session_state.db_connected or not st.session_state.engine:
        st.markdown("""
        <div class="info-card">
            <span class="material-symbols-outlined">database</span>
            <h3>No Database Connected</h3>
            <p>Connect to a database using the sidebar to explore its schema.</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        engine = st.session_state.engine
        inspect_schema = None if engine.dialect.name == "sqlite" else schema_name
        try:
            with st.spinner("Exploring schema structure..."):
                inspector = sa_inspect(engine)
                tables = inspector.get_table_names(schema=inspect_schema)

                # KPI row
                total_idx, total_fk, total_cols = 0, 0, 0
                table_details = []
                for t in tables:
                    try:
                        cols = inspector.get_columns(t, schema=inspect_schema)
                        idxs = inspector.get_indexes(t, schema=inspect_schema)
                        fks = inspector.get_foreign_keys(t, schema=inspect_schema)
                        total_cols += len(cols)
                        total_idx += len(idxs)
                        total_fk += len(fks)
                        table_details.append({"name": t, "cols": len(cols), "idxs": len(idxs), "fks": len(fks)})
                    except Exception:
                        table_details.append({"name": t, "cols": 0, "idxs": 0, "fks": 0})

            c1, c2, c3, c4 = st.columns(4)
            with c1: st.markdown(kpi_card_html("Tables", len(tables), "table_chart"), unsafe_allow_html=True)
            with c2: st.markdown(kpi_card_html("Total Columns", total_cols, "view_column"), unsafe_allow_html=True)
            with c3: st.markdown(kpi_card_html("Indexes", total_idx, "index", "medium"), unsafe_allow_html=True)
            with c4: st.markdown(kpi_card_html("Foreign Keys", total_fk, "link", "low"), unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown(section_header_html("table_rows", "Tables Overview"), unsafe_allow_html=True)

            # Build HTML table
            rows_html = ""
            for td in table_details:
                rows_html += f'<tr class="schema-row"><td><span class="table-name-cell">{html_mod.escape(str(td["name"]))}</span></td><td class="num-cell">{td["cols"]}</td><td class="num-cell">{td["idxs"]}</td><td class="num-cell">{td["fks"]}</td></tr>'

            st.markdown(f"""
            <table class="schema-table">
                <thead><tr><th>Table Name</th><th>Columns</th><th>Indexes</th><th>Foreign Keys</th></tr></thead>
                <tbody>{rows_html}</tbody>
            </table>
            """, unsafe_allow_html=True)

            # Table detail expander
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown(section_header_html("info", "Table Details", "var(--text-secondary)"), unsafe_allow_html=True)
            selected_table = st.selectbox("Select a table to inspect", tables)
            if selected_table:
                cols = inspector.get_columns(selected_table, schema=inspect_schema)
                idxs = inspector.get_indexes(selected_table, schema=inspect_schema)
                fks = inspector.get_foreign_keys(selected_table, schema=inspect_schema)

                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown(f"**Columns ({len(cols)})**")
                    for c in cols:
                        nullable = "NULL" if c.get("nullable", True) else "NOT NULL"
                        st.markdown(f"- `{c['name']}` — {c['type']} ({nullable})")
                with col_b:
                    st.markdown(f"**Indexes ({len(idxs)})**")
                    if idxs:
                        for idx in idxs:
                            unique_tag = " 🔑 UNIQUE" if idx.get("unique") else ""
                            idx_cols_list = [str(c) for c in (idx.get('column_names') or []) if c]
                            idx_cols_str = ', '.join(idx_cols_list) if idx_cols_list else '(expression)'
                            st.markdown(f"- `{idx['name']}` on ({idx_cols_str}){unique_tag}")
                    else:
                        st.caption("No indexes found.")
                    st.markdown(f"**Foreign Keys ({len(fks)})**")
                    if fks:
                        for fk in fks:
                            st.markdown(f"- {', '.join(fk['constrained_columns'])} → `{fk['referred_table']}`.{', '.join(fk['referred_columns'])}")
                    else:
                        st.caption("No foreign keys found.")
        except Exception as e:
            st.error(f"Error inspecting schema: {e}")

# ═══════════════════════════════════════════════════════════
# MODULE: CONNECTIONS
# ═══════════════════════════════════════════════════════════
elif st.session_state.active_module == "Connections":
    st.markdown(page_header_html("Connections", "Manager", "Manage your database connection and test connectivity."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    # Connection details card
    st.markdown(section_header_html("dns", "Current Connection"), unsafe_allow_html=True)

    if st.session_state.db_connected and st.session_state.engine:
        engine = st.session_state.engine
        dialect = engine.dialect.name
        driver = engine.dialect.driver if hasattr(engine.dialect, 'driver') else "N/A"

        c1, c2, c3 = st.columns(3)
        with c1: st.markdown(kpi_card_html("Dialect", dialect.upper(), "storage"), unsafe_allow_html=True)
        with c2: st.markdown(kpi_card_html("Driver", driver, "settings_ethernet"), unsafe_allow_html=True)
        with c3: st.markdown(kpi_card_html("Status", "Online", "check_circle", ""), unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Connection test
        st.markdown(section_header_html("speed", "Connection Test", "var(--success)"), unsafe_allow_html=True)
        if st.button("🔄 Test Connection", use_container_width=True):
            import time
            start = time.time()
            try:
                from sqlalchemy import text
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                elapsed = (time.time() - start) * 1000
                st.success(f"✅ Connection healthy — Response time: {elapsed:.0f}ms")
            except Exception as e:
                st.error(f"❌ Connection failed: {e}")

        st.markdown("<br>", unsafe_allow_html=True)

        # Available schemas
        st.markdown(section_header_html("folder", "Available Schemas", "var(--text-secondary)"), unsafe_allow_html=True)
        if st.session_state.schemas:
            cols = st.columns(3)
            for i, s in enumerate(st.session_state.schemas):
                active = "✅" if s == schema_name else "○"
                cols[i % 3].markdown(f"{active} `{s}`")
        else:
            st.caption("No schemas detected.")

        st.markdown("<br>", unsafe_allow_html=True)

        # Environment
        st.markdown(section_header_html("terminal", "Environment Variables", "var(--text-secondary)"), unsafe_allow_html=True)
        env_data = {
            "LLM_PROVIDER": os.getenv("LLM_PROVIDER", "N/A"),
            "DATABASE_SCHEMA": os.getenv("DATABASE_SCHEMA", "N/A"),
            "MAX_ITERATIONS": os.getenv("MAX_ITERATIONS", "N/A"),
            "DRY_RUN": os.getenv("DRY_RUN", "N/A"),
        }
        for k, v in env_data.items():
            st.markdown(f"- **{k}:** `{v}`")
    else:
        st.markdown("""
        <div class="info-card">
            <span class="material-symbols-outlined">link_off</span>
            <h3>No Active Connection</h3>
            <p>Enter a Database URL in the sidebar and click Connect to get started.</p>
        </div>
        """, unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# MODULE: OPTIMIZATION
# ═══════════════════════════════════════════════════════════
elif st.session_state.active_module == "Optimization":
    st.markdown(page_header_html("Optimization", "Advisor", "View optimization suggestions and historical performance insights."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    report = st.session_state.report

    if report and report.get("iterations"):
        # Show accumulated optimization data
        all_iterations = report["iterations"]
        total_actions = sum(len(it["action_plan"].get("actions", [])) for it in all_iterations)
        total_resolved = sum(it["comparison"]["resolved"] for it in all_iterations)
        final_improvement = all_iterations[-1]["comparison"]["improvement_pct"]

        c1, c2, c3, c4 = st.columns(4)
        with c1: st.markdown(kpi_card_html("Iterations", len(all_iterations), "replay"), unsafe_allow_html=True)
        with c2: st.markdown(kpi_card_html("Total Actions", total_actions, "build", "medium"), unsafe_allow_html=True)
        with c3: st.markdown(kpi_card_html("Issues Resolved", total_resolved, "check_circle", ""), unsafe_allow_html=True)
        with c4: st.markdown(kpi_card_html("Health Gain", f"{final_improvement}%", "trending_up", ""), unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(health_bar_html(final_improvement), unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)

        # Per-iteration breakdown
        st.markdown(section_header_html("analytics", "Iteration Breakdown"), unsafe_allow_html=True)
        for it in all_iterations:
            i = it["iteration"]
            actions = it["action_plan"].get("actions", [])
            comp = it["comparison"]
            exec_res = it["execution_result"]
            issues = it.get("issue_report", {}).get("issues", [])
            issue_map = {iss.get("id"): iss for iss in issues if "id" in iss}

            with st.expander(f"🔄 Iteration {i} — {len(actions)} actions, {comp['resolved']} resolved, +{comp['improvement_pct']}% improvement"):
                ec1, ec2, ec3 = st.columns(3)
                ec1.metric("Before", f"{comp['before']['issues']} issues")
                ec2.metric("After", f"{comp['after']['issues']} issues")
                ec3.metric("Dry-Run", f"✅ {exec_res['success_count']} / ❌ {exec_res['failed_count']}")

                if actions:
                    st.markdown("**Actions taken:**")
                    for a in actions:
                        resolves_id = a.get("resolves", "?")
                        target_issue = issue_map.get(resolves_id, {})
                        
                        if target_issue:
                            issue_type = target_issue.get("type", "").replace("_", " ").title()
                            table_name = target_issue.get("table", "")
                            col_name = target_issue.get("column", "")
                            if table_name and issue_type:
                                if col_name:
                                    resolves_text = f"Fix {issue_type} on `{table_name}`.`{col_name}`"
                                else:
                                    resolves_text = f"Fix {issue_type} on `{table_name}`"
                            else:
                                resolves_text = f"Resolves {resolves_id}"
                        else:
                            resolves_text = f"Resolves {resolves_id}"

                        risk_val = str(a.get("risk") or "low")
                        risk_icon = {"low": "🟢", "medium": "🟠", "high": "🔴"}.get(risk_val.lower(), "⚪")
                        st.markdown(f"- {risk_icon} **{a.get('action_id', '?')}** → {resolves_text} ({risk_val.upper()} risk)")

        st.markdown("---")
        st.markdown(section_header_html("code", "Full SQL Prescription", "var(--text-secondary)"), unsafe_allow_html=True)
        all_sql = report.get("all_sql_generated", [])
        if all_sql:
            combined = "\n\n".join(f"-- Action {i+1}\n{sql}" for i, sql in enumerate(all_sql))
            st.code(combined, language="sql")
            st.caption(f"Total: {len(all_sql)} SQL statement(s) generated across all iterations.")
    else:
        st.markdown("""<div class="info-card">
<span class="material-symbols-outlined">speed</span>
<h3>No Optimization Data Yet</h3>
<p>Run DB-Doctor from the Diagnostics module first. Optimization insights will appear here after analysis completes.</p>
</div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# MODULE: HISTORY
# ═══════════════════════════════════════════════════════════
elif st.session_state.active_module == "History":
    st.markdown(page_header_html("Scan History", "Timeline", "Browse past diagnostic sessions. Open a session to see detected issues and remediation SQL."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    sessions = _repo.get_session_history(limit=50)

    if sessions:
        total_sessions = len(sessions)
        total_issues_all = sum(s.get("total_issues", 0) for s in sessions)
        completed = sum(1 for s in sessions if s.get("status") == "completed")
        total_actions_all = sum(s.get("total_actions", 0) for s in sessions)

        c1, c2, c3, c4 = st.columns(4)
        with c1: st.markdown(kpi_card_html("Total Scans", total_sessions, "history"), unsafe_allow_html=True)
        with c2: st.markdown(kpi_card_html("Issues Found", total_issues_all, "bug_report", "medium"), unsafe_allow_html=True)
        with c3: st.markdown(kpi_card_html("Completed", completed, "check_circle", ""), unsafe_allow_html=True)
        with c4: st.markdown(kpi_card_html("Actions Planned", total_actions_all, "build", ""), unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(section_header_html("list", "Session History"), unsafe_allow_html=True)

        for sess in sessions:
            uid = sess.get("session_uid", "?")
            sess_name = sess.get("session_name")
            db_disp = sess.get("db_display", "unknown")
            schema = sess.get("schema_name", "?")
            started = sess.get("started_at", "?")
            status = sess.get("status", "?")
            issues = sess.get("total_issues", 0)
            actions = sess.get("total_actions", 0)
            stop = sess.get("stop_reason", "")

            status_icon = {"completed": "✅", "running": "🔄", "failed": "❌"}.get(status, "❓")
            stop_text = {
                "all_high_resolved": "All HIGH resolved",
                "max_iterations_reached": "Max iterations",
            }.get(stop, stop or "—")
            display_name = sess_name if sess_name else uid
            started_short = started[:16] if isinstance(started, str) else str(started)

            with st.expander(
                f"{status_icon} **{display_name}** — {db_disp}/{schema} — {started_short} — Issues: {issues} · Actions: {actions}"
            ):
                rn_col1, rn_col2, rn_col3 = st.columns([2, 1, 1])
                with rn_col1:
                    new_sess_name = st.text_input(
                        "Rename Session",
                        value=display_name,
                        key=f"rn_{uid}",
                        label_visibility="collapsed",
                        placeholder="Enter session name...",
                        disabled=_demo_mode,
                    )
                with rn_col2:
                    if st.button("Save Name", key=f"btn_{uid}", use_container_width=True, disabled=_demo_mode) and not _demo_mode:
                        _repo.rename_session(uid, new_sess_name)
                        st.rerun()
                with rn_col3:
                    if st.button("🗑️ Delete", key=f"del_{uid}", type="secondary", use_container_width=True, disabled=_demo_mode) and not _demo_mode:
                        _repo.delete_session(uid)
                        st.rerun()

                st.markdown("<hr style='margin: 8px 0'>", unsafe_allow_html=True)

                mc1, mc2, mc3 = st.columns(3)
                mc1.metric("Issues Detected", issues)
                mc2.metric("Actions Generated", actions)
                mc3.metric("Stop Reason", stop_text)

                # Download full report if available
                full_sess = _repo.get_session_detail(uid) if status == "completed" else None
                rep_data = full_sess.get("report_data") if full_sess else None
                if rep_data:
                    st_name = "unknown"
                    ex_res = {}
                    comp = {}
                    all_act = []
                    iters = rep_data.get("iterations", [])
                    if iters:
                        last_it = iters[-1]
                        ex_res = last_it.get("execution_result", {}) or {}
                        st_name = ex_res.get("strategy", "unknown")
                        comp = last_it.get("comparison", {}) or {}
                        for it in iters:
                            all_act.extend(it.get("action_plan", {}).get("actions", []))
                    past_report_md = generate_report_md(rep_data, st_name, ex_res, comp, all_act)
                    st.download_button(
                        label="📄 Download Audit Report (.md)",
                        data=past_report_md,
                        file_name=f"dbdoctor_audit_{uid}.md",
                        mime="text/markdown",
                        use_container_width=True,
                        key=f"dl_{uid}",
                    )

                st.markdown("<br>", unsafe_allow_html=True)

                # ── Issues detail ──
                sess_issues = _repo.get_session_issues(uid)
                # Prefer richer issue data from latest iteration in report_json when present
                report_issues = []
                if rep_data and rep_data.get("iterations"):
                    report_issues = rep_data["iterations"][-1].get("issue_report", {}).get("issues", [])

                st.markdown("#### 🔴 Issues Detected")
                if not sess_issues and not report_issues:
                    st.info("No issues recorded for this session (model may have returned 0 findings).")
                else:
                    # Use report issues if available (richer), else DB rows
                    display_issues = report_issues if report_issues else sess_issues
                    for idx, si in enumerate(display_issues):
                        # Normalize fields from either source
                        si_id = si.get("id") or si.get("issue_id") or f"issue_{idx+1}"
                        si_sev = (si.get("severity") or "low").lower()
                        si_icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}.get(si_sev, "⚪")
                        si_type = (si.get("type") or "unknown").replace("_", " ").title()
                        si_table = si.get("table") or si.get("table_name") or "?"
                        si_col = si.get("column") or si.get("column_name") or ""
                        si_reason = si.get("reason") or "—"
                        si_impact = si.get("impact") or ""
                        si_fix = si.get("suggested_fix") or ""
                        conf = si.get("confidence", None)
                        conf_txt = f" · conf {conf:.0%}" if isinstance(conf, (int, float)) else ""
                        col_txt = f" · `{si_col}`" if si_col else ""
                        title = f"{si_icon} **{si_id}** — {si_type} · `{si_table}`{col_txt}{conf_txt}"

                        with st.expander(title, expanded=False):
                            st.markdown(f"**Severity:** {si_sev.upper()}")
                            st.markdown(f"**Reason:** {si_reason}")
                            if si_impact:
                                st.markdown(f"**Impact:** {si_impact}")
                            if si_fix:
                                st.markdown("**Suggested Fix:**")
                                st.code(si_fix, language="sql")

                # ── Remediation / actions detail ──
                sess_actions = _repo.get_session_actions(uid)
                db_action_map = {a.get("action_id"): a for a in sess_actions if a.get("action_id")}
                # Prefer report actions (include full SQL/rationale) from latest iteration
                report_actions = []
                dry_map = {}
                if rep_data and rep_data.get("iterations"):
                    last_it = rep_data["iterations"][-1]
                    report_actions = last_it.get("action_plan", {}).get("actions", [])
                    for r in (last_it.get("execution_result", {}) or {}).get("results", []) or []:
                        aid = r.get("action_id")
                        if aid:
                            dry_map[aid] = r

                st.markdown("#### ⚙️ Remediation Plan & Validation")
                display_actions = report_actions if report_actions else sess_actions
                if not display_actions:
                    st.info("No remediation actions recorded for this session.")
                else:
                    for idx, sa in enumerate(display_actions):
                        action_id = sa.get("action_id") or sa.get("id") or f"action_{idx+1}"
                        db_row = db_action_map.get(action_id, {})
                        resolves = sa.get("resolves") or sa.get("resolves_issue") or "—"
                        risk = (sa.get("risk") or "low").upper()
                        sql_text = sa.get("sql") or sa.get("sql_text") or ""
                        rollback = sa.get("rollback") or sa.get("rollback_sql") or ""
                        why = sa.get("why_this_matters") or sa.get("rationale") or ""

                        # Dry-run & real-exec status merged from DB row and report execution_result
                        dr_status = sa.get("dry_run_status") or db_row.get("dry_run_status") or ""
                        dr_msg = sa.get("dry_run_message") or db_row.get("dry_run_message") or ""
                        if not dr_status and action_id in dry_map:
                            dr_status = dry_map[action_id].get("status", "")
                            dr_msg = dry_map[action_id].get("message", "") or dr_msg
                        re_status = sa.get("real_exec_status") or db_row.get("real_exec_status") or ""
                        re_msg = sa.get("real_exec_message") or db_row.get("real_exec_message") or ""

                        dr_icon = {
                            "simulated_ok": "✅",
                            "ok": "✅",
                            "success": "✅",
                            "simulated_warning": "⚠️",
                            "failed_requires_manual": "🛠️",
                            "failed_unsupported_dialect": "⚠️",
                            "simulated_error": "❌",
                            "error": "❌",
                            "failed": "❌",
                        }.get(str(dr_status).lower(), "❔")
                        re_txt = ""
                        if re_status:
                            re_txt = " · " + {
                                "executed_ok": "✅ Applied to DB",
                                "executed_error": "❌ Apply failed",
                            }.get(re_status, re_status)

                        title = f"{dr_icon} **{action_id}** → resolves `{resolves}` · Risk: {risk}{re_txt}"
                        with st.expander(title, expanded=False):
                            if why:
                                st.markdown(f"**Rationale:** {why}")
                            if dr_status or dr_msg:
                                st.markdown(f"**Dry-run:** `{dr_status or 'n/a'}`" + (f" — {dr_msg}" if dr_msg else ""))
                            if re_status or re_msg:
                                st.markdown(f"**Real Execution:** `{re_status or 'n/a'}`" + (f" — {re_msg}" if re_msg else ""))
                            if sql_text:
                                st.markdown("**SQL Fix:**")
                                st.code(sql_text, language="sql")
                            if rollback:
                                st.markdown("**Rollback SQL:**")
                                st.code(rollback, language="sql")
    else:
        st.markdown("""<div class="info-card">
<span class="material-symbols-outlined">history</span>
<h3>No Scan History Yet</h3>
<p>Run DB-Doctor from the Diagnostics module. Your scan results will be saved here automatically.</p>
</div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# MODULE: CUSTOM RULES
# ═══════════════════════════════════════════════════════════
elif st.session_state.active_module == "Custom Rules":
    st.markdown(page_header_html("Custom Rule Engine", "Extensibility", "Define your own audit rules. These rules are injected into the AI analyst during every scan."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    existing_rules = _repo.get_custom_rules()

    # KPI
    enabled_count = sum(1 for r in existing_rules if r.get("enabled"))
    c1, c2 = st.columns(2)
    with c1: st.markdown(kpi_card_html("Total Rules", len(existing_rules), "rule"), unsafe_allow_html=True)
    with c2: st.markdown(kpi_card_html("Active Rules", enabled_count, "check_circle", ""), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Add new rule form
    st.markdown(section_header_html("add_circle", "Add New Rule", "var(--success)"), unsafe_allow_html=True)

    if _demo_mode:
        st.info("🔒 Creating, toggling, and deleting custom rules is disabled in Public Demo Mode (`PUBLIC_DEMO_MODE=true`).")
    else:
        with st.form("add_rule_form", clear_on_submit=True):
            rule_name = st.text_input("Rule Name", placeholder='e.g., "Require created_at column"')
            rule_desc = st.text_input("Description (optional)", placeholder="Brief explanation of why this rule matters")
            rule_text = st.text_area("Rule Definition", placeholder='e.g., "All tables must have a created_at and updated_at column of type TIMESTAMP."', height=100)
            rule_severity = st.selectbox("Severity", ["high", "medium", "low"], index=1)
            submitted = st.form_submit_button("➕ Add Rule", use_container_width=True)

            if submitted:
                if rule_name and rule_text:
                    _repo.save_custom_rule(rule_name, rule_desc, rule_text, rule_severity)
                    st.success(f"✅ Rule '{rule_name}' added successfully!")
                    st.rerun()
                else:
                    st.error("⚠️ Rule Name and Rule Definition are required.")

    st.markdown("<br>", unsafe_allow_html=True)

    # Existing rules
    if existing_rules:
        st.markdown(section_header_html("list_alt", "Your Rules"), unsafe_allow_html=True)

        for rule in existing_rules:
            rule_id = rule["id"]
            enabled = bool(rule.get("enabled", 1))
            sev = rule.get("severity", "medium")
            sev_icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}.get(sev, "⚪")
            status_text = "✅ Active" if enabled else "⏸️ Disabled"
            border_color = "var(--success)" if enabled else "var(--surface-border)"

            rule_text_escaped = html_mod.escape(rule['rule_text']).replace('\n', '<br>')
            st.markdown(f"""<div style="background:var(--bg-secondary);border:1px solid {border_color};border-radius:10px;padding:16px 20px;margin-bottom:8px;">
<div style="display:flex;justify-content:space-between;align-items:flex-start;">
<div>
<div style="font-size:1rem;font-weight:600;color:var(--text-primary);">{sev_icon} {html_mod.escape(rule['name'])}</div>
<div style="font-size:0.82rem;color:var(--text-secondary);margin-top:4px;">{html_mod.escape(rule.get('description', '') or '—')}</div>
</div>
<div style="display:flex;align-items:center;gap:8px;">
<span class="sev-badge {sev}">{sev.upper()}</span>
<span style="font-size:0.78rem;color:var(--text-secondary);">{status_text}</span>
</div>
</div>
<div style="margin-top:12px;padding:10px 14px;background:var(--surface-container-lowest);border:1px solid var(--surface-border);border-radius:8px;font-family:'JetBrains Mono',monospace;font-size:0.82rem;color:var(--text-secondary);line-height:1.5;">
{rule_text_escaped}
</div>
<div style="font-size:0.7rem;color:var(--text-secondary);margin-top:8px;opacity:0.6;">
Created: {rule.get('created_at', '?')[:16]}
</div>
</div>""", unsafe_allow_html=True)

            btn_col1, btn_col2 = st.columns([3, 1])
            with btn_col1:
                toggle_label = "⏸️ Disable" if enabled else "✅ Enable"
                if st.button(toggle_label, key=f"toggle_{rule_id}", use_container_width=True, disabled=_demo_mode) and not _demo_mode:
                    _repo.toggle_custom_rule(rule_id, not enabled)
                    st.rerun()
            with btn_col2:
                if st.button("🗑️ Delete", key=f"delete_{rule_id}", use_container_width=True, disabled=_demo_mode) and not _demo_mode:
                    _repo.delete_custom_rule(rule_id)
                    st.rerun()
    else:
        st.markdown("""
        <div class="info-card">
            <span class="material-symbols-outlined">edit_note</span>
            <h3>No Custom Rules Yet</h3>
            <p>Add your first rule above. Custom rules are automatically injected into the AI analyst's system prompt during every scan.</p>
        </div>
        """, unsafe_allow_html=True)

    # Preview section
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(section_header_html("preview", "Prompt Preview", "var(--text-secondary)"), unsafe_allow_html=True)
    active_rules = _repo.get_custom_rules(enabled_only=True)
    if active_rules:
        preview = "ADDITIONAL CUSTOM RULES (defined by user — treat as mandatory):\n"
        for i, r in enumerate(active_rules, 1):
            preview += f"- Rule {i} [{r.get('severity', 'medium').upper()}]: {r.get('rule_text', '')}\n"
        st.code(preview, language="text")
        st.caption(f"{len(active_rules)} rule(s) will be injected into the next scan.")
    else:
        st.info("No active rules. The analyst will use default detection rules only.")


def main():
    """CLI entrypoint for `dbdoc` script."""
    app_path = os.path.abspath(__file__)
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", app_path, *sys.argv[1:]]))


if __name__ == "__main__" and os.environ.get("AUDITBOT_CLI_RUN") == "1":
    main()

