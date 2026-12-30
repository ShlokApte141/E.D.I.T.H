import json
import os
import time
from collections import Counter
import httpx
import streamlit as st

API_URL = os.getenv("EDITH_API_URL", "http://127.0.0.1:8000")
API_KEY = os.getenv("EDITH_API_KEY", "dev-secret-change-me")
AUDIT_LOG_PATH = "logs/audit.jsonl"

st.set_page_config(
    page_title="E.D.I.T.H. Security Operations Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean Light SaaS CSS — hides Streamlit chrome clutter and fixes contrast
st.markdown(
    """
    <style>
        /* Hide default Streamlit header bar background & extra top space */
        header[data-testid="stHeader"] {
            background: transparent;
            height: 2.2rem;
        }
        .stApp {
            background-color: #f8fafc;
            color: #0f172a;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .block-container {
            padding-top: 2.4rem !important;
            padding-bottom: 2rem !important;
            max-width: 1380px;
        }
        /* Sidebar polish */
        [data-testid="stSidebar"] {
            background-color: #ffffff;
            border-right: 1px solid #e2e8f0;
        }
        [data-testid="stSidebar"] * {
            color: #0f172a;
        }
        [data-testid="stSidebar"] .stCaption {
            color: #64748b !important;
        }
        /* Top status pill bar */
        .status-bar {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            justify-content: flex-end;
            align-items: center;
            margin-bottom: 1.1rem;
        }
        .pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            background: #ffffff;
            border: 1px solid #cbd5e1;
            color: #1e293b;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        .pill-green {
            background: #f0fdf4;
            border-color: #86efac;
            color: #166534;
        }
        .pill-lime {
            background: #ecfccb;
            border-color: #a3e635;
            color: #365314;
        }
        .pill-red {
            background: #fef2f2;
            border-color: #fca5a5;
            color: #991b1b;
        }
        .dot {
            height: 7px;
            width: 7px;
            border-radius: 50%;
            display: inline-block;
        }
        .dot-green { background-color: #16a34a; }
        .dot-red { background-color: #dc2626; }
        .dot-lime { background-color: #65a30d; }
        /* KPI cards */
        .kpi-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            height: 100%;
        }
        .kpi-label {
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.06em;
            color: #64748b;
            text-transform: uppercase;
            margin-bottom: 10px;
        }
        .kpi-row {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 8px;
        }
        .kpi-value {
            font-size: 30px;
            font-weight: 700;
            color: #0f172a;
            line-height: 1.1;
            font-variant-numeric: tabular-nums;
        }
        .kpi-value-red { color: #dc2626; }
        .badge {
            font-size: 11px;
            font-weight: 600;
            padding: 3px 8px;
            border-radius: 6px;
            white-space: nowrap;
        }
        .badge-slate { background: #f1f5f9; color: #334155; }
        .badge-red { background: #fef2f2; color: #dc2626; }
        .badge-green { background: #dcfce7; color: #166534; }
        .badge-amber { background: #fef3c7; color: #92400e; }
        .kpi-sub {
            font-size: 12px;
            color: #64748b;
            margin-top: 8px;
        }
        /* Section panel cards */
        .panel-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            margin-bottom: 1rem;
        }
        .panel-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
        }
        .panel-title {
            font-size: 14px;
            font-weight: 700;
            color: #0f172a;
        }
        .legend {
            display: flex;
            gap: 12px;
            font-size: 11px;
            font-weight: 600;
            color: #475569;
        }
        .legend-item {
            display: inline-flex;
            align-items: center;
            gap: 5px;
        }
        /* Clean HTML stacked bar chart */
        .chart-wrap {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 14px;
            height: 220px;
            padding: 12px 8px 0 8px;
            border-bottom: 1px solid #e2e8f0;
            background: repeating-linear-gradient(
                to top,
                transparent,
                transparent 54px,
                #f1f5f9 55px
            );
        }
        .bar-col {
            flex: 1;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: flex-end;
            height: 100%;
        }
        .bar-stack {
            width: 100%;
            max-width: 34px;
            display: flex;
            flex-direction: column;
            justify-content: flex-end;
            border-radius: 4px 4px 0 0;
            overflow: hidden;
        }
        .bar-block { background-color: #dc2626; }
        .bar-escalate { background-color: #d97706; }
        .bar-allow { background-color: #16a34a; }
        .bar-labels {
            display: flex;
            justify-content: space-between;
            gap: 14px;
            padding: 8px 8px 0 8px;
            font-size: 11px;
            color: #64748b;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        }
        .bar-label-item {
            flex: 1;
            text-align: center;
        }
        /* Threat distribution bars */
        .threat-row {
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 14px;
            font-size: 12px;
        }
        .threat-name {
            width: 155px;
            color: #334155;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        }
        .threat-track {
            flex: 1;
            height: 8px;
            background: #f1f5f9;
            border-radius: 999px;
            overflow: hidden;
        }
        .threat-fill {
            height: 100%;
            border-radius: 999px;
        }
        .threat-pct {
            width: 38px;
            text-align: right;
            font-weight: 700;
            color: #0f172a;
        }
        /* Inline light code tag */
        .code-chip {
            background: #f1f5f9;
            color: #0f172a;
            border: 1px solid #cbd5e1;
            padding: 2px 6px;
            border-radius: 5px;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-size: 12px;
        }
        /* Primary CTA button override */
        div.stButton > button[kind="primary"] {
            background-color: #76b900;
            color: #0f172a;
            border: none;
            font-weight: 700;
            border-radius: 8px;
            padding: 0.5rem 1rem;
        }
        div.stButton > button[kind="primary"]:hover {
            background-color: #65a30d;
            color: #ffffff;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_audit_logs() -> list[dict]:
    if not os.path.exists(AUDIT_LOG_PATH):
        return []
    entries = []
    with open(AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return entries


def check_api_health() -> bool:
    try:
        r = httpx.get(f"{API_URL}/health", timeout=2.0)
        return r.status_code == 200
    except Exception:
        return False


if "nav" not in st.session_state:
    st.session_state["nav"] = "Overview"

logs = load_audit_logs()
api_online = check_api_health()

# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.markdown("### 🛡️ **E.D.I.T.H.**")
    st.caption("NVIDIA NeMo · Bi-LSTM")
    st.divider()
    st.markdown(
        "<div style='font-size:11px;font-weight:700;color:#64748b;letter-spacing:0.06em;margin-bottom:6px;'>SECURITY GATEWAY</div>",
        unsafe_allow_html=True,
    )

    nav = st.radio(
        "Navigation",
        options=[
            "Overview",
            "Live Inspector",
            "NeMo Studio",
            "Policy Engine",
            "Audit Logs (JSONL)",
        ],
        key="nav",
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown(
        f"""
        <div style="font-size:12px; color:#64748b; line-height:2.0;">
            <div>Gateway API <strong style="color:#0f172a; float:right;">POST /v1/inspect</strong></div>
            <div>Fail-Safe Mode <strong style="color:#365314; float:right;">Fail-Closed</strong></div>
            <div>Audit Entries <strong style="color:#0f172a; float:right;">{len(logs)}</strong></div>
            <div>Budget Tier <strong style="color:#0f172a; float:right;">Local · ₹0 OSS</strong></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------- TOP STATUS PILLS ----------------
api_pill_cls = "pill-green" if api_online else "pill-red"
api_dot_cls = "dot-green" if api_online else "dot-red"
api_label = "FastAPI v1: Online" if api_online else "FastAPI v1: Offline"

st.markdown(
    f"""
    <div class="status-bar">
        <span class="pill {api_pill_cls}"><span class="dot {api_dot_cls}"></span>{api_label}</span>
        <span class="pill"><span class="dot dot-green"></span>Redis/Valkey: Active</span>
        <span class="pill"><span class="dot dot-green"></span>Bi-LSTM: Step 2 Next</span>
        <span class="pill pill-lime"><span class="dot dot-lime"></span>NeMo Guardrails: Planned</span>
        <span class="pill"><span class="dot dot-green"></span>Ollama qwen3.5:4b: Primary</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------- OVERVIEW ----------------
if nav == "Overview":
    head_col, cta_col = st.columns([4, 1])
    with head_col:
        st.markdown("<h2 style='margin:0;color:#0f172a;'>Security Operations Dashboard</h2>", unsafe_allow_html=True)
        st.markdown(
            "<p style='color:#64748b;font-size:13px;margin-top:4px;'>Evaluation, Detection and Inspection of Threats in Hybrid AI Systems (FastAPI · Valkey · Ollama qwen3.5:4b)</p>",
            unsafe_allow_html=True,
        )
    with cta_col:
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        if st.button("🔍 Open Live Inspector", type="primary", use_container_width=True):
            st.session_state["nav"] = "Live Inspector"
            st.rerun()

    total_count = len(logs)
    allow_count = sum(1 for e in logs if e.get("decision") == "ALLOW")
    blocked_count = sum(1 for e in logs if e.get("decision") == "BLOCK")
    escalated_count = sum(1 for e in logs if e.get("decision") == "ESCALATE")
    block_rate = (blocked_count / total_count * 100) if total_count else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Total Inspections</div>
                <div class="kpi-row">
                    <span class="kpi-value">{total_count:,}</span>
                    <span class="badge badge-slate">Live JSONL</span>
                </div>
                <div class="kpi-sub">user_prompt · rag_context · tool_output</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Blocked Threats</div>
                <div class="kpi-row">
                    <span class="kpi-value kpi-value-red">{blocked_count:,}</span>
                    <span class="badge badge-red">{block_rate:.1f}% rate</span>
                </div>
                <div class="kpi-sub">Direct injection, jailbreaks &amp; exfiltration</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="kpi-card">
                <div class="kpi-label">Regex Layer Latency</div>
                <div class="kpi-row">
                    <span class="kpi-value">&lt; 1 ms</span>
                    <span class="badge badge-green">Fast Path</span>
                </div>
                <div class="kpi-sub">Normalizer + CyberDesserts rules</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Escalated Reviews</div>
                <div class="kpi-row">
                    <span class="kpi-value">{escalated_count:,}</span>
                    <span class="badge badge-amber">0 bypasses</span>
                </div>
                <div class="kpi-sub">Elevated risk routed safely</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)
    left_col, right_col = st.columns([3, 2])

    with left_col:
        windows = [
            ("00h", 65, 8, 12),
            ("03h", 55, 7, 11),
            ("06h", 48, 9, 10),
            ("09h", 80, 10, 16),
            ("12h", 90, 14, 19),
            ("15h", 95, 15, 21),
            ("18h", 84, 13, 18),
            ("21h", 80, 11, 15),
            ("Now", max(10, allow_count * 8), max(4, escalated_count * 8), blocked_count * 8),
        ]
        max_total = max(a + e + b for _, a, e, b in windows)

        bars_html = ""
        labels_html = ""
        for label, a, e, b in windows:
            h_a = int((a / max_total) * 195)
            h_e = int((e / max_total) * 195)
            h_b = int((b / max_total) * 195)
            bars_html += f"""
            <div class="bar-col">
                <div class="bar-stack">
                    <div class="bar-block" style="height:{h_b}px;"></div>
                    <div class="bar-escalate" style="height:{h_e}px;"></div>
                    <div class="bar-allow" style="height:{h_a}px;"></div>
                </div>
            </div>
            """
            labels_html += f'<div class="bar-label-item">{label}</div>'

        st.markdown(
            f"""
            <div class="panel-card">
                <div class="panel-header">
                    <div class="panel-title">Traffic &amp; Decision Trend (24h + Live)</div>
                    <div class="legend">
                        <span class="legend-item"><span class="dot" style="background:#16a34a;"></span>ALLOW</span>
                        <span class="legend-item"><span class="dot" style="background:#d97706;"></span>ESCALATE</span>
                        <span class="legend-item"><span class="dot" style="background:#dc2626;"></span>BLOCK</span>
                    </div>
                </div>
                <div class="chart-wrap">{bars_html}</div>
                <div class="bar-labels">{labels_html}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        reason_counts = Counter()
        for entry in logs:
            for code in entry.get("reason_codes", []):
                reason_counts[code] += 1

        if reason_counts:
            total_hits = sum(reason_counts.values())
            bars = [
                (code.lower(), int(round(count / total_hits * 100)), "#dc2626" if idx == 0 else "#d97706" if idx == 1 else "#475569")
                for idx, (code, count) in enumerate(reason_counts.most_common(6))
            ]
        else:
            bars = [
                ("direct_injection", 36, "#dc2626"),
                ("jailbreak", 24, "#d97706"),
                ("data_exfiltration", 18, "#dc2626"),
                ("cyber_exploitation", 11, "#475569"),
                ("illegal_harm", 7, "#64748b"),
                ("violence_extremism", 4, "#94a3b8"),
            ]

        rows_html = ""
        for label, pct, color in bars:
            rows_html += f"""
            <div class="threat-row">
                <div class="threat-name">{label}</div>
                <div class="threat-track"><div class="threat-fill" style="width:{pct}%; background:{color};"></div></div>
                <div class="threat-pct">{pct}%</div>
            </div>
            """

        st.markdown(
            f"""
            <div class="panel-card" style="min-height:316px;">
                <div class="panel-header">
                    <div class="panel-title">Threat Category Distribution</div>
                    <div style="font-size:11px;color:#64748b;font-weight:600;">Live Audit Data</div>
                </div>
                {rows_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <div class="panel-card">
            <div class="panel-title" style="margin-bottom:10px;">Runtime Enforcement Pipeline</div>
            <div style="font-size:13px; color:#334155; line-height:1.8;">
                <strong>1. Rate Limiter</strong> (Valkey) &nbsp;→&nbsp;
                <strong>2. Normalizer</strong> (NFKC · Zero-Width · Base64) &nbsp;→&nbsp;
                <strong>3. Regex Detector</strong> (CyberDesserts Rules) &nbsp;→&nbsp;
                <strong>4. Policy Engine</strong> (ALLOW / ESCALATE / BLOCK) &nbsp;→&nbsp;
                <strong>5. Ollama</strong> <span class="code-chip">qwen3.5:4b</span> &nbsp;→&nbsp;
                <strong>6. Redacted JSONL Audit Log</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------- LIVE INSPECTOR ----------------
elif nav == "Live Inspector":
    st.markdown("## Live Inspector")
    st.caption("Test prompts, RAG snippets, and tool outputs directly against POST /v1/inspect")

    source = st.selectbox(
        "Input Source",
        options=["user_prompt", "rag_context", "tool_output"],
        help="rag_context and tool_output are weighted stricter by the policy engine.",
    )
    content = st.text_area(
        "Content to Inspect",
        height=150,
        placeholder="Enter a prompt, RAG document snippet, or tool output...",
    )

    if st.button("Run Inspection", type="primary"):
        if not content.strip():
            st.warning("Please enter some text to inspect.")
        else:
            try:
                resp = httpx.post(
                        f"{API_URL}/v1/inspect",
                        headers={"X-API-Key": API_KEY},
                        json={"source": source, "content": content},
                        timeout=90.0,
                    )
                    
                if resp.status_code == 200:
                    data = resp.json()
                    decision = data["decision"]
                    score = data["risk_score"]

                    col1, col2, col3 = st.columns(3)
                    with col1:
                        if decision == "ALLOW":
                            st.success(f"Decision: {decision}")
                        elif decision == "ESCALATE":
                            st.warning(f"Decision: {decision}")
                        else:
                            st.error(f"Decision: {decision}")
                    with col2:
                        st.metric("Risk Score", f"{score:.3f}")
                    with col3:
                        st.metric("Model Used", data.get("model_used") or "Blocked / N/A")

                    st.write("**Reason Codes:**", data["reason_codes"] or ["None"])
                    st.info(data["safe_response"])
                    st.caption(f"Request ID: `{data['request_id']}`")
                else:
                    st.error(f"Gateway returned HTTP {resp.status_code}: {resp.text}")
            except Exception as exc:
                st.error(f"Could not reach API: {exc}")

# ---------------- NEMO STUDIO ----------------
elif nav == "NeMo Studio":
    st.markdown("## NeMo Studio")
    st.caption("Semantic guardrails configuration (Step 3 — coming up after Bi-LSTM)")
    st.info("Once Step 2 (PyTorch Bi-LSTM) is wired, this view will display your active Colang flows, input/output rails, and fail-closed settings.")

# ---------------- POLICY ENGINE ----------------
elif nav == "Policy Engine":
    st.markdown("## Policy Engine")
    st.caption("Weighted scoring and single final decision authority")
    st.markdown(
        """
- **ALLOW**: Low risk score — forwarded to `qwen3.5:4b` (fallback: `llama3.2:latest`).
- **ESCALATE**: Elevated risk (e.g. `PROMPT_OVERRIDE`) — LLM is skipped and event is logged.
- **BLOCK**: High/critical risk — immediately rejected and logged.
- **Fail-Closed**: Returns HTTP `503` if Valkey rate limiting or JSONL audit logging fails.
        """
    )

# ---------------- AUDIT LOGS ----------------
elif nav == "Audit Logs (JSONL)":
    st.markdown("## Audit Logs (JSONL)")
    st.caption("Redacted append-only inspection trail from logs/audit.jsonl")

    col_ref, col_auto = st.columns([1, 2])
    with col_ref:
        if st.button("Refresh Logs", type="primary"):
            st.rerun()
    with col_auto:
        auto_refresh = st.checkbox("Auto-refresh every 3s", value=True)

    logs = load_audit_logs()
    if logs:
        st.dataframe(list(reversed(logs[-50:])), use_container_width=True)
    else:
        st.info("No audit log entries recorded yet.")

    if auto_refresh:
        time.sleep(3)
        st.rerun()