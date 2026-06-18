import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from streamlit_autorefresh import st_autorefresh
import math
import html as html_lib

st.set_page_config(
    page_title="LogLLM Insight — SOC Platform",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE = "http://backend:8000"
st_autorefresh(interval=5000, key="autorefresh")

# ════════════════════════════════════════════════════════════════════
#  LOGLLM INSIGHT — OBSERVABILITY DESIGN SYSTEM
#  Dark-first SOC platform UI · Inter + JetBrains Mono
#  Surfaces #0B0E14 → #11151D → #161B26 · Indigo brand · severity scale
# ════════════════════════════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root{
  --bg:#0B0E14;
  --surface:#11151D;
  --surface2:#161B26;
  --surface3:#0E121A;
  --terminal:#0A0D12;
  --border:#1E2433;
  --border2:#2A3245;
  --text:#E6EAF2;
  --text2:#8B93A7;
  --muted:#555E73;
  --indigo:#6366F1;
  --violet:#8B5CF6;
  --cyan:#22D3EE;
  --rose:#F43F5E;
  --orange:#F97316;
  --amber:#FBBF24;
  --emerald:#34D399;
  --font:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
  --mono:'JetBrains Mono',ui-monospace,'SF Mono',Menlo,Consolas,monospace;
}

*{box-sizing:border-box;}
html,body,[class*="css"],.stApp{
  background:var(--bg)!important;color:var(--text)!important;
  font-family:var(--font)!important;font-feature-settings:'cv11','ss01';
}
.stApp{
  background-image:
    radial-gradient(900px 380px at 70% -10%, rgba(99,102,241,.07), transparent 60%),
    radial-gradient(700px 380px at 0% 0%, rgba(34,211,238,.04), transparent 55%)!important;
  background-attachment:fixed!important;
}
#MainMenu,footer,header,[data-testid="stToolbar"]{visibility:hidden;}
/* Collapse the (invisible) autorefresh component slot — keep it running */
[data-testid="element-container"]:has(iframe[title*="st_autorefresh"]){
  height:0!important;min-height:0!important;margin:0!important;padding:0!important;}
[data-testid="element-container"] iframe[title*="st_autorefresh"]{
  height:0!important;min-height:0!important;}
.block-container{padding:1.1rem 1.6rem 4rem!important;max-width:1440px!important;}
[data-testid="stVerticalBlock"]{gap:.5rem;}
[data-testid="stHorizontalBlock"]{align-items:center;}
::-webkit-scrollbar{width:10px;height:10px;}
::-webkit-scrollbar-thumb{background:#232A3B;border-radius:6px;border:2px solid var(--bg);}
::-webkit-scrollbar-track{background:transparent;}

/* ─────────────── Topbar ─────────────── */
.topbar{display:flex;align-items:center;gap:16px;
  background:var(--surface);border:1px solid var(--border);border-radius:12px;
  padding:12px 18px;margin-bottom:10px;}
.brand{display:flex;align-items:center;gap:12px;}
.brand-mark{width:36px;height:36px;border-radius:9px;flex-shrink:0;
  background:linear-gradient(135deg,#6366F1,#8B5CF6 60%,#22D3EE 130%);
  display:flex;align-items:center;justify-content:center;color:#fff;
  box-shadow:0 0 0 1px rgba(99,102,241,.35), 0 4px 18px rgba(99,102,241,.35);}
.brand-mark svg{width:19px;height:19px;}
.brand-name{font-size:15px;font-weight:800;letter-spacing:-.01em;line-height:1.1;}
.brand-name span{color:var(--indigo);}
.brand-sub{font-size:10px;font-weight:600;color:var(--muted);
  text-transform:uppercase;letter-spacing:.14em;margin-top:2px;}
.top-right{margin-left:auto;display:flex;align-items:center;gap:10px;}
.status-chip{display:flex;align-items:center;gap:7px;padding:6px 12px;
  background:var(--surface3);border:1px solid var(--border);border-radius:8px;
  font-size:11px;font-weight:600;color:var(--text2);letter-spacing:.02em;}
.status-chip b{color:var(--text);font-weight:600;}
.dot{width:7px;height:7px;border-radius:50%;flex-shrink:0;}
.dot.ok{background:var(--emerald);box-shadow:0 0 8px rgba(52,211,153,.7);
  animation:pulse 2.4s ease-in-out infinite;}
.dot.err{background:var(--rose);box-shadow:0 0 8px rgba(244,63,94,.7);}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}
.clock{font-family:var(--mono);font-size:13px;font-weight:500;color:var(--text2);
  padding:6px 12px;background:var(--surface3);border:1px solid var(--border);
  border-radius:8px;font-variant-numeric:tabular-nums;}

/* ─────────────── KPI cards ─────────────── */
.kgrid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:2px 0 8px;}
@media(max-width:1100px){.kgrid{grid-template-columns:repeat(2,1fr);}}
.kpi{position:relative;background:var(--surface);border:1px solid var(--border);
  border-radius:12px;padding:14px 16px 13px;overflow:hidden;
  transition:border-color .2s ease, transform .2s ease;}
.kpi:hover{border-color:var(--border2);transform:translateY(-1px);}
.kpi::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;}
.kpi.a-indigo::before{background:linear-gradient(90deg,#6366F1,transparent 70%);}
.kpi.a-cyan::before{background:linear-gradient(90deg,#22D3EE,transparent 70%);}
.kpi.a-rose::before{background:linear-gradient(90deg,#F43F5E,transparent 70%);}
.kpi.a-orange::before{background:linear-gradient(90deg,#F97316,transparent 70%);}
.kpi.a-violet::before{background:linear-gradient(90deg,#8B5CF6,transparent 70%);}
.kpi-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;}
.klabel{font-size:10px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.1em;}
.kicon{color:var(--muted);display:flex;}
.kicon svg{width:14px;height:14px;}
.kval{font-size:26px;font-weight:800;letter-spacing:-.02em;line-height:1;
  font-variant-numeric:tabular-nums;}
.ksub{font-size:11px;font-weight:500;color:var(--muted);margin-top:6px;}
.ksub em{font-style:normal;color:var(--text2);}

/* ─────────────── Panels & charts ─────────────── */
[data-testid="stPlotlyChart"]{background:var(--surface);
  border:1px solid var(--border);border-radius:12px;padding:6px 4px 0;}
[data-testid="StyledFullScreenButton"],button[title="View fullscreen"]{display:none;}

/* ─────────────── Section row ─────────────── */
.sec{display:flex;align-items:baseline;gap:10px;margin:14px 2px 6px;}
.sec-title{font-size:13px;font-weight:700;letter-spacing:-.01em;}
.sec-meta{font-size:11px;font-weight:500;color:var(--muted);
  font-variant-numeric:tabular-nums;}
.sec-line{flex:1;height:1px;background:var(--border);}

/* ─────────────── Event stream rows ─────────────── */
.erow{display:flex;align-items:center;gap:14px;
  background:var(--surface);border:1px solid var(--border);border-radius:10px;
  border-left-width:3px;padding:10px 16px 10px 14px;min-height:58px;
  transition:border-color .15s ease, background .15s ease;}
.erow:hover{background:var(--surface2);border-color:var(--border2);}
.erow.sev-critique{border-left-color:var(--rose);}
.erow.sev-haute{border-left-color:var(--orange);}
.erow.sev-moyenne{border-left-color:var(--amber);}
.erow.sev-basse{border-left-color:var(--emerald);}
.erow-main{flex:1;min-width:0;}
.erow-meta{display:flex;align-items:center;gap:10px;margin-bottom:4px;}
.etag{font-size:9.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
  padding:2px 8px;border-radius:4px;}
.etag.critique{background:rgba(244,63,94,.13);color:#FB7185;}
.etag.haute{background:rgba(249,115,22,.13);color:#FB923C;}
.etag.moyenne{background:rgba(251,191,36,.13);color:#FCD34D;}
.etag.basse{background:rgba(52,211,153,.13);color:#6EE7B7;}
.emeta{font-family:var(--mono);font-size:10.5px;color:var(--muted);
  font-variant-numeric:tabular-nums;}
.emeta b{color:var(--text2);font-weight:500;}
/* Stage-2 XGBoost attack-type chip */
.atag{font-family:var(--mono);font-size:9.5px;font-weight:700;letter-spacing:.04em;
  padding:2px 8px;border-radius:4px;display:inline-flex;align-items:center;gap:5px;
  background:rgba(99,102,241,.12);color:#A5B4FC;border:1px solid rgba(99,102,241,.3);}
.atag.unknown{background:rgba(85,94,115,.15);color:var(--text2);
  border-color:var(--border2);}
.atag .conf{color:var(--muted);font-weight:600;}
/* Classification block inside the incident report */
.clf-row{display:flex;align-items:center;gap:10px;margin-bottom:10px;}
.clf-pred{font-family:var(--mono);font-size:14px;font-weight:700;color:#A5B4FC;}
.clf-conf{font-family:var(--mono);font-size:11px;color:var(--text2);}
.clf-bar{margin:6px 0;}
.clf-bar .b-top{display:flex;justify-content:space-between;font-family:var(--mono);
  font-size:11px;color:var(--text2);margin-bottom:3px;}
.clf-bar .b-top b{color:var(--text);font-weight:600;}
.clf-track{height:6px;border-radius:4px;background:var(--surface3);overflow:hidden;}
.clf-fill{height:100%;border-radius:4px;
  background:linear-gradient(90deg,#6366F1,#8B5CF6);}
/* RAG knowledge-base grounding cards */
.rag-card{background:var(--surface3);border:1px solid var(--border);
  border-left:2px solid var(--cyan);border-radius:8px;padding:10px 13px;margin-bottom:8px;}
.rag-top{display:flex;align-items:center;gap:8px;margin-bottom:5px;}
.rag-title{font-size:12.5px;font-weight:700;color:#D5DBEA;}
.rag-score{margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--cyan);
  background:rgba(34,211,238,.1);border:1px solid rgba(34,211,238,.25);
  padding:1px 7px;border-radius:4px;}
.rag-sev{font-family:var(--mono);font-size:9px;font-weight:700;letter-spacing:.06em;
  text-transform:uppercase;padding:1px 6px;border-radius:4px;}
.rag-ind{font-size:11.5px;line-height:1.5;color:var(--text2);margin:2px 0 6px;}
.rag-ind b{color:var(--text2);font-weight:600;}
.rag-rem{font-size:11px;line-height:1.55;color:#A8B0C4;}
.rag-rem .step{display:flex;gap:7px;margin-bottom:2px;}
.rag-rem .dot2{color:var(--cyan);flex-shrink:0;}
.etpl{font-family:var(--mono);font-size:12px;color:#C9D1E3;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.escore{font-family:var(--mono);font-size:16px;font-weight:700;flex-shrink:0;
  font-variant-numeric:tabular-nums;text-align:right;}
.escore small{display:block;font-size:9px;font-weight:600;color:var(--muted);
  text-transform:uppercase;letter-spacing:.1em;margin-top:1px;}

/* ─────────────── Incident report ─────────────── */
.incident{background:var(--surface);border:1px solid var(--border);
  border-radius:12px;padding:0;margin:0 0 6px;overflow:hidden;
  animation:slideIn .3s cubic-bezier(.21,1.02,.73,1);}
@keyframes slideIn{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}
.inc-head{display:flex;align-items:center;gap:14px;padding:16px 20px;
  background:var(--surface2);border-bottom:1px solid var(--border);}
.inc-sev{width:42px;height:42px;border-radius:10px;display:flex;flex-shrink:0;
  align-items:center;justify-content:center;}
.inc-sev svg{width:20px;height:20px;}
.inc-title{font-size:15px;font-weight:700;letter-spacing:-.01em;}
.inc-meta{display:flex;gap:8px;margin-top:5px;flex-wrap:wrap;}
.mchip{font-family:var(--mono);font-size:10px;color:var(--text2);
  background:var(--surface3);border:1px solid var(--border);
  padding:2px 8px;border-radius:5px;font-variant-numeric:tabular-nums;}
.inc-body{padding:16px 20px 18px;}
.inc-sec{font-size:10px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.12em;margin:14px 0 8px;}
.inc-sec:first-child{margin-top:0;}
.inc-cause{font-size:13.5px;line-height:1.65;color:#C9D1E3;margin:0;}
.term{background:var(--terminal);border:1px solid var(--border);
  border-radius:8px;padding:10px 0;}
.term-line{font-family:var(--mono);font-size:11px;line-height:1.6;
  padding:2px 14px 2px 12px;color:#C9D1E3;word-break:break-all;
  border-left:2px solid var(--rose);margin:0 0 2px;}
.term-line:last-child{margin-bottom:0;}
.action{display:flex;align-items:flex-start;gap:11px;margin-bottom:9px;}
.action-num{width:21px;height:21px;border-radius:6px;flex-shrink:0;margin-top:1px;
  background:rgba(99,102,241,.14);border:1px solid rgba(99,102,241,.3);
  color:#A5B4FC;display:flex;align-items:center;justify-content:center;
  font-family:var(--mono);font-size:10px;font-weight:700;}
.action-txt{font-size:13px;line-height:1.55;color:#C9D1E3;}
.score-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;}
.score-cell{background:var(--surface3);border:1px solid var(--border);
  border-radius:8px;padding:10px 12px;}
.score-cell .lbl{font-size:9px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.1em;}
.score-cell .val{font-family:var(--mono);font-size:16px;font-weight:700;
  margin-top:4px;font-variant-numeric:tabular-nums;}

/* ─────────────── Empty states ─────────────── */
.empty{background:var(--surface);border:1px dashed var(--border2);
  border-radius:12px;padding:42px 24px;text-align:center;}
.empty-icon{color:var(--muted);margin-bottom:10px;display:flex;justify-content:center;}
.empty-icon svg{width:30px;height:30px;}
.empty-title{font-size:14px;font-weight:700;color:var(--text2);}
.empty-sub{font-size:12px;color:var(--muted);margin-top:4px;}

/* ─────────────── Pagination ─────────────── */
.pgn{display:flex;align-items:center;justify-content:center;gap:8px;
  font-family:var(--mono);font-size:11px;color:var(--muted);
  font-variant-numeric:tabular-nums;}
.pgn b{color:var(--text2);font-weight:600;}

/* ─────────────── Sidebar ─────────────── */
[data-testid="stSidebar"]{background:#0D1018!important;
  border-right:1px solid var(--border)!important;}
[data-testid="stSidebar"]>div{background:transparent!important;}
.sb-brand{display:flex;align-items:center;gap:11px;padding:12px 2px 16px;
  border-bottom:1px solid var(--border);margin-bottom:6px;}
.sb-mark{width:34px;height:34px;border-radius:8px;flex-shrink:0;
  background:linear-gradient(135deg,#6366F1,#8B5CF6 60%,#22D3EE 130%);
  display:flex;align-items:center;justify-content:center;color:#fff;
  box-shadow:0 0 0 1px rgba(99,102,241,.35), 0 4px 14px rgba(99,102,241,.3);}
.sb-mark svg{width:17px;height:17px;}
.sb-name{font-size:14px;font-weight:800;letter-spacing:-.01em;}
.sb-name span{color:var(--indigo);}
.sb-sub{font-size:9.5px;font-weight:600;color:var(--muted);
  text-transform:uppercase;letter-spacing:.13em;margin-top:1px;}
.sb-hdr{font-size:10px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.12em;margin:16px 2px 7px;}
.tele{background:var(--surface);border:1px solid var(--border);border-radius:10px;}
.tele-row{display:flex;align-items:center;justify-content:space-between;
  padding:9px 13px;}
.tele-row+.tele-row{border-top:1px solid var(--border);}
.tele-k{font-size:11.5px;font-weight:500;color:var(--text2);}
.tele-v{font-family:var(--mono);font-size:11.5px;font-weight:600;color:var(--text);
  font-variant-numeric:tabular-nums;}
.sb-foot{margin-top:22px;padding-top:12px;border-top:1px solid var(--border);
  font-size:10px;line-height:1.7;color:var(--muted);text-align:center;}
.sb-foot b{color:var(--text2);font-weight:600;}

/* ─────────────── Controls ─────────────── */
.stButton>button{
  min-height:38px;border-radius:8px;
  background:var(--surface2);border:1px solid var(--border);
  color:var(--text2);font-family:var(--font);font-size:12.5px;font-weight:600;
  transition:all .15s ease;box-shadow:none;}
.stButton>button:hover{border-color:var(--indigo);color:var(--text);
  background:var(--surface2);}
.stButton>button:active{transform:scale(.97);}
.stButton>button:focus-visible{outline:2px solid var(--indigo);outline-offset:2px;}
.stButton>button:disabled{opacity:.35;}
[data-testid="baseButton-primary"]{
  background:linear-gradient(135deg,#6366F1,#7C3AED)!important;
  border:none!important;color:#fff!important;
  box-shadow:0 4px 16px rgba(99,102,241,.35)!important;}
[data-testid="baseButton-primary"]:hover{filter:brightness(1.1);}

/* Filter chips (st.radio) */
[data-testid="stRadio"] [role="radiogroup"]{display:flex;gap:6px;flex-wrap:wrap;}
[data-testid="stRadio"] label[data-baseweb="radio"]{
  background:var(--surface);border:1px solid var(--border);border-radius:8px;
  padding:7px 13px;margin:0!important;cursor:pointer;
  transition:all .15s ease;}
[data-testid="stRadio"] label[data-baseweb="radio"]:hover{border-color:var(--border2);}
[data-testid="stRadio"] label[data-baseweb="radio"]>div:first-of-type{display:none;}
[data-testid="stRadio"] label[data-baseweb="radio"] p{
  font-size:11.5px!important;font-weight:600;color:var(--text2);margin:0;}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked){
  background:rgba(99,102,241,.12);border-color:var(--indigo);}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p{
  color:var(--text);}

/* Selects */
[data-baseweb="select"]>div{
  background:var(--surface)!important;border:1px solid var(--border)!important;
  border-radius:8px!important;font-family:var(--font)!important;
  font-size:12.5px!important;min-height:38px;transition:border-color .15s;}
[data-baseweb="select"]>div:hover{border-color:var(--border2)!important;}
[data-baseweb="select"] *{color:var(--text)!important;}
[data-baseweb="popover"] [data-baseweb="menu"]{
  background:var(--surface2)!important;border:1px solid var(--border2)!important;
  border-radius:10px!important;box-shadow:0 12px 40px rgba(0,0,0,.5)!important;}
[data-baseweb="popover"] li{font-family:var(--font)!important;
  font-size:12.5px!important;color:var(--text2)!important;}
[data-baseweb="popover"] li:hover,
[data-baseweb="popover"] li[aria-selected="true"]{
  background:rgba(99,102,241,.15)!important;color:var(--text)!important;}

/* Search input */
[data-testid="stTextInput"] [data-baseweb="input"]{
  background:var(--surface)!important;border:1px solid var(--border)!important;
  border-radius:8px!important;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='13' height='13' viewBox='0 0 24 24' fill='none' stroke='%23555E73' stroke-width='2.5' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cpath d='m20 20-3.5-3.5'/%3E%3C/svg%3E")!important;
  background-repeat:no-repeat!important;background-position:11px center!important;
  transition:border-color .15s;}
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within{
  border-color:var(--indigo)!important;}
[data-testid="stTextInput"] input{
  padding-left:33px!important;font-family:var(--font)!important;
  font-size:12.5px!important;color:var(--text)!important;min-height:38px;}
[data-testid="stTextInput"] input::placeholder{color:var(--muted)!important;}

/* Textarea */
[data-baseweb="textarea"]{background:var(--surface)!important;
  border:1px solid var(--border)!important;border-radius:8px!important;}
[data-baseweb="textarea"]:focus-within{border-color:var(--indigo)!important;}
[data-baseweb="textarea"] textarea{
  font-family:var(--mono)!important;font-size:11px!important;
  color:#C9D1E3!important;}

/* Alerts / toasts */
[data-testid="stAlert"]{border-radius:10px;background:var(--surface2);
  border:1px solid var(--border2);}
[data-testid="stToast"]{background:var(--surface2)!important;
  border:1px solid var(--border2)!important;border-radius:10px!important;
  box-shadow:0 12px 40px rgba(0,0,0,.5)!important;
  font-family:var(--font)!important;color:var(--text)!important;}
</style>
""", unsafe_allow_html=True)

# ── Icon set (stroke SVG, currentColor) ──────────────────────────────
def icon(name: str) -> str:
    paths = {
        "logo":   '<path d="M4 17V7M9 17V4M14 17v-6M19 17V9"/><path d="M2 21h20"/>',
        "doc":    '<path d="M14 2H7a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7z"/><path d="M14 2v5h5"/><path d="M9 13h6M9 17h4"/>',
        "warn":   '<path d="M10.3 3.9 1.9 18a2 2 0 0 0 1.7 3h16.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
        "flame":  '<path d="M12 2c1.5 3-1 4.5-1 7a3.5 3.5 0 0 0 7 .5c1.2 1.6 2 3.6 2 5.5a8 8 0 1 1-16 0c0-4.5 4-6 5-10 .8 1 1.6 2 3 2.5C12.7 5.6 11.5 3.8 12 2z"/>',
        "bolt":   '<path d="M13 2 4 14h6l-1 8 9-12h-6l1-8z"/>',
        "gauge":  '<path d="M12 14l4-4"/><path d="M3.3 17a9 9 0 1 1 17.4 0"/>',
        "pulse":  '<path d="M2 12h4l3-7 5 14 3-7h5"/>',
        "shield": '<path d="M12 22s8-3.6 8-10V5.2L12 2 4 5.2V12c0 6.4 8 10 8 10z"/><path d="m9 11.5 2.2 2.2L15.5 9"/>',
        "inbox":  '<path d="M4 4h16v12l-3 4H7l-3-4z"/><path d="M4 16h5l1.5 2h3L15 16h5"/>',
    }
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">{paths[name]}</svg>')

# ── SESSION STATE ────────────────────────────────────────────────────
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
SEV_COLOR = {"Critique": "#F43F5E", "Haute": "#F97316",
             "Moyenne": "#FBBF24", "Basse": "#34D399"}
SEV_BG = {"Critique": "rgba(244,63,94,.13)", "Haute": "rgba(249,115,22,.13)",
          "Moyenne": "rgba(251,191,36,.13)", "Basse": "rgba(52,211,153,.13)"}
SEV_ICON = {"Critique": "flame", "Haute": "bolt",
            "Moyenne": "warn", "Basse": "shield"}
FONT = "'Inter', 'Segoe UI', sans-serif"
MONO = "'JetBrains Mono', Menlo, monospace"
PLOTLY_CFG = {"displayModeBar": False}

# ── API ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=4)
def get_health():
    try: return requests.get(f"{API_BASE}/health", timeout=3).json()
    except: return {"status": "error", "models_loaded": False, "theta": 0, "vocab_size": 0}

@st.cache_data(ttl=4)
def get_stats():
    try: return requests.get(f"{API_BASE}/stats", timeout=3).json()
    except: return {"total_logs": 0, "total_anomalies": 0, "anomalies_stored": 0}

@st.cache_data(ttl=4)
def get_all_anomalies():
    try: return requests.get(f"{API_BASE}/anomalies?limit=200", timeout=5).json()
    except: return []

@st.cache_data(ttl=4)
def get_timeline():
    try: return requests.get(f"{API_BASE}/timeline", timeout=3).json()
    except: return []

def inject(line):
    try: return requests.post(f"{API_BASE}/test/inject", params={"line": line}, timeout=5).json()
    except Exception as e: return {"error": str(e)}

def fmt_t(ts):
    try: return datetime.fromisoformat(ts).strftime("%H:%M:%S")
    except: return str(ts)[:8]

def esc(s):
    return html_lib.escape(str(s))

h = get_health()
s = get_stats()
ok = h.get("status") == "ok"
ml = h.get("models_loaded", False)

# ── SIDEBAR — telemetry & injection ─────────────────────────────────
with st.sidebar:
    st.markdown(f"""
    <div class="sb-brand">
      <div class="sb-mark">{icon("logo")}</div>
      <div>
        <div class="sb-name">Log<span>LLM</span> Insight</div>
        <div class="sb-sub">SOC Platform</div>
      </div>
    </div>""", unsafe_allow_html=True)

    theta_val = h.get("theta", 0) or 0
    st.markdown('<div class="sb-hdr">Engine Telemetry</div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="tele">
      <div class="tele-row"><span class="tele-k">Logs processed</span>
        <span class="tele-v">{s.get('total_logs', 0):,}</span></div>
      <div class="tele-row"><span class="tele-k">Anomalies detected</span>
        <span class="tele-v" style="color:var(--rose)">{s.get('total_anomalies', 0)}</span></div>
      <div class="tele-row"><span class="tele-k">Buffer (max 500)</span>
        <span class="tele-v">{s.get('anomalies_stored', 0)}</span></div>
      <div class="tele-row"><span class="tele-k">AE threshold θ</span>
        <span class="tele-v" style="color:var(--cyan)">{float(theta_val):.4f}</span></div>
      <div class="tele-row"><span class="tele-k">Template vocab</span>
        <span class="tele-v">{h.get('vocab_size', 0)}</span></div>
    </div>""", unsafe_allow_html=True)

    st.markdown('<div class="sb-hdr">Log Injection</div>', unsafe_allow_html=True)
    presets = {
        "HDFS Error":      "blk_-1608999687919862906 81109 203615 148 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906",
        "SSH Brute-Force": "Jan 10 08:32:11 server sshd[1234]: Failed password for root from 192.168.1.5 port 22 ssh2",
        "Port Scan (UFW)": "Jan 10 09:00:01 server kernel: UFW BLOCK IN=eth0 SRC=10.0.0.5 DPT=22",
        "Custom":          "",
    }
    preset = st.selectbox("Preset", list(presets.keys()), label_visibility="collapsed")
    log_input = st.text_area("Log", value=presets[preset], height=70,
                             label_visibility="collapsed")
    if st.button("Inject log entry", use_container_width=True, type="primary"):
        if log_input.strip():
            result = inject(log_input.strip())
            if "error" in result:
                try: st.toast(f"Injection failed — {result['error']}", icon="🛑")
                except Exception: st.error(f"Injection failed — {result['error']}")
            else:
                try: st.toast(f"Log injected — {result.get('anomalies', '?')} anomalies in buffer", icon="⚡")
                except Exception: st.success(f"Injected — anomalies: {result.get('anomalies', '?')}")
            st.cache_data.clear()
        else:
            try: st.toast("Nothing to inject", icon="💬")
            except Exception: st.warning("Empty")

    st.markdown("""
    <div class="sb-foot">
      <b>Stage 1</b> · Autoencoder + LSTM detection<br>
      <b>Stage 2</b> · XGBoost attack classifier<br>
      <b>Stage 3</b> · Ollama llama3 + RAG-FAISS<br>
      <b>Parsing</b> · Drain3 templates<br><br>
      PFE Master Informatique · 2024–2025
    </div>""", unsafe_allow_html=True)

# ── TOPBAR ───────────────────────────────────────────────────────────
now = datetime.now()
st.markdown(f"""
<div class="topbar" role="banner">
  <div class="brand">
    <div class="brand-mark">{icon("logo")}</div>
    <div>
      <div class="brand-name">Log<span>LLM</span> Insight</div>
      <div class="brand-sub">Security Operations · Live Monitoring</div>
    </div>
  </div>
  <div class="top-right">
    <div class="status-chip" title="FastAPI backend">
      <span class="dot {'ok' if ok else 'err'}"></span>API <b>{'Online' if ok else 'Offline'}</b>
    </div>
    <div class="status-chip" title="Autoencoder + LSTM">
      <span class="dot {'ok' if ml else 'err'}"></span>Models <b>{'Loaded' if ml else 'Error'}</b>
    </div>
    <div class="clock">{now.strftime('%H:%M:%S')} <span style="color:var(--muted)">UTC{now.strftime('%z') or ''}</span></div>
  </div>
</div>""", unsafe_allow_html=True)

all_anomalies = get_all_anomalies()
timeline      = get_timeline()
stats         = get_stats()

critiques = sum(1 for a in all_anomalies if a.get("severite") == "Critique")
hautes    = sum(1 for a in all_anomalies if a.get("severite") == "Haute")
total_logs = stats.get("total_logs", 0)
total_anom = stats.get("total_anomalies", 0)
rate = (total_anom / total_logs * 100) if total_logs else 0.0

# ── KPI ROW ──────────────────────────────────────────────────────────
# NB: HTML must stay free of blank lines / 4-space-indented lines —
# Markdown would otherwise close the raw-HTML block and render the rest
# as an indented code block. We compose flat, single-line fragments.
def kpi(accent, ic, label, value, sub, vcolor="var(--text)"):
    return (f'<div class="kpi {accent}">'
            f'<div class="kpi-head"><span class="klabel">{label}</span>'
            f'<span class="kicon">{icon(ic)}</span></div>'
            f'<div class="kval" style="color:{vcolor}">{value}</div>'
            f'<div class="ksub">{sub}</div></div>')

kpis = "".join([
    kpi("a-indigo", "doc",   "Logs ingested",  f"{total_logs:,}", "since startup"),
    kpi("a-violet", "warn",  "Anomalies",      total_anom,        "all severity levels"),
    kpi("a-cyan",   "gauge", "Detection rate", f"{rate:.1f}%",    "anomalies / logs", "var(--cyan)"),
    kpi("a-rose",   "flame", "Critical",       critiques,         "immediate action",
        "var(--rose)" if critiques else "var(--text)"),
    kpi("a-orange", "bolt",  "High severity",  hautes,            "under investigation",
        "var(--orange)" if hautes else "var(--text)"),
])
st.markdown(f'<div class="kgrid">{kpis}</div>', unsafe_allow_html=True)

# ── CHARTS ───────────────────────────────────────────────────────────
GRID = "rgba(255,255,255,.045)"
AXIS = "#555E73"

cl, cr = st.columns([2.4, 1])

with cl:
    if timeline:
        df = pd.DataFrame(timeline)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp")
        fig = go.Figure()
        # base trend — indigo area under all scores
        fig.add_trace(go.Scatter(
            x=df["timestamp"], y=df["score"], mode="lines", showlegend=False,
            line=dict(color="rgba(99,102,241,.5)", width=1.5, shape="spline"),
            fill="tozeroy", fillcolor="rgba(99,102,241,.06)",
            hoverinfo="skip",
        ))
        fig.add_hline(y=1.0, line_dash="dot", line_color="rgba(244,63,94,.45)",
                      line_width=1, annotation_text="alert threshold",
                      annotation_position="top left",
                      annotation_font=dict(color="#F43F5E", size=10, family=MONO))
        if "severite" in df.columns:
            for sev, color in SEV_COLOR.items():
                sub = df[df["severite"] == sev]
                if not sub.empty:
                    fig.add_trace(go.Scatter(
                        x=sub["timestamp"], y=sub["score"],
                        mode="markers", name=sev,
                        marker=dict(color=color, size=8,
                                    line=dict(color="#11151D", width=1.5)),
                    ))
        fig.update_layout(
            title=dict(text="ANOMALY SCORE · TIMELINE",
                       font=dict(size=10, color="#8B93A7", family=MONO),
                       x=0.02, y=0.96),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=270,
            font=dict(color=AXIS, family=FONT, size=10),
            xaxis=dict(gridcolor=GRID, color=AXIS, title="", zeroline=False,
                       tickfont=dict(family=MONO, size=9)),
            yaxis=dict(gridcolor=GRID, color=AXIS, title="", zeroline=False,
                       tickfont=dict(family=MONO, size=9)),
            legend=dict(orientation="h", yanchor="bottom", y=1.04, x=1, xanchor="right",
                        bgcolor="rgba(0,0,0,0)", font=dict(size=10, color="#8B93A7")),
            hoverlabel=dict(bgcolor="#161B26", bordercolor="#2A3245",
                            font=dict(family=MONO, size=11, color="#E6EAF2")),
            margin=dict(l=10, r=14, t=34, b=10),
        )
        st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CFG)
    else:
        st.markdown(f"""
        <div class="empty" style="min-height:270px;display:flex;flex-direction:column;justify-content:center;">
          <div class="empty-icon">{icon("pulse")}</div>
          <div class="empty-title">No activity recorded</div>
          <div class="empty-sub">Anomaly scores will stream here in real time.</div>
        </div>""", unsafe_allow_html=True)

with cr:
    if all_anomalies:
        sev_order = ["Critique", "Haute", "Moyenne", "Basse"]
        sev_c = {k: 0 for k in sev_order}
        for a in all_anomalies:
            sv = a.get("severite", "?")
            if sv in sev_c: sev_c[sv] += 1
        labels = [k for k in sev_order if sev_c[k] > 0]
        values = [sev_c[k] for k in labels]
        fig2 = go.Figure(data=[go.Pie(
            labels=labels, values=values,
            hole=0.76, textinfo="none", sort=False, direction="clockwise",
            marker=dict(colors=[SEV_COLOR[k] for k in labels],
                        line=dict(color="#11151D", width=3)),
        )])
        fig2.update_layout(
            title=dict(text="SEVERITY · BREAKDOWN",
                       font=dict(size=10, color="#8B93A7", family=MONO),
                       x=0.04, y=0.96),
            paper_bgcolor="rgba(0,0,0,0)", height=270,
            font=dict(color=AXIS, family=FONT, size=10),
            legend=dict(orientation="h", yanchor="top", y=-0.02, x=0.5, xanchor="center",
                        bgcolor="rgba(0,0,0,0)", font=dict(size=10, color="#8B93A7")),
            hoverlabel=dict(bgcolor="#161B26", bordercolor="#2A3245",
                            font=dict(family=MONO, size=11, color="#E6EAF2")),
            annotations=[dict(
                text=(f"<span style='font-size:26px;font-weight:800;color:#E6EAF2'>"
                      f"{len(all_anomalies)}</span><br>"
                      f"<span style='font-size:9px;color:#555E73;letter-spacing:2px'>EVENTS</span>"),
                showarrow=False, font=dict(family=FONT))],
            margin=dict(l=10, r=10, t=34, b=10),
        )
        st.plotly_chart(fig2, use_container_width=True, config=PLOTLY_CFG)
    else:
        st.markdown(f"""
        <div class="empty" style="min-height:270px;display:flex;flex-direction:column;justify-content:center;">
          <div class="empty-icon">{icon("shield")}</div>
          <div class="empty-title">All clear</div>
          <div class="empty-sub">No anomalies in buffer.</div>
        </div>""", unsafe_allow_html=True)

# ── EVENT STREAM — toolbar ───────────────────────────────────────────
st.markdown("""
<div class="sec">
  <span class="sec-title">Event Stream</span>
  <span class="sec-meta">AE + LSTM fused detections · auto-refresh 5s</span>
  <span class="sec-line"></span>
</div>""", unsafe_allow_html=True)

t1, t2, t3 = st.columns([3.2, 1.1, 1.4])
with t1:
    SEVERITIES = ["Toutes", "Critique", "Haute", "Moyenne", "Basse"]
    new_sev = st.radio("Severity", SEVERITIES,
                       index=SEVERITIES.index(st.session_state.sev_filter),
                       horizontal=True, label_visibility="collapsed")
    if new_sev != st.session_state.sev_filter:
        st.session_state.sev_filter = new_sev
        st.session_state.page = 0
        st.session_state.selected_id = None
with t2:
    SOURCES = ["Tous", "auth.log", "syslog", "ufw.log", "access.log", "test"]
    new_src = st.selectbox("Source", SOURCES,
                           index=SOURCES.index(st.session_state.src_filter
                                               if st.session_state.src_filter in SOURCES
                                               else "Tous"),
                           label_visibility="collapsed")
    if new_src != st.session_state.src_filter:
        st.session_state.src_filter = new_src
        st.session_state.page = 0
        st.session_state.selected_id = None
with t3:
    new_search = st.text_input("Search", value=st.session_state.search,
                               placeholder="Filter by pattern…",
                               label_visibility="collapsed")
    if new_search != st.session_state.search:
        st.session_state.search = new_search
        st.session_state.page = 0
        st.session_state.selected_id = None

# Apply filters
filtered = all_anomalies
if st.session_state.sev_filter != "Toutes":
    filtered = [a for a in filtered if a.get("severite") == st.session_state.sev_filter]
if st.session_state.src_filter != "Tous":
    filtered = [a for a in filtered if a.get("source", "") == st.session_state.src_filter]
if st.session_state.search:
    kw = st.session_state.search.lower()
    filtered = [a for a in filtered if kw in a.get("template", "").lower()]

# ── EVENT STREAM — rows ──────────────────────────────────────────────
if filtered:
    total_pages = max(1, math.ceil(len(filtered) / ROWS_PER_PAGE))
    page = min(st.session_state.page, total_pages - 1)
    start = page * ROWS_PER_PAGE
    end   = start + ROWS_PER_PAGE
    page_data = filtered[start:end]

    for anomaly in page_data:
        aid = anomaly.get("id", "?")
        ts  = fmt_t(anomaly.get("timestamp", ""))
        tpl = anomaly.get("template", "")
        scr = anomaly.get("score_final", 0)
        sev = anomaly.get("severite", "?")
        src = anomaly.get("source", "?")
        col = SEV_COLOR.get(sev, "#6366F1")
        sev_cls = sev.lower() if sev in SEV_COLOR else "basse"
        is_sel = (aid == st.session_state.selected_id)
        atk = anomaly.get("attack_type")
        atk_conf = anomaly.get("attack_confidence")
        atk_html = ""
        if atk:
            a_cls = "unknown" if atk == "Unknown" else ""
            conf_txt = (f'<span class="conf">{float(atk_conf) * 100:.0f}%</span>'
                        if atk_conf is not None else "")
            atk_html = f'<span class="atag {a_cls}" title="XGBoost classification">{esc(atk)} {conf_txt}</span>'

        c_row, c_btn = st.columns([9.1, 0.9])
        with c_row:
            st.markdown(f"""
            <div class="erow sev-{sev_cls}" aria-label="Event {aid}, severity {sev}">
              <div class="erow-main">
                <div class="erow-meta">
                  <span class="etag {sev_cls}">{sev}</span>
                  {atk_html}
                  <span class="emeta">EVT-<b>{aid:0>4}</b></span>
                  <span class="emeta">{ts}</span>
                  <span class="emeta">src: <b>{esc(src)}</b></span>
                </div>
                <div class="etpl">{esc(tpl)}</div>
              </div>
              <div class="escore" style="color:{col}">{scr:.3f}<small>score</small></div>
            </div>""", unsafe_allow_html=True)
        with c_btn:
            if st.button("Close" if is_sel else "Inspect",
                         key=f"b_{aid}", use_container_width=True):
                st.session_state.selected_id = None if is_sel else aid
                st.rerun()

        # ── Incident report ───────────────────────────────────────────
        if is_sel and anomaly.get("report"):
            r       = anomaly["report"]
            t_inc   = r.get("type_incident", "Incident detected")
            cause   = r.get("cause_probable", "Not available")
            logs_s  = r.get("logs_suspects", [])
            actions = r.get("actions", [])

            # Stage 2 — XGBoost classification block (top-3 probability bars)
            clf_html = ""
            top3 = anomaly.get("attack_top3") or []
            if atk:
                a_cls = "unknown" if atk == "Unknown" else ""
                conf_disp = f"{float(atk_conf) * 100:.1f}%" if atk_conf is not None else "n/a"
                bars = ""
                for entry in top3[:3]:
                    try:
                        name, p = entry[0], float(entry[1])
                    except Exception:
                        continue
                    bars += (f'<div class="clf-bar"><div class="b-top">'
                             f'<b>{esc(name)}</b><span>{p * 100:.1f}%</span></div>'
                             f'<div class="clf-track"><div class="clf-fill" '
                             f'style="width:{max(2, p * 100):.0f}%"></div></div></div>')
                clf_html = (
                    '<div class="inc-sec">Stage 2 — Attack Classification (XGBoost)</div>'
                    f'<div class="clf-row"><span class="atag {a_cls}">{esc(atk)}</span>'
                    f'<span class="clf-conf">confidence <b style="color:var(--text)">{conf_disp}</b></span></div>'
                    f'{bars}'
                )

            # Stage 3 — RAG knowledge-base grounding
            rag_html = ""
            rag_ctx = anomaly.get("rag_context") or []
            if rag_ctx:
                cards = ""
                for e in rag_ctx[:3]:
                    sev_h = e.get("severity_hint", "")
                    sc = e.get("_score")
                    sc_html = (f'<span class="rag-score">match {float(sc):.2f}</span>'
                               if sc is not None else "")
                    sev_html = (f'<span class="rag-sev" style="background:{SEV_BG.get(sev_h,"rgba(99,102,241,.13)")};'
                                f'color:{SEV_COLOR.get(sev_h,"var(--text2)")}">{esc(sev_h)}</span>'
                                if sev_h else "")
                    rem = e.get("remediation") or []
                    rem_html = "".join(
                        f'<div class="step"><span class="dot2">▸</span><span>{esc(s)}</span></div>'
                        for s in (rem if isinstance(rem, list) else [str(rem)])
                    )
                    cards += (
                        '<div class="rag-card">'
                        f'<div class="rag-top"><span class="rag-title">{esc(e.get("title","?"))}</span>'
                        f'{sev_html}{sc_html}</div>'
                        f'<div class="rag-ind"><b>Indicators:</b> {esc(e.get("indicators",""))}</div>'
                        f'<div class="rag-rem">{rem_html}</div>'
                        '</div>'
                    )
                rag_html = (
                    '<div class="inc-sec">Stage 3 — Knowledge Base Grounding (RAG · FAISS)</div>'
                    f'{cards}'
                )

            logs_html = "".join(
                f'<div class="term-line">{esc(lg)}</div>' for lg in logs_s[:4]
            ) if logs_s else '<div class="term-line" style="border-left-color:var(--border2);color:var(--muted)">no suspicious entries captured</div>'

            acts_html = "".join(
                f'<div class="action"><div class="action-num">{i + 1:02d}</div>'
                f'<div class="action-txt">{esc(a)}</div></div>'
                for i, a in enumerate(actions)
            ) if actions else '<div class="action-txt" style="color:var(--muted)">No actions specified.</div>'

            st.markdown(f"""
            <div class="incident" role="region" aria-label="Incident report {aid}">
              <div class="inc-head">
                <div class="inc-sev" style="background:{SEV_BG.get(sev, 'rgba(99,102,241,.13)')};color:{col};">
                  {icon(SEV_ICON.get(sev, "warn"))}
                </div>
                <div style="flex:1;min-width:0;">
                  <div class="inc-title">{esc(t_inc)}</div>
                  <div class="inc-meta">
                    <span class="mchip">EVT-{aid:0>4}</span>
                    <span class="mchip">{ts}</span>
                    <span class="mchip">src: {esc(src)}</span>
                    <span class="mchip" style="color:{col};border-color:{col}40">{sev}</span>
                  </div>
                </div>
              </div>
              <div class="inc-body">
                {clf_html}
                <div class="inc-sec">AI Analysis — Probable Cause</div>
                <p class="inc-cause">{esc(cause)}</p>
                <div class="inc-sec">Suspicious Log Entries</div>
                <div class="term">{logs_html}</div>
                <div class="inc-sec">Recommended Remediation</div>
                {acts_html}
                {rag_html}
                <div class="inc-sec">Detection Scores</div>
                <div class="score-grid">
                  <div class="score-cell"><div class="lbl">Autoencoder</div>
                    <div class="val" style="color:var(--indigo)">{anomaly.get('score_ae', 0):.4f}</div></div>
                  <div class="score-cell"><div class="lbl">LSTM</div>
                    <div class="val" style="color:var(--violet)">{anomaly.get('score_lstm', 0):.4f}</div></div>
                  <div class="score-cell"><div class="lbl">Fusion</div>
                    <div class="val" style="color:{col}">{scr:.4f}</div></div>
                  <div class="score-cell"><div class="lbl">Severity</div>
                    <div class="val" style="color:{col}">{sev}</div></div>
                </div>
              </div>
            </div>""", unsafe_allow_html=True)
        elif is_sel and not anomaly.get("report"):
            st.markdown(f"""
            <div class="empty" style="padding:24px;">
              <div class="empty-icon">{icon("inbox")}</div>
              <div class="empty-title">No report available</div>
              <div class="empty-sub">The LLM analysis was not generated for this event.</div>
            </div>""", unsafe_allow_html=True)

    # ── Pagination ────────────────────────────────────────────────────
    p1, p2, p3, p4, p5 = st.columns([1, 1, 2.4, 1, 1])
    with p1:
        if st.button("« First", use_container_width=True, disabled=(page == 0)):
            st.session_state.page = 0
            st.rerun()
    with p2:
        if st.button("‹ Prev", use_container_width=True, disabled=(page == 0)):
            st.session_state.page = max(0, page - 1)
            st.rerun()
    with p3:
        st.markdown(f"""
        <div class="pgn">
          <b>page {page + 1}/{total_pages}</b>
          <span>·</span>
          <span>{start + 1}–{min(end, len(filtered))} of {len(filtered)} events</span>
        </div>""", unsafe_allow_html=True)
    with p4:
        if st.button("Next ›", use_container_width=True, disabled=(page >= total_pages - 1)):
            st.session_state.page = min(total_pages - 1, page + 1)
            st.rerun()
    with p5:
        if st.button("Last »", use_container_width=True, disabled=(page >= total_pages - 1)):
            st.session_state.page = total_pages - 1
            st.rerun()

else:
    has_filters = (st.session_state.sev_filter != "Toutes"
                   or st.session_state.src_filter != "Tous"
                   or st.session_state.search)
    st.markdown(f"""
    <div class="empty">
      <div class="empty-icon">{icon("shield")}</div>
      <div class="empty-title">{'No matching events' if has_filters else 'No events yet'}</div>
      <div class="empty-sub">
        {'Adjust the severity, source or search filters above.' if has_filters
         else 'Inject a test log from the sidebar — detections will stream here.'}
      </div>
    </div>""", unsafe_allow_html=True)
