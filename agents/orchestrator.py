"""
DB-Doctor — Orchestrator Agent
Main entry point. Runs the full multi-agent loop:
  Observe → Analyze → Plan → Execute → Compare → (repeat)
"""

import os
import logging
from auditbot.db.connector import get_engine
from auditbot.db.extractor import extract_schema
from auditbot.db.repository import MetaRepository
from auditbot.agents.analyst import SchemaAnalystAgent
from auditbot.agents.planner import OptimizationPlannerAgent
from auditbot.agents.executor import ExecutionAgent
from auditbot.utils.model_catalog import resolve_model

logger = logging.getLogger("auditbot.agents.orchestrator")


def run_auditbot(
    db_uri: str,
    schema_name: str,
    status_callback=None,
    model_override: str = None,
    provider_override: str = None,
) -> dict:
    """
    Main entry point. Jalankan full agent loop.

    Args:
        db_uri: Database connection URI
        schema_name: Schema name to analyze (e.g., "public")
        status_callback: function(message: str) untuk update UI real-time
        model_override: Optional model ID override (does not mutate os.environ)
        provider_override: Optional provider override (does not mutate os.environ)

    Returns:
        FinalReport dict
    """
    MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "2"))
    is_dry_run = os.getenv("DRY_RUN", "true").strip().lower() != "false"

    def log(msg):
        logger.info(msg)
        if status_callback:
            status_callback(msg)

    # ── SETUP ──────────────────────────────────────────
    log("🔌 Connecting to database...")
    try:
        engine = get_engine(db_uri)
    except ConnectionError as e:
        log(f"❌ {e}")
        raise

    # Initialize persistence layer
    repo = MetaRepository()

    # Safe database name extraction (hide credentials)
    if "@" in db_uri:
        db_display = db_uri.split("@")[-1]
    elif db_uri.lower().startswith("sqlite"):
        db_display = db_uri.rsplit("/", 1)[-1] or "sqlite"
    else:
        db_display = "database"

    # Human-readable session label: <db_name> · <model>
    db_name = db_display.rsplit("/", 1)[-1] if db_display else "database"
    provider = (provider_override or os.getenv("LLM_PROVIDER", "9router")).strip().lower()
    if model_override:
        model_name = resolve_model(model_override) if provider == "9router" else model_override
    else:
        if provider == "9router":
            requested_model = os.getenv("9Router_MODEL", os.getenv("ACTIVE_LLM_MODEL"))
            model_name = resolve_model(requested_model)
        elif provider == "openrouter":
            model_name = os.getenv("OPENROUTER_MODEL", os.getenv("ACTIVE_LLM_MODEL", "unknown"))
        elif provider == "groq":
            model_name = os.getenv("GROQ_MODEL", os.getenv("ACTIVE_LLM_MODEL", "unknown"))
        elif provider == "omniroute":
            model_name = os.getenv("OMNIROUTE_MODEL", os.getenv("ACTIVE_LLM_MODEL", "unknown"))
        else:
            model_name = os.getenv("ACTIVE_LLM_MODEL", provider)
    session_name = f"{db_name} · {model_name}"

    session_uid = repo.create_session(db_uri, schema_name, db_display, session_name=session_name)
    repo.log_audit_event(session_uid, "scan_started", "agent",
                         details=f"Schema: {schema_name} | Provider: {provider} | Model: {model_name}")
    log(f"📝 Session created: {session_name} ({session_uid})")

    # Load custom rules for analyst
    custom_rules = repo.get_custom_rules(enabled_only=True)
    if custom_rules:
        log(f"📏 Loaded {len(custom_rules)} custom rule(s)")

    analyst = SchemaAnalystAgent()
    planner = OptimizationPlannerAgent()

    all_iterations = []
    all_sql_generated = []
    initial_summary = None
    remaining_high = 0
    stop_reason_override = None

    try:
        # ── AGENT LOOP ──────────────────────────────────────
        effective_max_iters = 1 if is_dry_run else MAX_ITERATIONS
        for iteration in range(1, effective_max_iters + 1):
            log(f"\n{'='*40}")
            log(f"🔁 ITERATION {iteration}/{effective_max_iters}")
            log(f"{'='*40}")

            # STEP 1: OBSERVE
            log("📊 Step 1: Extracting schema...")
            try:
                schema_data = extract_schema(engine, schema_name)
            except RuntimeError as e:
                log(f"❌ Schema extraction failed: {e}")
                raise

            if iteration == 1:
                initial_summary = schema_data["stats"].copy()

            # STEP 2: ANALYZE
            log("🔍 Step 2: Analyzing architecture issues...")
            try:
                issue_report = analyst.analyze(
                    schema_data["ddl"],
                    custom_rules=custom_rules,
                    provider_override=provider,
                    model_override=model_name,
                    schema_name=schema_name,
                    dialect=engine.dialect.name,
                )
            except RuntimeError as e:
                log(f"❌ Analyst agent failed: {e}")
                raise

            total_issues = issue_report["summary"]["total"]
            high_issues = issue_report["summary"]["high"]
            log(f"   → Found {total_issues} issues ({high_issues} HIGH severity)")

            # Persist issues to SQLite
            repo.save_issues(session_uid, issue_report.get("issues", []))
            repo.log_audit_event(session_uid, "analysis_complete", "agent",
                                 details=f"Found {total_issues} issues ({high_issues} HIGH)")

            if total_issues == 0:
                all_iterations.append({
                    "iteration": iteration,
                    "issue_report": issue_report,
                    "action_plan": {"actions": []},
                    "execution_result": {
                        "success_count": 0,
                        "failed_count": 0,
                        "results": [],
                        "strategy": "none",
                    },
                    "comparison": {
                        "iteration": iteration,
                        "before": {"issues": 0, "high": 0, **(initial_summary or {})},
                        "after": {"issues": 0, **(initial_summary or {})},
                        "resolved": 0,
                        "improvement_pct": 0,
                    },
                })
                log("✅ No issues found. Loop stopped.")
                break

            # STEP 3: PLAN
            log("🧠 Step 3: Generating remediation plan...")
            try:
                action_plan = planner.plan(
                    issue_report,
                    schema_ddl=schema_data["ddl"],
                    schema_name=schema_name,
                    dialect=engine.dialect.name,
                    provider_override=provider,
                    model_override=model_name,
                )
            except RuntimeError as e:
                log(f"❌ Planner agent failed: {e}")
                raise

            action_count = len(action_plan.get("actions", []))
            log(f"   → {action_count} SQL actions generated")

            if action_count == 0:
                all_iterations.append({
                    "iteration": iteration,
                    "issue_report": issue_report,
                    "action_plan": {"actions": []},
                    "execution_result": {
                        "success_count": 0,
                        "failed_count": 0,
                        "results": [],
                        "strategy": "none",
                    },
                    "comparison": {
                        "iteration": iteration,
                        "before": {"issues": total_issues, "high": high_issues, **(initial_summary or {})},
                        "after": {"issues": total_issues, **(initial_summary or {})},
                        "resolved": 0,
                        "improvement_pct": 0,
                    },
                })
                remaining_high = high_issues
                stop_reason_override = "no_actions_generated"
                log("⚠️ Planner produced no actions. Loop stopped.")
                break

            # Kumpulkan SQL
            for action in action_plan.get("actions", []):
                all_sql_generated.append(action.get("sql", ""))

            repo.log_audit_event(session_uid, "plan_generated", "agent",
                                 details=f"{action_count} actions generated")

            # STEP 4: EXECUTE (DRY RUN)
            log("⚙️ Step 4: Simulating execution (dry-run)...")
            executor = ExecutionAgent(engine, schema_name)
            strategy_names = {
                "transactional_rollback": "🔒 Transactional Rollback (PostgreSQL)",
                "shadow_schema": "🧪 Shadow Schema + Data Copy (MySQL/MariaDB)",
                "static_analysis": "📋 Static Analysis (Fallback)"
            }
            log(f"   → Strategy: {strategy_names.get(executor.strategy, executor.strategy)}")
            execution_result = executor.execute(action_plan)
            actual_strategy = execution_result.get("strategy", "unknown")
            log(f"   → {execution_result['success_count']} OK, {execution_result['failed_count']} failed (via {actual_strategy})")

            # Persist actions + dry-run results
            repo.save_actions(session_uid, action_plan.get("actions", []),
                              execution_result.get("results", []))
            repo.log_audit_event(session_uid, "dry_run_complete", "agent",
                                 details=f"Strategy: {actual_strategy}, OK: {execution_result['success_count']}, Failed: {execution_result['failed_count']}")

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

            log(f"📈 Improvement this iteration: {improvement_pct}%")

            # STOP CONDITION: count ONLY high-severity issues whose actions passed dry-run
            high_issue_ids = {
                iss.get("id")
                for iss in issue_report.get("issues", [])
                if str(iss.get("severity") or "").lower() == "high"
            }
            exec_status_by_id = {
                r.get("action_id"): r.get("status")
                for r in execution_result.get("results", [])
            }
            resolved_high_ids = {
                a.get("resolves")
                for a in action_plan.get("actions", [])
                if a.get("resolves") in high_issue_ids
                and exec_status_by_id.get(a.get("action_id")) in ("simulated_ok", "simulated_warning")
            }
            remaining_high = len(high_issue_ids - resolved_high_ids)

            if remaining_high == 0:
                log("\n✅ All HIGH severity issues resolved. Loop stopped.")
                break

            if iteration == effective_max_iters:
                log(f"\n⏹️ Reached iteration limit ({effective_max_iters}). Loop stopped.")

    except Exception as e:
        # Ensure session is marked as failed even if the loop crashes
        repo.complete_session(
            session_uid,
            status="failed",
            stop_reason=f"error: {type(e).__name__}",
            total_issues=sum(it["issue_report"]["summary"]["total"] for it in all_iterations),
            total_actions=len(all_sql_generated)
        )
        repo.log_audit_event(session_uid, "scan_failed", "agent",
                             details=f"Error: {e}")
        raise  # Re-raise so the UI can show the error
    finally:
        try:
            engine.dispose()
        except Exception:
            pass

    # ── FINAL REPORT ───────────────────────────────────
    log("\n📋 Compiling final report...")

    if stop_reason_override:
        stop_reason = stop_reason_override
    else:
        stop_reason = "all_high_resolved" if remaining_high == 0 else "max_iterations_reached"

    final_report = {
        "database": db_display,
        "schema": schema_name,
        "session_uid": session_uid,
        "total_iterations": len(all_iterations),
        "total_sql_generated": len(all_sql_generated),
        "all_sql_generated": all_sql_generated,
        "iterations": all_iterations,
        "initial_stats": initial_summary,
        "stop_reason": stop_reason
    }

    # Complete session in SQLite
    repo.complete_session(
        session_uid,
        status="completed",
        stop_reason=stop_reason,
        total_issues=sum(it["issue_report"]["summary"]["total"] for it in all_iterations),
        total_actions=len(all_sql_generated),
        report_data=final_report
    )
    repo.log_audit_event(session_uid, "scan_completed", "agent",
                         details=f"Stop reason: {stop_reason}")

    log("\n✅ DB-Doctor complete!")
    return final_report
