"""
DB-Doctor — HTML Component Helpers
Reusable HTML snippets for the premium UI.
Matching Google Stitch mockup design exactly.
"""


import html as _html


def sidebar_brand_html():
    return """
    <div class="sidebar-brand">
        <div class="brand-icon">
            <span class="material-symbols-outlined" style="font-variation-settings:'FILL' 1;">monitor_heart</span>
        </div>
        <div class="brand-text">
            <h1>DB-Doctor</h1>
            <p>Autonomous Healing</p>
        </div>
    </div>
    """


def connection_status_html(name="Connected"):
    safe_name = _html.escape(str(name))
    return f"""
    <div class="connection-status">
        <span class="conn-label">ACTIVE CONNECTION</span>
        <div class="conn-indicator">
            <div class="pulse-dot">
                <span class="pulse-ring"></span>
            </div>
            <span class="conn-name">{safe_name}</span>
        </div>
    </div>
    """


def sidebar_footer_html():
    return """
    <div class="sidebar-footer">
        <div class="footer-link">
            <span class="material-symbols-outlined" style="font-size:18px;">menu_book</span>
            <span>Documentation</span>
        </div>
        <div class="footer-link">
            <span class="material-symbols-outlined" style="font-size:18px;">contact_support</span>
            <span>Support</span>
        </div>
    </div>
    """


def welcome_html():
    return """
    <div class="medical-grid">
    <div class="welcome-container">
        <div class="welcome-glow"></div>
        <div class="welcome-card">
            <div class="welcome-icon">🩺</div>
            <h2>Welcome to DB-Doctor</h2>
            <p class="subtitle">
                Enter your Database URL, Connect, then<br>
                Run DB-Doctor to begin deep-scan diagnostics.
            </p>
            <div class="pulse-divider">
                <div class="line"></div>
                <span class="material-symbols-outlined" style="color:var(--accent);font-size:16px;font-variation-settings:'FILL' 1;">vital_signs</span>
                <div class="line-r"></div>
            </div>
            <div class="sidebar-hint">
                <span class="material-symbols-outlined" style="font-size:16px;">arrow_back</span>
                <span>Configure connection in the sidebar to start</span>
            </div>
        </div>
    </div>
    </div>
    """


def page_header_html(title, badge_text, description):
    return f"""
    <div class="page-header">
        <h1>{_html.escape(str(title))}<span class="badge">{_html.escape(str(badge_text))}</span></h1>
        <p>{_html.escape(str(description))}</p>
    </div>
    """


def kpi_card_html(label, value, icon, value_class=""):
    cls = f'kpi-value {_html.escape(str(value_class))}' if value_class else 'kpi-value'
    # Icon color mapping
    icon_style = ""
    if value_class == "high":
        icon_style = "color:var(--severity-high);"
    elif value_class == "medium":
        icon_style = "color:var(--severity-medium);"
    elif value_class == "low":
        icon_style = "color:var(--severity-low);"
    else:
        icon_style = "color:var(--text-secondary);opacity:0.5;"

    return f"""
    <div class="kpi-card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
            <div class="kpi-label">{_html.escape(str(label))}</div>
            <span class="material-symbols-outlined" style="{icon_style}">{_html.escape(str(icon))}</span>
        </div>
        <div class="{cls}">{_html.escape(str(value))}</div>
    </div>
    """


def section_header_html(icon, text, icon_color="var(--severity-high)"):
    return f"""
    <div class="section-header">
        <span class="material-symbols-outlined" style="color:{icon_color};font-size:24px;">{_html.escape(str(icon))}</span>
        {_html.escape(str(text))}
    </div>
    """


def issue_card_html(table, issue_type, reason, impact, severity, confidence, column=None):
    sev_lower = str(severity or "low").lower()
    if sev_lower not in ("high", "medium", "low"):
        sev_lower = "low"
    sev_icons = {"high": "🔴", "medium": "🟠", "low": "🟡"}
    sev_labels = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}
    icon = sev_icons.get(sev_lower, "⚪")
    label = sev_labels.get(sev_lower, sev_lower.upper())
    try:
        pct = max(0, min(100, int(float(confidence or 0.0) * 100)))
    except (TypeError, ValueError):
        pct = 0
    glow = "high-glow" if pct > 80 else ""
    type_display = _html.escape(str(issue_type or "unknown").replace("_", " ").title())
    safe_table = _html.escape(str(table or "-"))
    safe_reason = _html.escape(str(reason or ""))
    safe_impact = _html.escape(str(impact or ""))
    col_html = ""
    if column:
        safe_col = _html.escape(str(column))
        col_html = f" <span style='color:var(--text-secondary);'>·</span> Column: <span style='color:#10b981;'>{safe_col}</span>"

    return f"""<div class="issue-card" style="padding-left:24px;">
<div class="edge-indicator edge-{sev_lower}"></div>
<div style="display:flex;justify-content:space-between;align-items:flex-start;">
<div>
<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
<span style="font-size:16px;">{icon}</span>
<span style="font-size:1.05rem;font-weight:700;color:var(--text-primary);">{type_display}</span>
</div>
<div style="font-family:'JetBrains Mono',monospace;font-size:0.8rem;color:var(--text-secondary);display:flex;align-items:center;gap:6px;">
📄 Table: <span style="color:#10b981;">{safe_table}{col_html}</span>
</div>
</div>
<span class="sev-badge {sev_lower}">{label}</span>
</div>
<div style="margin-top:20px;">
<div style="font-size:0.75rem;color:var(--text-secondary);margin-bottom:6px;">
Confidence: {pct}%
</div>
<div class="confidence-bar-track" style="height:6px;background:rgba(255,255,255,0.05);border-radius:4px;">
<div class="confidence-bar-fill {glow}" style="width:{pct}%;background:#3b82f6;border-radius:4px;"></div>
</div>
</div>
<div style="margin-top:20px;font-size:0.9rem;line-height:1.6;">
<p style="margin:0 0 12px 0;">
<strong style="color:var(--text-primary);">Reason:</strong> 
<span style="color:var(--text-secondary);">{safe_reason}</span>
</p>
<p style="margin:0;">
<strong style="color:var(--text-primary);">Impact:</strong> 
<span style="color:var(--text-secondary);">{safe_impact}</span>
</p>
</div>
</div>"""


def action_card_html(action_id, resolves, risk, why, sql, rollback):
    risk_lower = str(risk or "low").lower()
    if risk_lower not in ("low", "medium", "high"):
        risk_lower = "low"
    risk_icons = {"low": "🟢", "medium": "🟠", "high": "🔴"}
    risk_classes = {"low": "low-risk", "medium": "medium-risk", "high": "high-risk"}
    icon = risk_icons.get(risk_lower, "⚪")
    cls = risk_classes.get(risk_lower, "low-risk")
    risk_colors = {"low": "var(--severity-low)", "medium": "var(--severity-medium)", "high": "var(--severity-high)"}
    color = risk_colors.get(risk_lower, "var(--text-secondary)")
    mat_icons = {"low": "tune", "medium": "add_box", "high": "delete"}
    mat_icon = mat_icons.get(risk_lower, "build")

    safe_action_id = _html.escape(str(action_id or ""))
    safe_resolves = _html.escape(str(resolves or ""))
    safe_why = _html.escape(str(why or ""))

    return f"""
    <div class="glass-card">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;">
            <div style="display:flex;align-items:center;gap:16px;">
                <div style="background:var(--surface-container-lowest);border:1px solid var(--surface-border);padding:6px 12px;border-radius:6px;">
                    <span style="font-family:'JetBrains Mono',monospace;font-size:0.82rem;color:var(--text-secondary);">ID: <span style="color:white;">{safe_action_id}</span></span>
                </div>
                <div style="font-size:1.1rem;font-weight:600;color:white;display:flex;align-items:center;gap:8px;">
                    <span class="material-symbols-outlined" style="font-size:20px;color:{color};">{mat_icon}</span>
                    Fixes {safe_resolves}
                </div>
            </div>
            <span class="risk-badge {cls}">{icon} {risk_lower.title()} Risk</span>
        </div>
        <p style="font-size:0.9rem;color:var(--text-secondary);margin-top:12px;padding-left:0;line-height:1.5;">
            💡 {safe_why}
        </p>
    </div>
    """


def health_bar_html(pct):
    pct_clamped = min(max(pct, 0), 100)
    return f"""
    <div style="margin:8px 0;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <span style="font-size:0.85rem;color:var(--text-secondary);">Database Health Improvement</span>
            <span style="font-size:1.1rem;font-weight:600;color:var(--success);">{pct_clamped}%</span>
        </div>
        <div class="health-bar-track">
            <div class="health-bar-fill" style="width:{pct_clamped}%;"></div>
        </div>
    </div>
    """


def schema_table_row_html(table_name, col_count, idx_count, fk_count, row_est="N/A"):
    """Single row for schema explorer table."""
    return f"""
    <tr class="schema-row">
        <td><span class="table-name-cell">{_html.escape(str(table_name))}</span></td>
        <td class="num-cell">{int(col_count)}</td>
        <td class="num-cell">{int(idx_count)}</td>
        <td class="num-cell">{int(fk_count)}</td>
    </tr>
    """
