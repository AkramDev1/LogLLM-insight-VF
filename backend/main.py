import os
import re
import time
import threading
from datetime import datetime
from collections import deque
from typing import Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from es_client import index_anomaly


load_dotenv()

from preprocessing.cleaner import normalize_log
from preprocessing.drain_parser import parse_log, load_template_mapping
from preprocessing.feature_eng import FeatureBuilder
from detection.models import AnomalyDetector
from llm.gemini_client import generate_incident_report
from llm.rag_pipeline import retrieve_context

app = FastAPI(title="LogLLM-Insight API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Initialisation globale ──────────────────────────────────────────
MODELS_DIR = "/app/models"
LOG_FILES = [
    "/var/log/host/auth.log",
    "/var/log/host/syslog",
    "/var/log/host/nginx/access.log",
    "/var/log/host/ufw.log",
]

feature_builder = FeatureBuilder(MODELS_DIR)
detector = AnomalyDetector(MODELS_DIR)

# Stockage en mémoire des anomalies détectées
anomalies_store: deque = deque(maxlen=500)
recent_logs: deque = deque(maxlen=200)
stats = {"total_logs": 0, "total_anomalies": 0, "templates_count": 0}

# ── Modèles Pydantic ────────────────────────────────────────────────
class AnomalyEvent(BaseModel):
    id: int
    timestamp: str
    log_source: str
    template: str
    score_ae: float
    score_lstm: float
    score_final: float
    severite: str
    report: Optional[dict] = None

# ── Surveillance des logs (thread en arrière-plan) ──────────────────
def tail_log_file(filepath: str):
    """Lit un fichier de log en continu (tail -F)."""
    try:
        with open(filepath, "r", errors="replace") as f:
            f.seek(0, 2)  # aller à la fin
            while True:
                line = f.readline()
                if line:
                    process_log_line(line.strip(), source=os.path.basename(filepath))
                else:
                    time.sleep(0.1)
    except FileNotFoundError:
        print(f"[WARN] Fichier non trouvé : {filepath}")

def classify_severity(score: float) -> str:
    if score < 0.5:
        return "Basse"
    elif score < 1.0:
        return "Moyenne"
    elif score < 2.0:
        return "Haute"
    return "Critique"

_anomaly_counter = 0

def process_log_line(raw_line: str, source: str = "unknown"):
    global _anomaly_counter
    if not raw_line:
        return

    stats["total_logs"] += 1
    recent_logs.append({"timestamp": datetime.now().isoformat(), "line": raw_line, "source": source})

    # 1. Nettoyage + parsing
    clean_line = normalize_log(raw_line)
    parsed = parse_log(clean_line)
    cluster_id = parsed["cluster_id"]
    template = parsed["template"]
    stats["templates_count"] = len(set(
        e.get("template", "") for e in list(recent_logs)
    ))

    # 2. Feature engineering
    feature_builder.add_event(cluster_id)
    count_vec = feature_builder.get_count_vector()
    sequence = feature_builder.get_sequence(
        window_size=detector.lstm_config.get("window_size", 10)
    )

    # 3. Scores de détection
    s_ae = detector.score_ae(count_vec)
    s_lstm = detector.score_lstm(sequence, next_event=cluster_id)
    s_final = detector.fuse_scores(s_ae, s_lstm)

    # 4. Si anomalie → appel LLM
    if detector.is_anomaly(s_ae, s_lstm):
        stats["total_anomalies"] += 1
        _anomaly_counter += 1

        # Contexte RAG
        rag_ctx = retrieve_context(template)

        # Rapport Gemini
        recent = [entry["line"] for entry in list(recent_logs)[-20:]]
        report = generate_incident_report(
            anomaly_score=s_final,
            template=template,
            raw_logs=recent,
            rag_context=rag_ctx
        )

        event = AnomalyEvent(
            id=_anomaly_counter,
            timestamp=datetime.now().isoformat(),
            log_source=source,
            template=template,
            score_ae=round(s_ae, 4),
            score_lstm=round(s_lstm, 4),
            score_final=round(s_final, 4),
            severite=classify_severity(s_final),
            report=report
        )
        anomalies_store.appendleft(event)
        ##############################
        index_anomaly(ev.dict())
        print(f"[ANOMALIE #{_anomaly_counter}] {event.severite} — {template[:60]}")

def start_monitoring():
    """Lance un thread par fichier de log."""
    for log_file in LOG_FILES:
        t = threading.Thread(target=tail_log_file, args=(log_file,), daemon=True)
        t.start()
        print(f"[MONITOR] Surveillance de {log_file}")

@app.on_event("startup")
async def startup_event():
    start_monitoring()
    print("[API] LogLLM-Insight démarré ✓")

# ── Endpoints REST ──────────────────────────────────────────────────
@app.get("/health")
def health():
    # return {"status": "ok", "models_loaded": detector.autoencoder is not None}
    return {"status": "ok"}

@app.get("/stats")
def get_stats():
    return {
        **stats,
        "anomalies_in_memory": len(anomalies_store),
    }

@app.get("/anomalies")
def get_anomalies(
    limit: int = Query(50, le=200),
    severite: Optional[str] = Query(None)
):
    results = list(anomalies_store)
    if severite:
        results = [a for a in results if a.severite == severite]
    return results[:limit]

@app.get("/anomalies/{anomaly_id}")
def get_anomaly(anomaly_id: int):
    for event in anomalies_store:
        if event.id == anomaly_id:
            return event
    return {"error": "Anomalie non trouvée"}

@app.get("/timeline")
def get_timeline(minutes: int = Query(60, le=1440)):
    """Retourne les scores d'anomalie pour le graphique timeline."""
    return [
        {
            "timestamp": a.timestamp,
            "score": a.score_final,
            "severite": a.severite
        }
        for a in list(anomalies_store)[:100]
    ]

@app.post("/test/inject")
def inject_test_log(line: str = Query(..., description="Ligne de log à injecter")):
    """Endpoint de test pour injecter manuellement une ligne de log."""
    process_log_line(line, source="test")
    return {"message": "Log injecté", "line": line}