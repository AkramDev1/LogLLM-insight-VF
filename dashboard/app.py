import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from streamlit_autorefresh import st_autorefresh
import math

st.set_page_config(
    page_title="LogLLM-Insight | SOC Dashboard",
    page_icon="shield",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE = "http://backend:8000"
st_autorefresh(interval=5000, key="autorefresh")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Rajdhani:wght@400;500;600;700&family=Orbitron:wght@400;700;900&display=swap');
:root {
  --bg:        #030712;
  --bg2:       #0a0f1e;
  --bg3:       #0d1424;
  --bg4:       #111827;
  --bdr:       #1e3a5f;
  --bdr2:      #1d4ed8;
  --txt:       #e2e8f0;
  --muted:     #4b6a8a;
  --dim:       #2d4a6a;
  --blue:      #3b82f6;
  --cyan:      #06b6d4;
  --green:     #10b981;
  --red:       #ef4444;
  --orange:    #f97316;
  --yellow:    #eab308;
  --purple:    #8b5cf6;
  --mono:      'Share Tech Mono', monospace;
  --ui:        'Rajdhani', sans-serif;
  --display:   'Orbitron', monospace;
}
*{box-sizing:border-box;}
html,body,[class*="css"],.stApp{background:var(--bg)!important;color:var(--txt)!important;font-family:var(--ui)!important;}
.stApp::before{content:'';position:fixed;inset:0;background:repeating-linear-gradient(0deg,transparent,transparent 2px,rgba(0,20,40,.06) 2px,rgba(0,20,40,.06) 4px);pointer-events:none;z-index:9999;}
#MainMenu,footer,header{visibility:hidden;}
.block-container{padding:1rem 1.5rem!important;max-width:100%!important;}
[data-testid="stSidebar"]{background:var(--bg2)!important;border-right:1px solid var(--bdr)!important;}
[data-testid="stSidebar"]>div{background:transparent!important;}

/* Header */
.hdr{background:linear-gradient(135deg,#050d1a,#0a1628,#050d1a);border:1px solid var(--bdr);border-top:2px solid var(--blue);border-radius:4px;padding:18px 24px;margin-bottom:16px;display:flex;align-items:center;justify-content:space-between;overflow:hidden;position:relative;}
.hdr::after{content:'';position:absolute;top:0;left:-60%;width:60%;height:100%;background:linear-gradient(90deg,transparent,rgba(59,130,246,.04),transparent);animation:sweep 6s infinite;}
@keyframes sweep{0%{left:-60%}100%{left:140%}}
.hdr-title{font-family:var(--display);font-size:1.4rem;font-weight:900;letter-spacing:3px;text-transform:uppercase;}
.hdr-title span{color:var(--blue);}
.hdr-sub{font-family:var(--mono);font-size:.68rem;color:var(--muted);margin-top:3px;letter-spacing:1px;}
.hdr-time{font-family:var(--mono);font-size:1rem;color:var(--cyan);letter-spacing:2px;text-align:right;}
.hdr-date{font-family:var(--mono);font-size:.65rem;color:var(--muted);text-align:right;margin-top:2px;}

/* Metric cards */
.mgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px;}
.mcard{background:var(--bg3);border:1px solid var(--bdr);border-radius:4px;padding:14px 18px;position:relative;overflow:hidden;}
.mcard::before{content:'';position:absolute;top:0;left:0;width:3px;height:100%;}
.mcard.b::before{background:var(--blue)}.mcard.r::before{background:var(--red)}
.mcard.o::before{background:var(--orange)}.mcard.p::before{background:var(--purple)}
.mcard:hover{border-color:var(--bdr2);}
.mlabel{font-family:var(--mono);font-size:.6rem;color:var(--muted);text-transform:uppercase;letter-spacing:2px;margin-bottom:6px;}
.mval{font-family:var(--display);font-size:1.8rem;font-weight:700;line-height:1;}
.mval.b{color:var(--blue)}.mval.r{color:var(--red)}.mval.o{color:var(--orange)}.mval.p{color:var(--purple)}
.msub{font-family:var(--mono);font-size:.55rem;color:var(--dim);margin-top:3px;}

/* Section titles */
.stitle{font-family:var(--mono);font-size:.65rem;color:var(--blue);text-transform:uppercase;letter-spacing:3px;margin-bottom:8px;display:flex;align-items:center;gap:8px;}
.stitle::after{content:'';flex:1;height:1px;background:linear-gradient(90deg,var(--bdr),transparent);}

/* Status */
.srow{display:flex;align-items:center;gap:8px;margin-bottom:6px;font-family:var(--mono);font-size:.75rem;}
.dot{width:7px;height:7px;border-radius:50%;flex-shrink:0;}
.ok{background:var(--green);box-shadow:0 0 6px var(--green);animation:blink 2s infinite;}
.er{background:var(--red);box-shadow:0 0 5px var(--red);}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.4}}

/* Badges */
.badge{display:inline-block;padding:2px 8px;border-radius:2px;font-family:var(--mono);font-size:.65rem;font-weight:600;letter-spacing:1px;text-transform:uppercase;}
.badge-critique{background:rgba(239,68,68,.15);color:#fca5a5;border:1px solid rgba(239,68,68,.4);}
.badge-haute{background:rgba(249,115,22,.15);color:#fdba74;border:1px solid rgba(249,115,22,.4);}
.badge-moyenne{background:rgba(234,179,8,.15);color:#fde047;border:1px solid rgba(234,179,8,.4);}
.badge-basse{background:rgba(34,197,94,.15);color:#86efac;border:1px solid rgba(34,197,94,.4);}

/* Table */
.thead{display:grid;grid-template-columns:50px 75px 1fr 85px 100px 75px 85px;padding:8px 14px;background:var(--bg4);border:1px solid var(--bdr);border-bottom:none;border-radius:4px 4px 0 0;font-family:var(--mono);font-size:.58rem;color:var(--muted);text-transform:uppercase;letter-spacing:2px;}
.trow{display:grid;grid-template-columns:50px 75px 1fr 85px 100px 75px 85px;padding:9px 14px;border:1px solid rgba(30,58,95,.3);border-top:none;align-items:center;transition:background .15s;}
.trow:hover{background:rgba(59,130,246,.04);}
.trow:last-child{border-radius:0 0 4px 4px;}
.cid{font-family:var(--mono);color:var(--blue);font-size:.75rem;}
.cts{font-family:var(--mono);color:var(--muted);font-size:.68rem;}
.ctpl{font-family:var(--mono);color:var(--txt);font-size:.68rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.csco{font-family:var(--display);font-size:.75rem;font-weight:700;}
.csrc{font-family:var(--mono);color:var(--muted);font-size:.65rem;}

/* Pagination */
.pgn{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:12px;font-family:var(--mono);font-size:.68rem;color:var(--muted);}
.pgn-info{color:var(--blue);}

/* Report */
.rpanel{background:var(--bg3);border:1px solid var(--bdr);border-left:3px solid var(--blue);border-radius:4px;padding:18px 22px;margin-top:14px;}
.rtitle{font-family:var(--display);font-size:.95rem;font-weight:700;color:var(--txt);letter-spacing:2px;text-transform:uppercase;margin-bottom:4px;}
.rmeta{font-family:var(--mono);font-size:.65rem;color:var(--muted);margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid var(--bdr);}
.rlabel{font-family:var(--mono);font-size:.58rem;color:var(--cyan);text-transform:uppercase;letter-spacing:2px;margin-bottom:5px;margin-top:12px;}
.rcause{font-family:var(--ui);font-size:.88rem;color:#94a3b8;line-height:1.6;}
.rlog{font-family:var(--mono);font-size:.68rem;background:#050d1a;border:1px solid var(--bdr);border-left:2px solid var(--orange);padding:5px 9px;margin-bottom:3px;color:#fb923c;border-radius:2px;word-break:break-all;}
.ract{display:flex;align-items:flex-start;gap:8px;margin-bottom:6px;font-family:var(--ui);font-size:.83rem;color:#94a3b8;}
.rnum{background:rgba(59,130,246,.2);color:var(--blue);border:1px solid rgba(59,130,246,.4);border-radius:2px;min-width:20px;height:20px;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:.6rem;flex-shrink:0;}
.scrow{display:flex;gap:20px;flex-wrap:wrap;margin-top:6px;}
.scitem{font-family:var(--mono);font-size:.68rem;color:var(--muted);}
.scitem span{font-weight:700;margin-left:3px;}

/* Sidebar */
.sbar-sec{font-family:var(--mono);font-size:.58rem;color:var(--blue);text-transform:uppercase;letter-spacing:3px;margin:14px 0 7px;padding-bottom:3px;border-bottom:1px solid var(--bdr);}
.sbar-info{font-family:var(--mono);font-size:.65rem;color:var(--muted);line-height:1.9;}
.ival{color:var(--cyan);float:right;}

/* Filter bar */
.fbar{background:var(--bg3);border:1px solid var(--bdr);border-radius:4px;padding:10px 14px;margin-bottom:10px;display:flex;align-items:center;gap:12px;font-family:var(--mono);font-size:.65rem;color:var(--muted);}
</style>
""", unsafe_allow_html=True)

# ── INIT SESSION STATE ───────────────────────────────────────────────
if "page" not in st.session_state:
    st.session_state.page = 0
if "selected_id" not in st.session_state:
    st.session_state.selected_id = None
if "sev_filter" not in st.session_state:
    st.session_state.sev_filter = "Toutes"
if "src_filter" not in st.session_state:
    st.session_state.src_filter = "Tous"
if "search" not in st.session_state:
    st.session_state.search = ""

ROWS_PER_PAGE = 10
SEV_COLOR = {"Critique":"#ef4444","Haute":"#f97316","Moyenne":"#eab308","Basse":"#22c55e"}

# ── API ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=4)
def get_health():
    try: return requests.get(f"{API_BASE}/health", timeout=3).json()
    except: return {"status":"error","models_loaded":False,"theta":0,"vocab_size":0}

@st.cache_data(ttl=4)
def get_stats():
    try: return requests.get(f"{API_BASE}/stats", timeout=3).json()
    except: return {"total_logs":0,"total_anomalies":0,"anomalies_stored":0}

@st.cache_data(ttl=4)
def get_all_anomalies():
    try: return requests.get(f"{API_BASE}/anomalies?limit=200", timeout=5).json()
    except: return []

@st.cache_data(ttl=4)
def get_timeline():
    try: return requests.get(f"{API_BASE}/timeline", timeout=3).json()
    except: return []

def inject(line):
    try: return requests.post(f"{API_BASE}/test/inject", params={"line":line}, timeout=5).json()
    except Exception as e: return {"error":str(e)}

def badge(s):
    return f'<span class="badge badge-{s.lower()}">{s.upper()}</span>'

def fmt_t(ts):
    try: return datetime.fromisoformat(ts).strftime("%H:%M:%S")
    except: return str(ts)[:8]

# ── SIDEBAR ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="text-align:center;padding:14px 0 6px;">
      <div style="font-family:'Orbitron',monospace;font-size:.85rem;font-weight:900;color:#3b82f6;letter-spacing:4px;">LOGLLM</div>
      <div style="font-family:'Orbitron',monospace;font-size:.5rem;color:#1e3a5f;letter-spacing:6px;margin-top:2px;">INSIGHT</div>
    </div>""", unsafe_allow_html=True)

    h = get_health()
    s = get_stats()
    ok = h.get("status") == "ok"
    ml = h.get("models_loaded", False)

    st.markdown('<div class="sbar-sec">System Status</div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="srow"><div class="dot {'ok' if ok else 'er'}"></div>
      <span style="color:#94a3b8;">API Backend</span>
      <span style="margin-left:auto;color:{'#10b981' if ok else '#ef4444'};">{'ONLINE' if ok else 'OFFLINE'}</span>
    </div>
    <div class="srow"><div class="dot {'ok' if ml else 'er'}"></div>
      <span style="color:#94a3b8;">ML Models</span>
      <span style="margin-left:auto;color:{'#10b981' if ml else '#ef4444'};">{'LOADED' if ml else 'ERROR'}</span>
    </div>
    <div class="srow"><div class="dot ok"></div>
      <span style="color:#94a3b8;">Detection Engine</span>
      <span style="margin-left:auto;color:#10b981;">ACTIVE</span>
    </div>""", unsafe_allow_html=True)

    st.markdown('<div class="sbar-sec">Threat Intel</div>', unsafe_allow_html=True)
    theta_val = h.get('theta', 0) or 0
    st.markdown(f"""
    <div class="sbar-info">
      <div>LOGS PROCESSED <span class="ival">{s.get('total_logs',0):,}</span></div>
      <div>ANOMALIES TOTAL <span class="ival" style="color:#ef4444">{s.get('total_anomalies',0)}</span></div>
      <div>IN MEMORY <span class="ival" style="color:#f97316">{s.get('anomalies_stored',0)}</span></div>
      <div>AE THRESHOLD <span class="ival">{float(theta_val):.4f}</span></div>
      <div>VOCAB SIZE <span class="ival">{h.get('vocab_size',0)}</span></div>
    </div>""", unsafe_allow_html=True)

    st.markdown('<div class="sbar-sec">Filters</div>', unsafe_allow_html=True)

    new_sev = st.selectbox(
        "Severity",
        ["Toutes","Critique","Haute","Moyenne","Basse"],
        index=["Toutes","Critique","Haute","Moyenne","Basse"].index(
            st.session_state.sev_filter),
        label_visibility="collapsed"
    )
    if new_sev != st.session_state.sev_filter:
        st.session_state.sev_filter = new_sev
        st.session_state.page = 0
        st.session_state.selected_id = None

    new_src = st.selectbox(
        "Source",
        ["Tous","auth.log","syslog","ufw.log","access.log","test"],
        index=["Tous","auth.log","syslog","ufw.log","access.log","test"].index(
            st.session_state.src_filter
            if st.session_state.src_filter in
            ["Tous","auth.log","syslog","ufw.log","access.log","test"]
            else "Tous"),
        label_visibility="collapsed"
    )
    if new_src != st.session_state.src_filter:
        st.session_state.src_filter = new_src
        st.session_state.page = 0
        st.session_state.selected_id = None

    new_search = st.text_input(
        "Search template",
        value=st.session_state.search,
        placeholder="Search...",
        label_visibility="collapsed"
    )
    if new_search != st.session_state.search:
        st.session_state.search = new_search
        st.session_state.page = 0
        st.session_state.selected_id = None

    st.markdown('<div class="sbar-sec">Inject Test Log</div>', unsafe_allow_html=True)
    presets = {
        "HDFS ERROR":      "blk_-1608999687919862906 81109 203615 148 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906",
        "SSH Brute-Force": "Jan 10 08:32:11 server sshd[1234]: Failed password for root from 192.168.1.5 port 22 ssh2",
        "Port Scan UFW":   "Jan 10 09:00:01 server kernel: UFW BLOCK IN=eth0 SRC=10.0.0.5 DPT=22",
        "Custom":          "",
    }
    preset = st.selectbox("Preset", list(presets.keys()), label_visibility="collapsed")
    log_input = st.text_area("Log", value=presets[preset], height=65, label_visibility="collapsed")
    if st.button("INJECT", use_container_width=True):
        if log_input.strip():
            result = inject(log_input.strip())
            if "error" in result:
                st.error(f"Error: {result['error']}")
            else:
                st.success(f"OK — Anomalies: {result.get('anomalies','?')}")
            st.cache_data.clear()
        else:
            st.warning("Empty")

    st.markdown("""
    <div style="margin-top:20px;text-align:center;font-family:'Share Tech Mono',monospace;font-size:.58rem;color:#1e3a5f;">
      PFE MASTER INFORMATIQUE · 2024-2025
    </div>""", unsafe_allow_html=True)

# ── MAIN ─────────────────────────────────────────────────────────────
now = datetime.now()
st.markdown(f"""
<div class="hdr">
  <div>
    <div class="hdr-title">SHIELD LOG<span>LLM</span>-INSIGHT</div>
    <div class="hdr-sub">SECURITY OPERATIONS CENTER · AI-POWERED LOG ANALYSIS · LIVE</div>
  </div>
  <div>
    <div class="hdr-time">{now.strftime('%H:%M:%S')}</div>
    <div class="hdr-date">{now.strftime('%Y-%m-%d')} · MONITORING ACTIVE</div>
  </div>
</div>""", unsafe_allow_html=True)

all_anomalies = get_all_anomalies()
timeline      = get_timeline()
stats         = get_stats()

# Appliquer les filtres
filtered = all_anomalies
if st.session_state.sev_filter != "Toutes":
    filtered = [a for a in filtered if a.get("severite") == st.session_state.sev_filter]
if st.session_state.src_filter != "Tous":
    filtered = [a for a in filtered if a.get("source","") == st.session_state.src_filter]
if st.session_state.search:
    kw = st.session_state.search.lower()
    filtered = [a for a in filtered if kw in a.get("template","").lower()]

critiques = sum(1 for a in all_anomalies if a.get("severite") == "Critique")
hautes    = sum(1 for a in all_anomalies if a.get("severite") == "Haute")

st.markdown(f"""
<div class="mgrid">
  <div class="mcard b"><div class="mlabel">Logs Processed</div>
    <div class="mval b">{stats.get('total_logs',0):,}</div>
    <div class="msub">TOTAL SINCE STARTUP</div></div>
  <div class="mcard r"><div class="mlabel">Anomalies Detected</div>
    <div class="mval r">{stats.get('total_anomalies',0)}</div>
    <div class="msub">ALL LEVELS</div></div>
  <div class="mcard o"><div class="mlabel">Critical Threats</div>
    <div class="mval o">{critiques}</div>
    <div class="msub">IMMEDIATE ACTION</div></div>
  <div class="mcard p"><div class="mlabel">High Severity</div>
    <div class="mval p">{hautes}</div>
    <div class="msub">UNDER INVESTIGATION</div></div>
</div>""", unsafe_allow_html=True)

# ── CHARTS ───────────────────────────────────────────────────────────
cl, cr = st.columns([3, 1])

with cl:
    st.markdown('<div class="stitle">Anomaly Score Timeline</div>', unsafe_allow_html=True)
    if timeline:
        df = pd.DataFrame(timeline)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp")
        fig = go.Figure()
        fig.add_hline(y=1.0, line_dash="dot", line_color="#1e3a5f", line_width=1,
                      annotation_text="THRESHOLD", annotation_font=dict(color="#1e3a5f",size=9))
        cmap = {"Critique":"#ef4444","Haute":"#f97316","Moyenne":"#eab308","Basse":"#22c55e"}
        if "severite" in df.columns:
            for sev, color in cmap.items():
                sub = df[df["severite"] == sev]
                if not sub.empty:
                    fig.add_trace(go.Scatter(
                        x=sub["timestamp"], y=sub["score"],
                        mode="markers+lines", name=sev,
                        marker=dict(color=color,size=7,line=dict(color="#030712",width=1)),
                        line=dict(color=color,width=1.5,dash="dot"),
                    ))
        else:
            fig.add_trace(go.Scatter(x=df["timestamp"],y=df["score"],
                mode="markers+lines",marker=dict(color="#3b82f6",size=7),
                line=dict(color="#3b82f6",width=1.5)))
        fig.update_layout(
            paper_bgcolor="#030712",plot_bgcolor="#0a0f1e",height=220,
            font=dict(color="#4b6a8a",family="Share Tech Mono",size=9),
            xaxis=dict(gridcolor="#0d1a2a",color="#4b6a8a",title=""),
            yaxis=dict(gridcolor="#0d1a2a",color="#4b6a8a",title="SCORE"),
            legend=dict(bgcolor="#0a0f1e",bordercolor="#1e3a5f",borderwidth=1,font=dict(size=8)),
            margin=dict(l=8,r=8,t=8,b=8),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.markdown("""<div style="background:#0a0f1e;border:1px dashed #1e3a5f;
            border-radius:4px;padding:50px;text-align:center;
            font-family:'Share Tech Mono',monospace;font-size:.68rem;color:#1e3a5f;">
            NO TIMELINE DATA</div>""", unsafe_allow_html=True)

with cr:
    st.markdown('<div class="stitle">Distribution</div>', unsafe_allow_html=True)
    if all_anomalies:
        sev_c = {}
        for a in all_anomalies:
            sv = a.get("severite","?")
            sev_c[sv] = sev_c.get(sv,0) + 1
        fig2 = go.Figure(data=[go.Pie(
            labels=list(sev_c.keys()), values=list(sev_c.values()),
            hole=0.6,
            marker=dict(colors=[SEV_COLOR.get(s,"#3b82f6") for s in sev_c],
                        line=dict(color="#030712",width=3)),
            textfont=dict(family="Share Tech Mono",size=9),
        )])
        fig2.update_layout(
            paper_bgcolor="#030712",height=220,
            font=dict(color="#4b6a8a"),
            legend=dict(bgcolor="#030712",bordercolor="#1e3a5f",font=dict(size=8,family="Share Tech Mono")),
            margin=dict(l=4,r=4,t=4,b=4),
        )
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.markdown("""<div style="background:#0a0f1e;border:1px dashed #1e3a5f;
            border-radius:4px;padding:50px;text-align:center;
            font-family:'Share Tech Mono',monospace;font-size:.65rem;color:#1e3a5f;">
            NO DATA</div>""", unsafe_allow_html=True)

# ── ALERT TABLE WITH PAGINATION ───────────────────────────────────────
st.markdown(f'<div class="stitle" style="margin-top:6px;">Active Alerts ({len(filtered)} results)</div>',
            unsafe_allow_html=True)

if filtered:
    total_pages = max(1, math.ceil(len(filtered) / ROWS_PER_PAGE))
    page = min(st.session_state.page, total_pages - 1)
    start = page * ROWS_PER_PAGE
    end   = start + ROWS_PER_PAGE
    page_data = filtered[start:end]

    st.markdown("""
    <div class="thead">
      <div>ID</div><div>TIME</div><div>TEMPLATE / PATTERN</div>
      <div>SCORE</div><div>SEVERITY</div><div>SOURCE</div><div>ACTION</div>
    </div>""", unsafe_allow_html=True)

    for anomaly in page_data:
        aid = anomaly.get("id","?")
        ts  = fmt_t(anomaly.get("timestamp",""))
        tpl = anomaly.get("template","")
        tpl_s = (tpl[:46]+"…") if len(tpl)>46 else tpl
        scr = anomaly.get("score_final",0)
        sev = anomaly.get("severite","?")
        src = anomaly.get("source","?")
        col = SEV_COLOR.get(sev,"#fff")
        is_sel = (aid == st.session_state.selected_id)

        bg = "rgba(59,130,246,0.08)" if is_sel else "transparent"

        c1,c2,c3,c4,c5,c6,c7 = st.columns([0.5,0.7,2.5,0.8,1.0,0.8,0.85])
        c1.markdown(f'<div class="cid" style="background:{bg}">#{aid}</div>',unsafe_allow_html=True)
        c2.markdown(f'<div class="cts">{ts}</div>',unsafe_allow_html=True)
        c3.markdown(f'<div class="ctpl">{tpl_s}</div>',unsafe_allow_html=True)
        c4.markdown(f'<div class="csco" style="color:{col};font-family:\'Orbitron\',monospace;font-size:.72rem;">{scr:.3f}</div>',unsafe_allow_html=True)
        c5.markdown(badge(sev),unsafe_allow_html=True)
        c6.markdown(f'<div class="csrc">{src}</div>',unsafe_allow_html=True)

        btn_label = "▶ OPEN" if not is_sel else "▼ CLOSE"
        if c7.button(btn_label, key=f"b_{aid}", use_container_width=True):
            if st.session_state.selected_id == aid:
                st.session_state.selected_id = None
            else:
                st.session_state.selected_id = aid
            st.rerun()

        # Rapport inline sous la ligne
        if is_sel and anomaly.get("report"):
            r   = anomaly["report"]
            col_r = SEV_COLOR.get(sev,"#3b82f6")
            cause = r.get("cause_probable","Non disponible")
            t_inc = r.get("type_incident","Incident detecte")
            logs_s = r.get("logs_suspects",[])
            actions = r.get("actions",[])

            logs_html = "".join(
                f'<div class="rlog">{lg}</div>' for lg in logs_s[:4]
            ) if logs_s else '<div style="color:#2d4a6a;font-family:\'Share Tech Mono\',monospace;font-size:.68rem;">No suspicious logs captured</div>'

            acts_html = "".join(
                f'<div class="ract"><div class="rnum">{i+1:02d}</div><div>{a}</div></div>'
                for i,a in enumerate(actions)
            ) if actions else '<div style="color:#2d4a6a;font-size:.8rem;">No actions specified</div>'

            st.markdown(f"""
            <div class="rpanel">
              <div style="margin-bottom:10px;padding-bottom:10px;border-bottom:1px solid #1e3a5f;">
                <div class="rtitle">{t_inc}</div>
                <div class="rmeta">
                  {badge(r.get('severite',sev))}
                  &nbsp;·&nbsp; INCIDENT #{aid}
                  &nbsp;·&nbsp; {ts}
                  &nbsp;·&nbsp; {src.upper()}
                </div>
              </div>
              <div class="rlabel">Root Cause Analysis</div>
              <div class="rcause">{cause}</div>
              <div class="rlabel">Suspicious Entries</div>
              {logs_html}
              <div class="rlabel">Remediation Actions</div>
              {acts_html}
              <div class="rlabel">Detection Scores</div>
              <div class="scrow">
                <div class="scitem">AUTOENCODER<span style="color:#3b82f6">{anomaly.get('score_ae',0):.4f}</span></div>
                <div class="scitem">LSTM<span style="color:#8b5cf6">{anomaly.get('score_lstm',0):.4f}</span></div>
                <div class="scitem">FUSION<span style="color:{col_r};font-weight:700">{scr:.4f}</span></div>
                <div class="scitem">SEVERITY<span style="color:{col_r}">{sev.upper()}</span></div>
              </div>
            </div>""", unsafe_allow_html=True)
        elif is_sel and not anomaly.get("report"):
            st.markdown("""
            <div style="background:#0a0f1e;border:1px dashed #1e3a5f;border-radius:4px;
                        padding:20px;text-align:center;font-family:'Share Tech Mono',monospace;
                        font-size:.68rem;color:#1e3a5f;margin:4px 0 8px;">
              LLM REPORT NOT AVAILABLE FOR THIS ANOMALY
            </div>""", unsafe_allow_html=True)

    # ── PAGINATION ────────────────────────────────────────────────────
    p1, p2, p3, p4, p5 = st.columns([1, 1, 2, 1, 1])
    with p1:
        if st.button("FIRST", use_container_width=True, disabled=(page==0)):
            st.session_state.page = 0
            st.rerun()
    with p2:
        if st.button("PREV", use_container_width=True, disabled=(page==0)):
            st.session_state.page = max(0, page-1)
            st.rerun()
    with p3:
        st.markdown(f"""
        <div class="pgn">
          <span class="pgn-info">PAGE {page+1} / {total_pages}</span>
          &nbsp;·&nbsp;
          <span>{len(filtered)} results</span>
          &nbsp;·&nbsp;
          <span>Showing {start+1}–{min(end,len(filtered))}</span>
        </div>""", unsafe_allow_html=True)
    with p4:
        if st.button("NEXT", use_container_width=True, disabled=(page>=total_pages-1)):
            st.session_state.page = min(total_pages-1, page+1)
            st.rerun()
    with p5:
        if st.button("LAST", use_container_width=True, disabled=(page>=total_pages-1)):
            st.session_state.page = total_pages - 1
            st.rerun()

else:
    st.markdown(f"""
    <div style="background:#0a0f1e;border:1px dashed #1e3a5f;border-radius:4px;
                padding:50px;text-align:center;">
      <div style="font-family:'Orbitron',monospace;font-size:1rem;
                  color:#1e3a5f;letter-spacing:4px;margin-bottom:10px;">
        NO RESULTS FOUND
      </div>
      <div style="font-family:'Share Tech Mono',monospace;font-size:.68rem;color:#0d1a2a;">
        {'ADJUST FILTERS OR INJECT LOGS' if (st.session_state.sev_filter != "Toutes" or st.session_state.src_filter != "Tous" or st.session_state.search) else 'INJECT LOGS TO BEGIN MONITORING'}
      </div>
    </div>""", unsafe_allow_html=True)
