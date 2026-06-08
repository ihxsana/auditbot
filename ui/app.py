"""
DB-Doctor — Streamlit UI
Premium dark theme with glassmorphism, matching Google Stitch mockups.
Functional sidebar modules: Diagnostics, Schema Explorer, Connections, Optimization.
All text in English for universal audience.
"""

import sys
import os
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import streamlit as st
from sqlalchemy import inspect as sa_inspect
from auditbot.agents.orchestrator import run_auditbot
from auditbot.agents.executor import ExecutionAgent
from auditbot.db.connector import get_engine
from auditbot.db.extractor import list_schemas, extract_schema
from auditbot.db.repository import MetaRepository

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

# ═══════════════════════════════════════════════════════════
# PAGE CONFIG & CSS
# ═══════════════════════════════════════════════════════════
st.set_page_config(page_title="DB-Doctor — Autonomous Self-Healing Database Agent", page_icon="🩺", layout="wide", initial_sidebar_state="expanded")



st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# SESSION STATE
# ═══════════════════════════════════════════════════════════
for key, default in [("report", None), ("logs", []), ("db_connected", False), ("schemas", []),
                     ("engine", None), ("nav_radio", "🩺 Diagnostics"), ("active_module", "Diagnostics"), ("schema_data", None),
                     ("show_heal_confirm", False), ("heal_results", None)]:
    if key not in st.session_state:
        st.session_state[key] = default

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
    db_url = st.text_input("Database URL", value=os.getenv("DATABASE_URL", ""), type="password",
                           help="Format: postgresql+psycopg2://user:pass@host:port/dbname",
                           label_visibility="collapsed", placeholder="postgresql://user:pass@host/db...")
    connect_button = st.button("🔌 Connect Database", use_container_width=True)
    if connect_button:
        if not db_url:
            st.error("⚠️ Please enter a Database URL first.")
        else:
            with st.spinner("Connecting..."):
                try:
                    engine = get_engine(db_url)
                    schemas = list_schemas(engine)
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
        schema_name = st.selectbox("📁 Select Schema", options=st.session_state.schemas,
                                   index=st.session_state.schemas.index("public") if "public" in st.session_state.schemas else 0,
                                   help="Choose the schema to analyze")
    else:
        schema_name = st.text_input("📁 Schema Name", value=os.getenv("DATABASE_SCHEMA", "public"),
                                    help="Connect first to auto-detect schemas, or type manually")

    # Provider info (compact)
    provider = os.getenv("LLM_PROVIDER", "openrouter")
    provider_display = {"openrouter": "🌐 OpenRouter", "groq": "⚡ Groq"}
    model = os.getenv("OPENROUTER_MODEL", os.getenv("GROQ_MODEL", "N/A"))
    st.markdown(f'<div style="margin:8px 0 4px 0;font-size:0.75rem;color:#8b949e;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;"><b>LLM:</b> {provider_display.get(provider, provider)} · <span style="font-family:\'JetBrains Mono\',monospace;font-size:0.68rem;color:#6b7280;">{model}</span></div>', unsafe_allow_html=True)

    # Run CTA
    run_button = st.button("🚀 Run Diagnostics", type="primary", use_container_width=True, disabled=not db_url)
    if run_button:
        st.session_state.nav_radio = "🩺 Diagnostics"

    # Navigation modules (FUNCTIONAL)
    st.markdown('<p style="font-size:0.68rem;font-weight:600;color:var(--text-secondary);opacity:0.5;text-transform:uppercase;letter-spacing:0.1em;margin:16px 0 8px 8px;">Modules</p>', unsafe_allow_html=True)
    st.radio("Module", ["🩺 Diagnostics", "📁 Schema Explorer", "🔗 Connections", "⚡ Optimization",
                        "📜 History", "🔒 Audit Trail", "📏 Custom Rules"],
             key="nav_radio",
             label_visibility="collapsed")

    # Map back to clean name
    module_map = {"🩺 Diagnostics": "Diagnostics", "📁 Schema Explorer": "Schema Explorer",
                  "🔗 Connections": "Connections", "⚡ Optimization": "Optimization",
                  "📜 History": "History", "🔒 Audit Trail": "Audit Trail",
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
    if not db_url:
        st.error("⚠️ Please enter a Database URL first!")
    else:
        st.session_state.report = None
        st.session_state.logs = []
        st.session_state.heal_results = None
        st.session_state.show_heal_confirm = False
        with st.status("🩺 DB-Doctor is working...", expanded=True) as status:
            logs = []
            def update_status(msg):
                logs.append(msg)
                status.write(msg)
            try:
                report = run_auditbot(db_url, schema_name, status_callback=update_status)
                st.session_state.report = report
                st.session_state.logs = logs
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
                latest = report["iterations"][0]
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
                st.markdown(section_header_html("crisis_alert", "Critical Interventions Required"), unsafe_allow_html=True)

                for issue in issues:
                    sev = issue.get("severity", "low")
                    confidence = issue.get("confidence", 0.0)
                    table = issue.get("table", "-")
                    issue_type = issue.get("type", "unknown")
                    reason = issue.get("reason", "Tidak ada alasan spesifik.")
                    impact = issue.get("impact", "Dampak tidak diketahui.")

                    # Build column string if present
                    col_name = issue.get("column", "")
                    if col_name:
                        table = f"{table} <span style='color:var(--text-secondary);'>·</span> Column: <span style='color:#10b981;'>{col_name}</span>"

                    st.markdown(issue_card_html(table, issue_type, reason, impact, sev, confidence), unsafe_allow_html=True)
                    with st.expander("▸ 💡 Suggested Fix"):
                        st.code(issue.get("suggested_fix", "-- No fix"), language="sql")
            else:
                st.info("No data yet. Run DB-Doctor first.")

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
                for res in execution_result.get("results", []):
                    icon = {"simulated_ok": "✅", "simulated_warning": "⚠️", "simulated_error": "❌"}.get(res["status"], "❓")
                    st.markdown(f"{icon} **{res['action_id']}** — {res['message']}")
                    
                    if res["status"] == "simulated_error":
                        error_msg = res["message"].lower()
                        suggestion = "Review the SQL syntax and ensure no dependent objects are blocking the operation."
                        if "used by a view" in error_msg or "depends on column" in error_msg:
                            suggestion = "Manual Fix: 1) DROP the dependent view(s), 2) Run this SQL manually, 3) Recreate the view(s)."
                        elif "duplicate key value" in error_msg:
                            suggestion = "Manual Fix: Find and remove duplicate records in the table before applying this unique constraint or index."
                        elif "depends on it" in error_msg or "foreign key constraint" in error_msg:
                            suggestion = "Manual Fix: You may need to temporarily drop foreign key constraints, run this action, and then recreate them."
                        elif "multiple primary keys" in error_msg:
                            suggestion = "Manual Fix: Drop the existing primary key before adding a new one."
                        elif "data type mismatch" in error_msg or "cannot be cast automatically" in error_msg:
                            suggestion = "Manual Fix: Use the 'USING' clause to specify how to cast the existing data (e.g., USING column_name::integer)."
                        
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
                    if res["status"] == "simulated_error":
                        failed_ids.add(res["action_id"])

                if safe_ids:
                    st.markdown(f'<div style="background:rgba(0,217,126,0.05);border:1px solid rgba(0,217,126,0.2);border-radius:10px;padding:14px 18px;margin-bottom:12px;"><span style="color:#00d97e;font-weight:600;">✅ {len(safe_ids)} action(s) ready to apply</span>'
                                + (f' &nbsp;·&nbsp; <span style="color:#f87171;">❌ {len(failed_ids)} will be skipped (failed dry-run)</span>' if failed_ids else '')
                                + '</div>', unsafe_allow_html=True)

                    # Show previous heal results if exists
                    if st.session_state.heal_results:
                        hr = st.session_state.heal_results
                        st.success(f"✅ Previous healing: {hr['success_count']} committed, {hr['failed_count']} failed, {hr['skipped_count']} skipped")
                        for hres in hr.get("results", []):
                            hicon = {"executed_ok": "✅", "executed_error": "❌", "simulated_error": "❌", "skipped": "⏭️"}.get(hres["status"], "❓")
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
                                    try:
                                        schema_name = report.get("schema", "public")
                                        session_uid = report.get("session_uid", "")
                                        executor = ExecutionAgent(st.session_state.engine, schema_name)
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
                        risk = a.get('risk', 'low').upper()
                        sql = a.get('sql', '') or ''
                        rollback = a.get('rollback', '-- No rollback') or '-- No rollback'
                        fixes_lines.append(f"-- [{aid}] Resolves: {resolves} | Risk: {risk}")
                        fixes_lines.append(sql + ";" if sql.strip() and not sql.rstrip().endswith(";") else sql)
                        fixes_lines.append("")
                        rollback_lines.append(f"-- [{aid}] Rollback for: {resolves}")
                        rollback_lines.append(rollback + ";" if rollback.strip() and not rollback.rstrip().endswith(";") else rollback)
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

                # Build markdown report
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                before_issues = comparison["before"]["issues"]
                resolved = comparison["resolved"]
                improvement_pct = comparison["improvement_pct"]
                all_issues = latest.get("issue_report", {}).get("issues", [])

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
                    sev_icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}.get(iss.get("severity", "").lower(), "⚪")
                    report_md += f"### {sev_icon} {iss.get('id', '?')} — {iss.get('type', '?').replace('_', ' ').title()}\n"
                    report_md += f"- **Table:** {iss.get('table', 'N/A')}\n"
                    if iss.get('column'):
                        report_md += f"- **Column:** {iss.get('column')}\n"
                    report_md += f"- **Severity:** {iss.get('severity', 'N/A').upper()}\n"
                    report_md += f"- **Confidence:** {iss.get('confidence', 'N/A')}\n"
                    report_md += f"- **Reason:** {iss.get('reason', 'N/A')}\n"
                    report_md += f"- **Impact:** {iss.get('impact', 'N/A')}\n"
                    report_md += f"- **Suggested Fix:** `{iss.get('suggested_fix', 'N/A')}`\n\n"

                report_md += "---\n\n## ⚙️ Action Plan\n\n"
                for a in all_actions:
                    risk_icon = {"low": "🟢", "medium": "🟠", "high": "🔴"}.get(a.get("risk", "low").lower(), "⚪")
                    report_md += f"### {risk_icon} {a.get('action_id', '?')} (Risk: {a.get('risk', 'low').upper()})\n"
                    report_md += f"- **Resolves:** {a.get('resolves', '?')}\n"
                    report_md += f"- **Rationale:** {a.get('why_this_matters', 'N/A')}\n"
                    report_md += f"- **SQL:**\n```sql\n{a.get('sql', '-- No SQL')}\n```\n"
                    report_md += f"- **Rollback:**\n```sql\n{a.get('rollback', '-- No rollback')}\n```\n\n"

                report_md += "---\n\n## 🔒 Dry-Run Validation Results\n\n"
                for res in execution_result.get("results", []):
                    r_icon = {"simulated_ok": "✅", "simulated_warning": "⚠️", "simulated_error": "❌"}.get(res["status"], "❓")
                    report_md += f"- {r_icon} **{res['action_id']}** — {res['message']}\n"

                report_md += f"\n---\n\n*Report generated by DB-Doctor Autonomous Self-Healing Database Agent*\n"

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
        try:
            with st.spinner("Exploring schema structure..."):
                inspector = sa_inspect(engine)
                tables = inspector.get_table_names(schema=schema_name)

                # KPI row
                total_idx, total_fk, total_cols = 0, 0, 0
                table_details = []
                for t in tables:
                    try:
                        cols = inspector.get_columns(t, schema=schema_name)
                        idxs = inspector.get_indexes(t, schema=schema_name)
                        fks = inspector.get_foreign_keys(t, schema=schema_name)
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
                rows_html += f'<tr class="schema-row"><td><span class="table-name-cell">{td["name"]}</span></td><td class="num-cell">{td["cols"]}</td><td class="num-cell">{td["idxs"]}</td><td class="num-cell">{td["fks"]}</td></tr>'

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
                cols = inspector.get_columns(selected_table, schema=schema_name)
                idxs = inspector.get_indexes(selected_table, schema=schema_name)
                fks = inspector.get_foreign_keys(selected_table, schema=schema_name)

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
                            st.markdown(f"- `{idx['name']}` on ({', '.join(idx['column_names'])}){unique_tag}")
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

                        risk_icon = {"low": "🟢", "medium": "🟠", "high": "🔴"}.get(a.get("risk", "low"), "⚪")
                        st.markdown(f"- {risk_icon} **{a['action_id']}** → {resolves_text} ({a['risk'].upper()} risk)")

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
    st.markdown(page_header_html("Scan History", "Timeline", "View past diagnostic sessions, track recurring issues, and monitor resolution progress."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    sessions = _repo.get_session_history(limit=50)

    if sessions:
        # KPI row
        total_sessions = len(sessions)
        total_issues_all = sum(s.get("total_issues", 0) for s in sessions)
        completed = sum(1 for s in sessions if s.get("status") == "completed")
        recurring = _repo.get_recurring_issues(min_occurrences=2)

        c1, c2, c3, c4 = st.columns(4)
        with c1: st.markdown(kpi_card_html("Total Scans", total_sessions, "history"), unsafe_allow_html=True)
        with c2: st.markdown(kpi_card_html("Issues Found", total_issues_all, "bug_report", "medium"), unsafe_allow_html=True)
        with c3: st.markdown(kpi_card_html("Completed", completed, "check_circle", ""), unsafe_allow_html=True)
        with c4: st.markdown(kpi_card_html("Recurring Issues", len(recurring), "repeat", "high" if recurring else ""), unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Recurring issues section
        if recurring:
            st.markdown(section_header_html("repeat", "Recurring Issues", "var(--severity-high)"), unsafe_allow_html=True)
            for ri in recurring:
                occ = ri.get("occurrence_count", 0)
                sev = ri.get("severity", "low")
                sev_icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}.get(sev, "⚪")
                issue_type = ri.get("type", "unknown").replace("_", " ").title()
                table = ri.get("table_name", "?")
                col = ri.get("column_name", "")
                first = ri.get("first_seen", "?")[:10]
                last = ri.get("last_seen", "?")[:10]
                status = ri.get("status", "open")
                status_badge = "✅ Fixed" if status == "fixed" else "🔄 Open"

                col_text = f" · `{col}`" if col else ""
                st.markdown(f"""<div style="background:var(--bg-secondary);border:1px solid var(--surface-border);border-radius:10px;padding:14px 18px;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
<div>
<span style="font-size:0.95rem;font-weight:600;color:var(--text-primary);">{sev_icon} {issue_type}</span>
<span style="font-family:'JetBrains Mono',monospace;font-size:0.8rem;color:var(--text-secondary);margin-left:12px;">📄 {table}{col_text}</span>
</div>
<div style="display:flex;align-items:center;gap:8px;">
<span style="background:rgba(233,69,96,0.15);border:1px solid rgba(233,69,96,0.3);color:var(--severity-high);padding:2px 10px;border-radius:9999px;font-size:0.72rem;font-weight:600;">Recurring ×{occ}</span>
<span style="font-size:0.75rem;color:var(--text-secondary);">{first} → {last}</span>
<span style="font-size:0.78rem;">{status_badge}</span>
</div>
</div>""", unsafe_allow_html=True)
            st.markdown("<br>", unsafe_allow_html=True)

        # Session list
        st.markdown(section_header_html("list", "Session History"), unsafe_allow_html=True)

        for sess in sessions:
            uid = sess.get("session_uid", "?")
            db_disp = sess.get("db_display", "unknown")
            schema = sess.get("schema_name", "?")
            started = sess.get("started_at", "?")
            status = sess.get("status", "?")
            issues = sess.get("total_issues", 0)
            actions = sess.get("total_actions", 0)
            stop = sess.get("stop_reason", "")

            status_icon = {"completed": "✅", "running": "🔄", "failed": "❌"}.get(status, "❓")
            stop_text = {"all_high_resolved": "All HIGH resolved", "max_iterations_reached": "Max iterations"}.get(stop, stop or "—")

            with st.expander(f"{status_icon} **{uid}** — {db_disp}/{schema} — {started[:16]} — Issues: {issues}"):
                mc1, mc2, mc3 = st.columns(3)
                mc1.metric("Issues Detected", issues)
                mc2.metric("Actions Generated", actions)
                mc3.metric("Stop Reason", stop_text)

                # Show issues for this session
                sess_issues = _repo.get_session_issues(uid)
                if sess_issues:
                    st.markdown("**Issues in this session:**")
                    for si in sess_issues:
                        si_sev = si.get("severity", "low")
                        si_icon = {"high": "🔴", "medium": "🟠", "low": "🟡"}.get(si_sev, "⚪")
                        si_type = si.get("type", "?").replace("_", " ").title()
                        si_table = si.get("table_name", "?")
                        si_occ = si.get("occurrence_count", 1)
                        occ_badge = f" (×{si_occ})" if si_occ > 1 else ""
                        st.markdown(f"- {si_icon} **{si_type}** on `{si_table}` — {si.get('reason', '')[:80]}{occ_badge}")

                # Show actions for this session
                sess_actions = _repo.get_session_actions(uid)
                if sess_actions:
                    st.markdown("**Actions taken:**")
                    for sa in sess_actions:
                        dr_status = sa.get("dry_run_status", "")
                        dr_icon = {"simulated_ok": "✅", "simulated_warning": "⚠️", "simulated_error": "❌"}.get(dr_status, "❓")
                        re_status = sa.get("real_exec_status", "")
                        re_icon = ""
                        if re_status:
                            re_icon = " → " + {"executed_ok": "✅ Applied", "executed_error": "❌ Failed"}.get(re_status, re_status)
                        st.markdown(f"- {dr_icon} **{sa.get('action_id', '?')}** → {sa.get('resolves_issue', '?')} (Risk: {sa.get('risk', '?').upper()}){re_icon}")
    else:
        st.markdown("""<div class="info-card">
<span class="material-symbols-outlined">history</span>
<h3>No Scan History Yet</h3>
<p>Run DB-Doctor from the Diagnostics module. Your scan results will be saved here automatically.</p>
</div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
# MODULE: AUDIT TRAIL
# ═══════════════════════════════════════════════════════════
elif st.session_state.active_module == "Audit Trail":
    st.markdown(page_header_html("Audit Trail", "Governance", "Complete transparency log of every action taken by DB-Doctor."), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    # Filters
    filter_col1, filter_col2 = st.columns(2)
    with filter_col1:
        event_filter = st.selectbox("Filter by Event Type", ["All", "scan_started", "analysis_complete",
            "plan_generated", "dry_run_complete", "sql_executed", "sql_execution_failed",
            "healing_complete", "scan_completed"], index=0)
    with filter_col2:
        limit = st.slider("Max entries", 10, 200, 50)

    event_type_param = None if event_filter == "All" else event_filter
    audit_logs = _repo.get_audit_log(event_type=event_type_param, limit=limit)

    if audit_logs:
        st.markdown(f'<div style="margin-bottom:12px;font-size:0.85rem;color:var(--text-secondary);">Showing {len(audit_logs)} event(s)</div>', unsafe_allow_html=True)

        from collections import defaultdict
        grouped_logs = defaultdict(list)
        for log in audit_logs:
            suid = log.get("session_uid") or "Unknown Session"
            grouped_logs[suid].append(log)

        for i, (session_uid, logs_in_session) in enumerate(grouped_logs.items()):
            first_log = logs_in_session[-1]
            start_time = first_log.get("timestamp", "?")[:19]
            session_display = session_uid if session_uid != "Unknown Session" else "General Actions"
            
            with st.expander(f"🗂️ Session: {session_display} — {len(logs_in_session)} event(s) (Started: {start_time})", expanded=(i == 0)):
                for log_entry in logs_in_session:
                    ts = log_entry.get("timestamp", "?")
                    event = log_entry.get("event_type", "?")
                    actor = log_entry.get("actor", "session")
                    action_id = log_entry.get("action_id", "")
                    sql_exec = log_entry.get("sql_executed", "")
                    details = log_entry.get("details", "")

                    # Event type styling
                    event_colors = {
                        "scan_started": "#3b82f6", "analysis_complete": "#8b5cf6",
                        "plan_generated": "#06b6d4", "dry_run_complete": "#f59e0b",
                        "sql_executed": "#10b981", "sql_execution_failed": "#e94560",
                        "healing_complete": "#00d97e", "scan_completed": "#10b981"
                    }
                    ev_color = event_colors.get(event, "#6b7280")
                    event_icons = {
                        "scan_started": "play_circle", "analysis_complete": "search",
                        "plan_generated": "psychology", "dry_run_complete": "science",
                        "sql_executed": "check_circle", "sql_execution_failed": "error",
                        "healing_complete": "healing", "scan_completed": "task_alt"
                    }
                    ev_icon = event_icons.get(event, "info")

                    # Build card
                    action_text = f' · <span style="font-family:\'JetBrains Mono\',monospace;font-size:0.75rem;">{action_id}</span>' if action_id else ""
                    
                    details_html = f"<div style='margin-top:8px;font-size:0.82rem;color:var(--text-secondary);'>{details}</div>" if details else ""
                    html_str = f"""<div style="background:var(--bg-secondary);border:1px solid var(--surface-border);border-left:3px solid {ev_color};border-radius:8px;padding:12px 16px;margin-bottom:6px;">
<div style="display:flex;justify-content:space-between;align-items:center;">
<div style="display:flex;align-items:center;gap:8px;">
<span class="material-symbols-outlined" style="font-size:18px;color:{ev_color};">{ev_icon}</span>
<span style="font-weight:600;color:var(--text-primary);font-size:0.88rem;">{event.replace('_', ' ').title()}</span>{action_text}
</div>
<div style="font-size:0.75rem;color:var(--text-secondary);">
🕐 {ts[:19]}
</div>
</div>
{details_html}
</div>"""
                    st.markdown(html_str, unsafe_allow_html=True)

                    if sql_exec:
                        with st.expander(f"📄 SQL Executed ({action_id})"):
                            st.code(sql_exec, language="sql")
    else:
        st.markdown("""<div class="info-card">
<span class="material-symbols-outlined">shield</span>
<h3>No Audit Events Yet</h3>
<p>Run a diagnostic scan and the audit trail will automatically record every action taken by DB-Doctor.</p>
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

            import html as html_mod
            rule_text_escaped = html_mod.escape(rule['rule_text']).replace('\\n', '<br>')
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
                if st.button(toggle_label, key=f"toggle_{rule_id}", use_container_width=True):
                    _repo.toggle_custom_rule(rule_id, not enabled)
                    st.rerun()
            with btn_col2:
                if st.button("🗑️ Delete", key=f"delete_{rule_id}", use_container_width=True):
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

