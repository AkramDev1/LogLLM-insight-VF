import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
from streamlit_autorefresh import st_autorefresh

# ── Configuration page ──────────────────────────────────────────────
st.set_page_config(
    page_title="LogLLM-Insight",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE = "http://backend:8000"

# ── CSS personnalisé ────────────────────────────────────────────────
st.markdown("""
<style>
  /* Police et fond général */
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Syne:wght@400;700;800&display=swap');

  html, body, [class*="css"] {
    font-family: 'Syne', sans-serif;
    background-color: #0a0e1a;
    color: #e2e8f0;
  }

  /* Header principal */
  .main-header {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0f172a 100%);
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 24px 32px;
    margin-bottom: 24px;
    position: relative;
    overflow: hidden;
  }
  .main-header::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg, #3b82f6, #06b6d4, #8b5cf6);
  }
  .main-header h1 {
    font-family: 'Syne', sans-serif;
    font-weight: 800;
    font-size: 2rem;
    color: #f1f5f9;
    margin: 0;
    letter-spacing: -0.5px;
  }
  .main-header p {
    color: #64748b;
    margin: 4px 0 0 0;
    font-size: 0.9rem;
    font-family: 'JetBrains Mono', monospace;
  }

  /* Cartes de stats */
  .stat-card {
    background: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 10px;
    padding: 20px;
    text-align: center;
    transition: border-color 0.2s;
  }
  .stat-card:hover { border-color: #3b82f6; }
  .stat-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 2.2rem;
    font-weight: 600;
    line-height: 1;
  }
  .stat-label {
    color: #64748b;
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-top: 6px;
  }

  /* Badge sévérité */
  .badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
  }
  .badge-critique { background:#450a0a; color:#fca5a5; border:1px solid #991b1b; }
  .badge-haute    { background:#431407; color:#fdba74; border:1px solid #9a3412; }
  .badge-moyenne  { background:#422006; color:#fcd34d; border:1px solid #92400e; }
  .badge-basse    { background:#052e16; color:#86efac; border:1px solid #166534; }

  /* Rapport LLM */
  .report-card {
    background: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 10px;
    padding: 20px;
    margin-top: 12px;
  }
  .report-section {
    margin-bottom: 14px;
  }
  .report-title {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    color: #475569;
    margin-bottom: 6px;
    font-family: 'JetBrains Mono', monospace;
  }
  .report-content {
    color: #cbd5e1;
    font-size: 0.92rem;
    line-height: 1.6;
  }
  .action-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin-bottom: 6px;
    color: #94a3b8;
    font-size: 0.88rem;
  }
  .action-num {
    background: #1e40af;
    color: #93c5fd;
    border-radius: 50%;
    width: 20px;
    height: 20px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.7rem;
    flex-shrink: 0;
    font-family: 'JetBrains Mono', monospace;
  }
  .log-line {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    background: #020617;
    border: 1px solid #1e293b;
    border-radius: 4px;
    padding: 4px 8px;
    color: #f97316;
    margin-bottom: 4px;
    word-break: break-all;
  }

  /* Status indicator */
  .status-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 6px;
    animation: pulse 2s infinite;
  }
  .status-ok   { background: #22c55e; }
  .status-err  { background: #ef4444; }
  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50%       { opacity: 0.4; }
  }

  /* Sidebar */
  [data-testid="stSidebar"] {
    background: #0a0e1a;
    border-right: 1px solid #1e293b;
  }

  /* Masquer éléments Streamlit par défaut */
  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding-top: 1rem; }
</style>
""", unsafe_allow_html=True)

# ── Auto-refresh toutes les 5 secondes ─────────────────────────────
st_autorefresh(interval=5000, key="autorefresh")

# ── Fonctions API ───────────────────────────────────────────────────
@st.cache_data(ttl=4)
def fetch_health():
    try:
        r = requests.get(f"{API_BASE}/health", timeout=3)
        return r.json()
    except Exception:
        return {"status": "error", "models_loaded": False}

@st.cache_data(ttl=4)
def fetch_stats():
    try:
        r = requests.get(f"{API_BASE}/stats", timeout=3)
        return r.json()
    except Exception:
        return {"total_logs": 0, "total_anomalies": 0,
                "anomalies_stored": 0}

@st.cache_data(ttl=4)
def fetch_anomalies(limit=50, severite=None):
    try:
        params = {"limit": limit}
        if severite and severite != "Toutes":
            params["severite"] = severite
        r = requests.get(f"{API_BASE}/anomalies",
                         params=params, timeout=5)
        return r.json()
    except Exception:
        return []

@st.cache_data(ttl=4)
def fetch_timeline():
    try:
        r = requests.get(f"{API_BASE}/timeline", timeout=3)
        return r.json()
    except Exception:
        return []

def inject_log(line: str):
    try:
        r = requests.post(
            f"{API_BASE}/test/inject",
            params={"line": line}, timeout=5
        )
        return r.json()
    except Exception as e:
        return {"error": str(e)}

# ── Helpers ─────────────────────────────────────────────────────────
SEVERITY_COLORS = {
    "Critique": "#ef4444",
    "Haute":    "#f97316",
    "Moyenne":  "#eab308",
    "Basse":    "#22c55e",
}

def severity_badge(s: str) -> str:
    cls = f"badge-{s.lower()}"
    return f'<span class="badge {cls}">{s}</span>'

def format_ts(ts: str) -> str:
    try:
        dt = datetime.fromisoformat(ts)
        return dt.strftime("%H:%M:%S")
    except Exception:
        return ts[:8]

# ── Sidebar ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🛡️ LogLLM-Insight")
    st.markdown("---")

    health = fetch_health()
    ok     = health.get("status") == "ok"
    ml     = health.get("models_loaded", False)

    dot_api = "status-ok" if ok else "status-err"
    dot_ml  = "status-ok" if ml else "status-err"

    st.markdown(
        f'<span class="status-dot {dot_api}"></span>'
        f'**API** : {"En ligne" if ok else "Hors ligne"}',
        unsafe_allow_html=True
    )
    st.markdown(
        f'<span class="status-dot {dot_ml}"></span>'
        f'**Modèles** : {"Chargés ✓" if ml else "Non chargés ✗"}',
        unsafe_allow_html=True
    )

    st.markdown("---")
    st.markdown("#### 🔍 Filtres")
    sev_filter = st.selectbox(
        "Sévérité",
        ["Toutes", "Critique", "Haute", "Moyenne", "Basse"]
    )
    limit = st.slider("Nombre d'alertes", 10, 200, 50)

    st.markdown("---")
    st.markdown("#### 🧪 Injecter un log test")

    presets = {
        "Brute-force SSH": "Jan 10 08:32:11 server sshd[1234]: Failed password for root from 192.168.1.5 port 22 ssh2",
        "Scan de ports":   "Jan 10 09:00:01 server kernel: UFW BLOCK IN=eth0 SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=4444",
        "Erreur Nginx":    "2024/01/10 10:15:32 [error] 123#0: *1 connect() failed (111: Connection refused)",
        "Personnalisé":    "",
    }

    preset = st.selectbox("Scénario prédéfini", list(presets.keys()))
    log_input = st.text_area(
        "Ligne de log",
        value=presets[preset],
        height=80
    )

    if st.button("🚀 Injecter", use_container_width=True):
        if log_input.strip():
            result = inject_log(log_input.strip())
            st.success(f"Injecté ! Anomalies : {result.get('anomalies', '?')}")
            st.cache_data.clear()
        else:
            st.warning("Log vide")

    st.markdown("---")
    st.markdown(
        '<p style="color:#334155;font-size:0.75rem;text-align:center;">'
        'LogLLM-Insight v1.0<br>PFE Master Informatique 2024–2025'
        '</p>',
        unsafe_allow_html=True
    )

# ── Header principal ────────────────────────────────────────────────
now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
st.markdown(f"""
<div class="main-header">
  <h1>🛡️ LogLLM-Insight</h1>
  <p>Analyse Intelligente des Logs Cloud · Mis à jour : {now}</p>
</div>
""", unsafe_allow_html=True)

# ── Stats Cards ─────────────────────────────────────────────────────
stats     = fetch_stats()
anomalies = fetch_anomalies(limit, sev_filter)
timeline  = fetch_timeline()

c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(f"""
    <div class="stat-card">
      <div class="stat-value" style="color:#3b82f6;">
        {stats.get('total_logs', 0):,}
      </div>
      <div class="stat-label">Logs traités</div>
    </div>""", unsafe_allow_html=True)

with c2:
    st.markdown(f"""
    <div class="stat-card">
      <div class="stat-value" style="color:#ef4444;">
        {stats.get('total_anomalies', 0):,}
      </div>
      <div class="stat-label">Anomalies détectées</div>
    </div>""", unsafe_allow_html=True)

with c3:
    stored = stats.get('anomalies_stored', 0)
    st.markdown(f"""
    <div class="stat-card">
      <div class="stat-value" style="color:#f97316;">
        {stored}
      </div>
      <div class="stat-label">Alertes en mémoire</div>
    </div>""", unsafe_allow_html=True)

with c4:
    # Répartition par sévérité
    if anomalies:
        critiques = sum(1 for a in anomalies
                        if a.get("severite") == "Critique")
    else:
        critiques = 0
    st.markdown(f"""
    <div class="stat-card">
      <div class="stat-value" style="color:#8b5cf6;">
        {critiques}
      </div>
      <div class="stat-label">Critiques actives</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Timeline + Répartition ──────────────────────────────────────────
col_left, col_right = st.columns([2, 1])

with col_left:
    st.markdown("#### 📈 Timeline des scores d'anomalie")

    if timeline:
        df_tl = pd.DataFrame(timeline)
        df_tl["timestamp"] = pd.to_datetime(df_tl["timestamp"])
        df_tl = df_tl.sort_values("timestamp")

        color_map = {
            "Critique": "#ef4444",
            "Haute":    "#f97316",
            "Moyenne":  "#eab308",
            "Basse":    "#22c55e",
        }

        fig = go.Figure()

        # Zone de seuil
        fig.add_hline(
            y=1.0, line_dash="dash",
            line_color="#475569", line_width=1,
            annotation_text="Seuil d'alerte",
            annotation_font_color="#475569"
        )

        # Points colorés par sévérité
        for sev, color in color_map.items():
            mask = df_tl["severite"] == sev
            if mask.any():
                sub = df_tl[mask]
                fig.add_trace(go.Scatter(
                    x=sub["timestamp"],
                    y=sub["score"],
                    mode="markers+lines",
                    name=sev,
                    marker=dict(color=color, size=8,
                                symbol="circle",
                                line=dict(color="#0f172a", width=1)),
                    line=dict(color=color, width=1.5, dash="dot"),
                ))

        fig.update_layout(
            paper_bgcolor="#0a0e1a",
            plot_bgcolor="#0f172a",
            font=dict(color="#94a3b8", family="JetBrains Mono"),
            xaxis=dict(
                gridcolor="#1e293b", showgrid=True,
                title="", color="#64748b"
            ),
            yaxis=dict(
                gridcolor="#1e293b", showgrid=True,
                title="Score fusionné", color="#64748b"
            ),
            legend=dict(
                bgcolor="#0f172a",
                bordercolor="#1e293b",
                borderwidth=1
            ),
            margin=dict(l=10, r=10, t=10, b=10),
            height=280,
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Aucune donnée de timeline. Injectez des logs pour commencer.")

with col_right:
    st.markdown("#### 🍩 Répartition par sévérité")

    if anomalies:
        sev_counts = {}
        for a in anomalies:
            s = a.get("severite", "Inconnue")
            sev_counts[s] = sev_counts.get(s, 0) + 1

        fig2 = go.Figure(data=[go.Pie(
            labels=list(sev_counts.keys()),
            values=list(sev_counts.values()),
            hole=0.55,
            marker=dict(
                colors=[color_map.get(s, "#64748b")
                        for s in sev_counts.keys()],
                line=dict(color="#0a0e1a", width=2)
            ),
            textfont=dict(
                family="JetBrains Mono",
                color="#e2e8f0"
            ),
        )])
        fig2.update_layout(
            paper_bgcolor="#0a0e1a",
            font=dict(color="#94a3b8"),
            showlegend=True,
            legend=dict(bgcolor="#0a0e1a",
                        bordercolor="#1e293b"),
            margin=dict(l=10, r=10, t=10, b=10),
            height=280,
        )
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("Aucune anomalie détectée.")

st.markdown("<br>", unsafe_allow_html=True)

# ── Tableau des anomalies ───────────────────────────────────────────
st.markdown("#### 🚨 Tableau des alertes")

if anomalies:
    # En-tête
    h1, h2, h3, h4, h5, h6 = st.columns([1, 1.5, 2, 1.2, 1.2, 1.2])
    for col, label in zip(
        [h1, h2, h3, h4, h5, h6],
        ["#ID", "Heure", "Template", "Score", "Sévérité", "Source"]
    ):
        col.markdown(
            f'<p style="color:#475569;font-size:0.75rem;'
            f'text-transform:uppercase;letter-spacing:1px;'
            f'font-family:JetBrains Mono,monospace;'
            f'margin-bottom:4px;">{label}</p>',
            unsafe_allow_html=True
        )

    st.markdown(
        '<hr style="border-color:#1e293b;margin:4px 0 8px 0;">',
        unsafe_allow_html=True
    )

    # Lignes
    selected_id = st.session_state.get("selected_id", None)

    for anomaly in anomalies:
        aid  = anomaly.get("id", "?")
        ts   = format_ts(anomaly.get("timestamp", ""))
        tpl  = anomaly.get("template", "")[:45] + "…" \
               if len(anomaly.get("template", "")) > 45 \
               else anomaly.get("template", "")
        scr  = f"{anomaly.get('score_final', 0):.3f}"
        sev  = anomaly.get("severite", "?")
        src  = anomaly.get("source", "?")

        c1, c2, c3, c4, c5, c6 = st.columns([1, 1.5, 2, 1.2, 1.2, 1.2])
        c1.markdown(
            f'<p style="font-family:JetBrains Mono,monospace;'
            f'color:#3b82f6;font-size:0.85rem;">#{aid}</p>',
            unsafe_allow_html=True
        )
        c2.markdown(
            f'<p style="font-family:JetBrains Mono,monospace;'
            f'color:#64748b;font-size:0.82rem;">{ts}</p>',
            unsafe_allow_html=True
        )
        c3.markdown(
            f'<p style="font-family:JetBrains Mono,monospace;'
            f'color:#cbd5e1;font-size:0.8rem;">{tpl}</p>',
            unsafe_allow_html=True
        )
        c4.markdown(
            f'<p style="font-family:JetBrains Mono,monospace;'
            f'color:{SEVERITY_COLORS.get(sev,"#fff")};'
            f'font-size:0.85rem;">{scr}</p>',
            unsafe_allow_html=True
        )
        c5.markdown(severity_badge(sev), unsafe_allow_html=True)
        if c6.button("📋 Rapport", key=f"btn_{aid}"):
            st.session_state["selected_id"] = aid

    # ── Rapport LLM détaillé ────────────────────────────────────────
    if selected_id is not None:
        selected = next(
            (a for a in anomalies if a.get("id") == selected_id),
            None
        )
        if selected and selected.get("report"):
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("#### 🤖 Rapport d'incident — Gemini Flash")

            r = selected["report"]
            sev_col = SEVERITY_COLORS.get(
                selected.get("severite", ""), "#64748b"
            )

            # En-tête rapport
            st.markdown(f"""
            <div class="report-card">
              <div style="display:flex;align-items:center;
                          gap:16px;margin-bottom:16px;
                          padding-bottom:16px;
                          border-bottom:1px solid #1e293b;">
                <div>
                  <div style="font-size:1.1rem;font-weight:700;
                               color:#f1f5f9;">
                    {r.get('type_incident','N/A')}
                  </div>
                  <div style="margin-top:4px;">
                    {severity_badge(r.get('severite', selected.get('severite','?')))}
                    <span style="color:#475569;font-size:0.8rem;
                                 margin-left:8px;
                                 font-family:JetBrains Mono,monospace;">
                      Anomalie #{selected_id} ·
                      {format_ts(selected.get('timestamp',''))}
                    </span>
                  </div>
                </div>
              </div>

              <div class="report-section">
                <div class="report-title">🔍 Cause probable</div>
                <div class="report-content">
                  {r.get('cause_probable','N/A')}
                </div>
              </div>
            """, unsafe_allow_html=True)

            # Logs suspects
            logs_s = r.get("logs_suspects", [])
            if logs_s:
                logs_html = "".join(
                    f'<div class="log-line">{lg}</div>'
                    for lg in logs_s[:5]
                )
                st.markdown(f"""
                <div class="report-section">
                  <div class="report-title">📄 Logs suspects</div>
                  {logs_html}
                </div>""", unsafe_allow_html=True)

            # Actions recommandées
            actions = r.get("actions", [])
            if actions:
                acts_html = "".join(
                    f'<div class="action-item">'
                    f'<div class="action-num">{i+1}</div>'
                    f'<div>{a}</div></div>'
                    for i, a in enumerate(actions)
                )
                st.markdown(f"""
                <div class="report-section">
                  <div class="report-title">⚡ Actions recommandées</div>
                  {acts_html}
                </div>""", unsafe_allow_html=True)

            # Scores techniques
            st.markdown(f"""
              <div class="report-section">
                <div class="report-title">📊 Scores techniques</div>
                <div style="display:flex;gap:20px;flex-wrap:wrap;">
                  <div style="font-family:JetBrains Mono,monospace;
                               font-size:0.82rem;color:#94a3b8;">
                    AE : <span style="color:#3b82f6;">
                      {selected.get('score_ae',0):.4f}
                    </span>
                  </div>
                  <div style="font-family:JetBrains Mono,monospace;
                               font-size:0.82rem;color:#94a3b8;">
                    LSTM : <span style="color:#8b5cf6;">
                      {selected.get('score_lstm',0):.4f}
                    </span>
                  </div>
                  <div style="font-family:JetBrains Mono,monospace;
                               font-size:0.82rem;color:#94a3b8;">
                    Fusionné : <span style=
                      "color:{sev_col};font-weight:600;">
                      {selected.get('score_final',0):.4f}
                    </span>
                  </div>
                  <div style="font-family:JetBrains Mono,monospace;
                               font-size:0.82rem;color:#94a3b8;">
                    Source : <span style="color:#e2e8f0;">
                      {selected.get('source','?')}
                    </span>
                  </div>
                </div>
              </div>
            </div>
            """, unsafe_allow_html=True)

else:
    st.markdown("""
    <div style="background:#0f172a;border:1px dashed #1e293b;
                border-radius:10px;padding:40px;text-align:center;">
      <div style="font-size:2rem;margin-bottom:12px;">🔍</div>
      <div style="color:#475569;">Aucune anomalie détectée pour le moment.</div>
      <div style="color:#334155;font-size:0.85rem;margin-top:8px;">
        Injectez des logs via la barre latérale pour tester le système.
      </div>
    </div>
    """, unsafe_allow_html=True)