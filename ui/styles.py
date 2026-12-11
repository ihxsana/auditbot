"""
DB-Doctor — CSS Design System
Premium dark theme matching Google Stitch mockups exactly.
"""

CUSTOM_CSS = """
<style>
    /* ═══ FONTS ═══ */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
    @import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap');

    /* ═══ CSS VARIABLES ═══ */
    :root {
        --bg-primary: #10141a;
        --bg-secondary: #161b22;
        --bg-tertiary: #21262d;
        --surface-container: #1c2026;
        --surface-container-low: #181c22;
        --surface-container-high: #262a31;
        --surface-container-highest: #31353c;
        --surface-container-lowest: #0a0e14;
        --surface-border: rgba(255,255,255,0.08);
        --accent: #e94560;
        --accent-glow: rgba(233,69,96,0.4);
        --success: #10b981;
        --severity-high: #e94560;
        --severity-medium: #f59e0b;
        --severity-low: #eab308;
        --text-primary: #e6edf3;
        --text-secondary: #8b949e;
    }

    /* ═══ GLOBAL ═══ */
    html, body, [class*="css"] {
        font-family: 'Inter', system-ui, sans-serif !important;
        color: var(--text-primary);
    }
    .stApp {
        background-color: var(--bg-primary) !important;
    }
    /* Reduce top padding to fill empty space */
    [data-testid="stAppViewBlockContainer"], [data-testid="block-container"] {
        padding-top: 1.5rem !important;
    }
    /* Hide the header and all sidebar collapse controls to make sidebar permanent */
    header[data-testid="stHeader"] { display: none !important; }
    .stApp > header { display: none !important; }
    [data-testid="stSidebarHeader"] { display: none !important; }
    [data-testid="stSidebarCollapseButton"] { display: none !important; }
    [data-testid="collapsedControl"] { display: none !important; }

    /* ═══ SCROLLBAR ═══ */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--surface-container-highest); border-radius: 4px; }
    ::-webkit-scrollbar-thumb:hover { background: #5a4042; }

    /* ═══ SIDEBAR ═══ */
    /* FORCE PERMANENT SIDEBAR */
    [data-testid="stSidebar"] {
        display: block !important;
        visibility: visible !important;
        transform: translateX(0px) !important;
        width: 336px !important;
        min-width: 336px !important;
        background: var(--bg-secondary) !important;
        border-right: 1px solid rgba(255,255,255,0.1) !important;
        position: fixed !important;
        height: 100vh !important;
        z-index: 999999 !important;
    }
    
    [data-testid="stSidebar"] > div {
        display: block !important;
        visibility: visible !important;
        opacity: 1 !important;
    }

    /* Force main content to shift right */
    section.main, 
    [data-testid="stAppViewContainer"] > section:last-child,
    .stMainBlockContainer,
    [data-testid="stMainBlockContainer"] {
        margin-left: 336px !important;
        width: calc(100% - 336px) !important;
    }
    /* Hide ugly HR dividers in sidebar */
    [data-testid="stSidebar"] hr {
        display: none !important;
    }
    /* Reduce excessive gaps between sidebar elements */
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] > div {
        gap: 0.3rem !important;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
    [data-testid="stSidebar"] label {
        color: var(--text-secondary) !important;
    }

    /* ═══ SIDEBAR BRAND ═══ */
    .sidebar-brand {
        display: flex; align-items: center; gap: 12px;
        padding: 8px 0; margin-bottom: 8px;
        border-bottom: 1px solid rgba(255,255,255,0.1);
    }
    .sidebar-brand .brand-icon {
        width: 40px; height: 40px; border-radius: 8px;
        background: rgba(233,69,96,0.1); border: 1px solid rgba(233,69,96,0.2);
        display: flex; align-items: center; justify-content: center;
        color: var(--accent); font-size: 24px;
    }
    .sidebar-brand .brand-text h1 {
        font-size: 1.1rem !important; font-weight: 700 !important;
        color: #f1f5f9 !important; margin: 0 !important; line-height: 1.0 !important;
        letter-spacing: 0.05em; text-transform: uppercase;
    }
    .sidebar-brand .brand-text p {
        font-size: 0.72rem !important; color: var(--text-secondary) !important;
        margin: 0 !important;
    }

    /* ═══ CONNECTION STATUS ═══ */
    .connection-status {
        margin-bottom: 12px; padding: 12px 16px;
        background: var(--surface-container-lowest);
        border: 1px solid var(--surface-border);
        border-radius: 12px;
    }
    .connection-status .conn-label {
        font-size: 0.68rem !important; font-weight: 600;
        color: var(--text-secondary) !important;
        text-transform: uppercase; letter-spacing: 0.1em;
        display: block; margin-bottom: 8px;
    }
    .connection-status .conn-indicator {
        display: flex; align-items: center; gap: 8px;
    }
    .connection-status .pulse-dot {
        position: relative;
        width: 8px; height: 8px; border-radius: 50%;
        background: var(--success);
        box-shadow: 0 0 8px rgba(16,185,129,0.6);
    }
    .connection-status .pulse-ring {
        position: absolute; top: 0; left: 0;
        width: 100%; height: 100%; border-radius: 50%;
        background: var(--success); opacity: 0.4;
        animation: pulse-glow 2s ease-in-out infinite;
    }
    .connection-status .conn-name {
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.8rem; color: var(--text-primary);
    }
    @keyframes pulse-glow {
        0%, 100% { transform: scale(1); opacity: 0.4; }
        50% { transform: scale(2.5); opacity: 0; }
    }

    /* ═══ CONFIG CARD ═══ */
    .config-card {
        background: var(--surface-container-lowest);
        border: 1px solid var(--surface-border);
        border-radius: 12px; padding: 16px; margin-bottom: 8px;
    }
    .config-card h3 {
        font-size: 0.85rem !important; font-weight: 600 !important;
        color: var(--text-primary) !important; margin: 0 0 4px 0 !important;
    }
    .config-card p {
        font-size: 0.75rem !important; color: var(--text-secondary) !important;
        margin: 0 0 12px 0 !important;
    }

    /* ═══ SIDEBAR NAV RADIO ═══ */
    [data-testid="stSidebar"] .stRadio > div {
        gap: 2px !important;
    }
    [data-testid="stSidebar"] .stRadio label {
        padding: 8px 12px !important;
        border-radius: 8px !important;
        font-size: 0.85rem !important;
        font-weight: 500 !important;
        transition: all 0.2s !important;
        cursor: pointer !important;
    }
    [data-testid="stSidebar"] .stRadio label:hover {
        background: rgba(255,255,255,0.05) !important;
        color: #cbd5e1 !important;
    }
    [data-testid="stSidebar"] .stRadio label[data-checked="true"],
    [data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:has(input:checked) {
        background: rgba(233,69,96,0.1) !important;
        color: var(--accent) !important;
        border-right: 2px solid var(--accent) !important;
    }
    /* Hide radio circles */
    [data-testid="stSidebar"] .stRadio div[role="radiogroup"] label > div:first-child {
        display: none !important;
    }

    /* ═══ FOOTER LINKS ═══ */
    .sidebar-footer {
        border-top: 1px solid rgba(255,255,255,0.1);
        padding-top: 8px; margin-top: 8px; margin-bottom: 0;
    }
    .footer-link {
        display: flex; align-items: center; gap: 10px;
        padding: 6px 12px; border-radius: 8px;
        font-size: 0.82rem; color: #64748b;
        text-decoration: none; transition: all 0.2s;
    }
    .footer-link:hover { color: #cbd5e1; background: rgba(255,255,255,0.05); }

    /* ═══ STREAMLIT INPUTS DARK ═══ */
    [data-testid="stSidebar"] input,
    [data-testid="stSidebar"] [data-testid="stSelectbox"] {
        background: var(--surface-container-low) !important;
        border-color: var(--surface-border) !important;
        color: var(--text-primary) !important;
        border-radius: 8px !important;
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.85rem !important;
    }
    [data-testid="stSidebar"] input:focus {
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 1px var(--accent) !important;
    }

    /* ═══ BUTTONS ═══ */
    [data-testid="stSidebar"] button[kind="secondary"] {
        background: var(--surface-container-highest) !important;
        border: 1px solid var(--surface-border) !important;
        color: var(--text-primary) !important;
        border-radius: 8px !important; transition: all 0.2s;
    }
    [data-testid="stSidebar"] button[kind="secondary"]:hover {
        border-color: rgba(233,69,96,0.5) !important;
        background: var(--bg-tertiary) !important;
    }
    [data-testid="stSidebar"] button[kind="primary"] {
        background: linear-gradient(135deg, var(--accent), #fc536d) !important;
        border: none !important;
        border-radius: 8px !important; 
        box-shadow: 0 0 20px rgba(233,69,96,0.4) !important;
    }
    [data-testid="stSidebar"] button[kind="primary"] * {
        color: #ffffff !important; 
        font-weight: 700 !important;
        text-shadow: 0 1px 2px rgba(0,0,0,0.4) !important;
        letter-spacing: 0.5px !important;
    }
    [data-testid="stSidebar"] button[kind="primary"]:hover {
        filter: brightness(1.1);
    }

    /* ═══ WELCOME HERO ═══ */
    .welcome-container {
        display: flex; flex-direction: column; align-items: center;
        justify-content: center; text-align: center;
        min-height: 70vh; padding: 3rem;
        position: relative;
    }
    .welcome-glow {
        position: absolute; top: 50%; left: 50%;
        transform: translate(-50%, -50%);
        width: 500px; height: 500px;
        background: radial-gradient(circle, rgba(233,69,96,0.06) 0%, transparent 70%);
        pointer-events: none;
    }
    .welcome-card {
        position: relative; z-index: 10;
        max-width: 640px; padding: 3rem;
        border-radius: 24px;
        background: rgba(22,27,34,0.4);
        backdrop-filter: blur(20px);
        border: 1px solid var(--surface-border);
        box-shadow: 0 25px 50px rgba(0,0,0,0.5);
    }
    .welcome-icon {
        width: 120px; height: 120px; border-radius: 50%;
        background: linear-gradient(135deg, var(--surface-container-high), var(--surface-container-low));
        border: 1px solid var(--surface-border);
        display: flex; align-items: center; justify-content: center;
        margin: 0 auto 2rem; font-size: 3.5rem;
        box-shadow: 0 0 40px var(--accent-glow);
    }
    .welcome-card h2 {
        color: var(--accent) !important; font-size: 1.8rem !important;
        font-weight: 700 !important; margin-bottom: 1rem !important;
        letter-spacing: -0.01em;
    }
    .welcome-card .subtitle {
        font-size: 1.1rem; color: var(--text-secondary);
        line-height: 1.6; margin-bottom: 2rem;
    }
    .pulse-divider {
        display: flex; align-items: center; justify-content: center;
        gap: 8px; opacity: 0.5; margin: 1.5rem 0;
    }
    .pulse-divider .line {
        height: 1px; width: 80px;
        background: linear-gradient(to right, transparent, rgba(233,69,96,0.3));
    }
    .pulse-divider .line-r {
        height: 1px; width: 80px;
        background: linear-gradient(to left, transparent, rgba(233,69,96,0.3));
    }
    .sidebar-hint {
        display: flex; align-items: center; gap: 8px; justify-content: center;
        color: var(--text-secondary); font-size: 0.85rem;
        margin-top: 2rem; animation: pulse-text 2s ease-in-out infinite;
    }
    @keyframes pulse-text {
        0%, 100% { opacity: 0.5; }
        50% { opacity: 1; }
    }

    /* ═══ MEDICAL GRID BG ═══ */
    .medical-grid {
        background-size: 40px 40px;
        background-image:
            linear-gradient(to right, rgba(255,255,255,0.02) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(255,255,255,0.02) 1px, transparent 1px);
        min-height: 80vh;
    }

    /* ═══ KPI CARDS ═══ */
    .kpi-card {
        background: var(--bg-secondary);
        border: 1px solid var(--surface-border);
        border-radius: 12px; padding: 16px;
        transition: all 0.2s;
    }
    .kpi-card:hover { background: var(--bg-tertiary); }
    .kpi-card .kpi-label {
        font-size: 0.72rem; font-weight: 500;
        color: var(--text-secondary);
        text-transform: uppercase; letter-spacing: 0.08em;
        margin-bottom: 8px;
    }
    .kpi-card .kpi-value {
        font-size: 1.8rem; font-weight: 700;
        color: var(--text-primary); line-height: 1.2;
    }
    .kpi-card .kpi-value.high { color: var(--severity-high); }
    .kpi-card .kpi-value.medium { color: var(--severity-medium); }
    .kpi-card .kpi-value.low { color: var(--severity-low); }

    /* ═══ ISSUE CARDS ═══ */
    .issue-card {
        background: var(--bg-secondary);
        border: 1px solid var(--surface-border);
        border-radius: 12px; padding: 20px 24px;
        margin-bottom: 12px;
        position: relative; overflow: hidden;
        transition: all 0.3s;
    }
    .issue-card:hover {
        border-color: var(--accent-glow);
        background: var(--bg-tertiary);
        box-shadow: 0 0 20px rgba(233,69,96,0.08);
    }
    .issue-card .edge-indicator {
        position: absolute; left: 0; top: 0; bottom: 0;
        width: 2px; opacity: 0.5;
        transition: all 0.3s;
    }
    .issue-card:hover .edge-indicator {
        opacity: 1; box-shadow: 0 0 10px currentColor;
    }
    .issue-card .edge-high { background: var(--severity-high); color: var(--severity-high); }
    .issue-card .edge-medium { background: var(--severity-medium); color: var(--severity-medium); }
    .issue-card .edge-low { background: var(--severity-low); color: var(--severity-low); }

    /* ═══ SEVERITY BADGES ═══ */
    .sev-badge {
        display: inline-flex; align-items: center; gap: 6px;
        padding: 4px 12px; border-radius: 9999px;
        font-size: 0.72rem; font-weight: 500;
        white-space: nowrap;
    }
    .sev-badge.high {
        background: linear-gradient(to right, rgba(233,69,96,0.2), transparent);
        border: 1px solid rgba(233,69,96,0.3); color: var(--severity-high);
    }
    .sev-badge.medium {
        background: linear-gradient(to right, rgba(245,158,11,0.2), transparent);
        border: 1px solid rgba(245,158,11,0.3); color: var(--severity-medium);
    }
    .sev-badge.low {
        background: linear-gradient(to right, rgba(234,179,8,0.2), transparent);
        border: 1px solid rgba(234,179,8,0.3); color: var(--severity-low);
    }

    /* ═══ CONFIDENCE BAR ═══ */
    .confidence-bar-track {
        height: 6px; width: 100%; border-radius: 9999px;
        background: var(--surface-container-high);
        overflow: hidden; margin: 4px 0;
    }
    .confidence-bar-fill {
        height: 100%; border-radius: 9999px;
        background: linear-gradient(to right, var(--severity-medium), var(--severity-high));
        transition: width 0.5s ease;
    }
    .confidence-bar-fill.high-glow {
        box-shadow: 0 0 10px rgba(233,69,96,0.5);
    }

    /* ═══ GLASS CARD (ACTION PLAN) ═══ */
    .glass-card {
        background: linear-gradient(180deg, rgba(22,27,34,0.8) 0%, rgba(22,27,34,0.95) 100%);
        backdrop-filter: blur(12px);
        border: 1px solid var(--surface-border);
        border-radius: 12px; padding: 20px;
        transition: all 0.3s;
        margin-bottom: 12px;
    }
    .glass-card:hover {
        border-color: var(--accent-glow);
        box-shadow: 0 8px 32px rgba(0,0,0,0.4), 0 0 0 1px rgba(233,69,96,0.1) inset;
    }

    /* ═══ RISK BADGES ═══ */
    .risk-badge {
        display: inline-flex; align-items: center; gap: 6px;
        padding: 4px 12px; border-radius: 9999px;
        font-size: 0.72rem; font-weight: 500;
    }
    .risk-badge.high-risk {
        background: rgba(233,69,96,0.15);
        border: 1px solid rgba(233,69,96,0.3);
        color: var(--severity-high);
    }
    .risk-badge.medium-risk {
        background: rgba(245,158,11,0.1);
        border: 1px solid rgba(245,158,11,0.3);
        color: var(--severity-medium);
    }
    .risk-badge.low-risk {
        background: rgba(234,179,8,0.1);
        border: 1px solid rgba(234,179,8,0.3);
        color: var(--severity-low);
    }

    /* ═══ ITERATION HEADER ═══ */
    .iter-header {
        display: flex; align-items: center; gap: 12px;
        margin-bottom: 20px;
    }
    .iter-num {
        width: 32px; height: 32px; border-radius: 50%;
        background: var(--surface-container);
        border: 1px solid var(--surface-border);
        display: flex; align-items: center; justify-content: center;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.85rem; color: var(--text-primary);
    }
    .iter-header h3 {
        font-size: 1.3rem !important; font-weight: 600 !important;
        color: white !important; margin: 0 !important;
    }

    /* ═══ HEALTH BAR ═══ */
    .health-bar-track {
        height: 8px; width: 100%;
        border-radius: 9999px; overflow: hidden;
        background: var(--surface-container-lowest);
        border: 1px solid rgba(255,255,255,0.04);
    }
    .health-bar-fill {
        height: 100%;
        background: linear-gradient(to right, var(--severity-high), var(--severity-medium), var(--success));
        border-radius: 9999px;
        transition: width 0.5s ease;
    }

    /* ═══ TABS STYLING ═══ */
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        background: rgba(13,17,23,0.8) !important;
        backdrop-filter: blur(12px);
        border-bottom: 1px solid rgba(255,255,255,0.1);
        padding: 0 8px;
    }
    .stTabs [data-baseweb="tab"] {
        color: #94a3b8 !important;
        font-family: 'Inter', sans-serif !important;
        font-weight: 500 !important;
        font-size: 0.9rem !important;
        padding: 12px 20px !important;
        border-radius: 0 !important;
        background: transparent !important;
    }
    .stTabs [aria-selected="true"] {
        color: var(--accent) !important;
        font-weight: 700 !important;
        border-bottom: 2px solid var(--accent) !important;
    }
    .stTabs [data-baseweb="tab"]:hover {
        color: #e2e8f0 !important;
        background: rgba(255,255,255,0.05) !important;
    }
    .stTabs [data-baseweb="tab-panel"] {
        padding: 24px 0 !important;
    }

    /* ═══ METRIC OVERRIDES ═══ */
    [data-testid="stMetric"] {
        background: var(--bg-secondary) !important;
        border: 1px solid var(--surface-border) !important;
        border-radius: 12px !important;
        padding: 16px !important;
    }
    [data-testid="stMetric"] label {
        color: var(--text-secondary) !important;
        font-size: 0.72rem !important;
        text-transform: uppercase !important;
        letter-spacing: 0.08em !important;
    }
    [data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: var(--text-primary) !important;
        font-size: 1.6rem !important;
        font-weight: 700 !important;
    }

    /* ═══ EXPANDER DARK ═══ */
    .streamlit-expanderHeader {
        background: transparent !important;
        color: var(--text-primary) !important;
        font-size: 0.82rem !important;
        font-weight: 600 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.05em !important;
    }
    .streamlit-expanderContent {
        border-color: var(--surface-border) !important;
    }

    /* ═══ STATUS WIDGET ═══ */
    [data-testid="stStatusWidget"] {
        background: var(--surface-container) !important;
        border: 1px solid var(--surface-border) !important;
        border-radius: 12px !important;
    }

    /* ═══ PROGRESS BAR ═══ */
    .stProgress > div > div {
        background: var(--surface-container-high) !important;
        border-radius: 9999px !important;
    }
    .stProgress > div > div > div {
        background: linear-gradient(to right, var(--severity-medium), var(--severity-high)) !important;
        border-radius: 9999px !important;
    }

    /* ═══ PAGE HEADER ═══ */
    .page-header h1 {
        font-size: 1.8rem !important; font-weight: 700 !important;
        color: var(--text-primary) !important;
        letter-spacing: -0.01em; line-height: 1.3;
        margin: 0 !important;
    }
    .page-header .badge {
        display: inline-flex; align-items: center;
        padding: 4px 10px; border-radius: 9999px;
        font-size: 0.72rem; font-weight: 500;
        background: var(--surface-container-high);
        color: var(--text-secondary);
        border: 1px solid var(--surface-border);
        margin-left: 12px; vertical-align: middle;
    }
    .page-header p {
        color: var(--text-secondary) !important;
        font-size: 0.95rem; line-height: 1.5;
        margin-top: 8px !important; max-width: 640px;
    }

    /* ═══ SECTION HEADER ═══ */
    .section-header {
        display: flex; align-items: center; gap: 8px;
        padding-bottom: 8px; margin-bottom: 16px;
        border-bottom: 1px solid var(--surface-border);
        font-size: 1.3rem; font-weight: 600;
        color: var(--text-primary);
    }

    /* ═══ CODE BLOCKS ═══ */
    .stCodeBlock, pre {
        background: var(--surface-container-lowest) !important;
        border: 1px solid rgba(255,255,255,0.05) !important;
        border-radius: 8px !important;
    }

    /* ═══ SCHEMA EXPLORER TABLE ═══ */
    .schema-table {
        width: 100%;
        border-collapse: collapse;
        font-family: 'Inter', sans-serif;
        font-size: 0.85rem;
    }
    .schema-table thead {
        background: var(--surface-container-high);
    }
    .schema-table th {
        padding: 10px 16px;
        text-align: left;
        font-size: 0.72rem;
        font-weight: 600;
        color: var(--text-secondary);
        text-transform: uppercase;
        letter-spacing: 0.08em;
        border-bottom: 1px solid var(--surface-border);
    }
    .schema-table td {
        padding: 10px 16px;
        border-bottom: 1px solid var(--surface-border);
        color: var(--text-primary);
    }
    .schema-table tr:hover {
        background: rgba(255,255,255,0.03);
    }
    .schema-table .table-name-cell {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 600;
        color: var(--text-primary);
    }
    .schema-table .num-cell {
        text-align: center;
        color: var(--text-secondary);
    }

    /* ═══ INFO CARD (for empty states) ═══ */
    .info-card {
        background: var(--bg-secondary);
        border: 1px solid var(--surface-border);
        border-radius: 12px;
        padding: 24px;
        text-align: center;
    }
    .info-card .material-symbols-outlined {
        font-size: 48px;
        color: var(--text-secondary);
        opacity: 0.5;
        margin-bottom: 12px;
    }
    .info-card h3 {
        color: var(--text-primary) !important;
        font-size: 1.1rem !important;
        margin-bottom: 8px !important;
    }
    .info-card p {
        color: var(--text-secondary) !important;
        font-size: 0.9rem !important;
    }

    /* ═══ SCAN INPUT SOURCE ═══ */
    .scan-source-card {
        margin: 8px 0;
        padding: 12px;
        border: 1px solid rgba(2, 132, 199, 0.3);
        border-radius: 8px;
        background: rgba(2, 132, 199, 0.08);
    }
    .scan-source-title {
        color: #7dd3fc;
        font-size: 0.82rem;
        font-weight: 700;
    }
    .scan-source-copy {
        margin-top: 4px;
        color: var(--text-secondary);
        font-size: 0.72rem;
        line-height: 1.4;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"]:has(input[name="scan_input_source"]) label {
        min-height: 0 !important;
        padding: 6px 8px !important;
        font-size: 0.74rem !important;
    }

    /* ═══ CONTROLLED COMPARATIVE SCAN ═══ */
    .scan-mode-card {
        margin: 14px 0 8px;
        padding: 12px;
        border: 1px solid rgba(6, 182, 212, 0.28);
        border-radius: 8px;
        background: rgba(6, 182, 212, 0.07);
    }
    .scan-mode-title {
        color: #67e8f9;
        font-size: 0.82rem;
        font-weight: 700;
    }
    .scan-mode-copy {
        margin-top: 4px;
        color: var(--text-secondary);
        font-size: 0.72rem;
        line-height: 1.4;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"]:has(input[name="controlled_scan_mode"]) {
        margin-bottom: 8px;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"]:has(input[name="controlled_scan_mode"]) label {
        min-height: 0 !important;
        padding: 6px 8px !important;
        font-size: 0.76rem !important;
    }

    /* ═══ DATAFRAME DARK ═══ */
    [data-testid="stDataFrame"] {
        background: var(--bg-secondary) !important;
        border: 1px solid var(--surface-border) !important;
        border-radius: 12px !important;
        overflow: hidden;
    }

    /* ═══ RESPONSIVE FALLBACK (narrow / mobile viewports) ═══ */
    @media (max-width: 768px) {
        [data-testid="stSidebar"] {
            position: relative !important;
            width: 100% !important;
            min-width: 100% !important;
            height: auto !important;
            border-right: none !important;
            border-bottom: 1px solid rgba(255,255,255,0.1) !important;
        }
        section.main,
        [data-testid="stAppViewContainer"] > section:last-child,
        .stMainBlockContainer,
        [data-testid="stMainBlockContainer"] {
            margin-left: 0 !important;
            width: 100% !important;
        }
    }
</style>
"""
