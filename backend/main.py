import os, time, threading
from datetime import datetime
from collections import deque
from typing import Optional

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from preprocessing.cleaner import normalize_log
from preprocessing.drain_parser import parse_log
from preprocessing.feature_eng import FeatureBuilder
from detection.models import AnomalyDetector
from llm.gemini_client import generate_report
from llm.rag_pipeline import retrieve_structured, format_context, slim_hits

try:
    from classifier_service import get_service as get_classifier
except Exception as _clf_err:        # xgboost / model not available -> degrade gracefully
    print(f"[XGB] Import classifier indisponible: {_clf_err}")
    def get_classifier():
        return None

app = FastAPI(title="LogLLM-Insight API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

MODELS_DIR = "/app/models"
LOG_FILES = [
    "/var/log/host/auth.log",
    "/var/log/host/syslog",
    "/var/log/host/nginx/access.log",
    "/var/log/host/ufw.log",
]

fb = FeatureBuilder(MODELS_DIR)
detector = AnomalyDetector(MODELS_DIR)

anomalies_store = deque(maxlen=500)
recent_logs = deque(maxlen=200)
stats = {"total_logs": 0, "total_anomalies": 0}
_counter = 0
_lock = threading.Lock()


class AnomalyEvent(BaseModel):
    id: int
    timestamp: str
    source: str
    template: str
    score_ae: float
    score_lstm: float
    score_final: float
    severite: str
    report: Optional[dict] = None
    # Stage 2 — XGBoost attack-type classification
    attack_type: Optional[str] = None
    attack_confidence: Optional[float] = None
    attack_top3: Optional[list] = None
    # Stage 3 — RAG knowledge-base context used to ground the report
    rag_context: Optional[list] = None


def severity(s: float) -> str:
    if s < 0.5:
        return "Basse"
    if s < 1.0:
        return "Moyenne"
    if s < 2.0:
        return "Haute"
    return "Critique"


def process_line(raw: str, source: str = "unknown"):
    global _counter
    if not raw or not raw.strip():
        return

    with _lock:
        stats["total_logs"] += 1

    recent_logs.append({
        "ts": datetime.now().isoformat(),
        "line": raw,
        "source": source
    })

    try:
        import numpy as np

        clean = normalize_log(raw)
        parsed = parse_log(clean)
        cid = parsed["cluster_id"]
        tpl = parsed["template"]

        fb.add_event(cid)
        vec = fb.get_count_vector()
        seq = fb.get_sequence(detector.lstm_config.get("window_size", 10))

        if detector.autoencoder is not None:
            expected = detector.autoencoder.input_shape[-1]
            current = vec.shape[0]
            if current != expected:
                if current < expected:
                    vec = np.pad(vec, (0, expected - current))
                else:
                    vec = vec[:expected]

        s_ae = detector.score_ae(vec)
        s_lstm = detector.score_lstm(seq, next_event=cid)
        s_fin = detector.fuse(s_ae, s_lstm)

        print(f"[LOG] cid={cid} ae={s_ae:.3f} lstm={s_lstm:.3f} fin={s_fin:.3f} | {tpl[:50]}")

        if detector.is_anomaly(s_ae, s_lstm, raw_text=raw):
            with _lock:
                stats["total_anomalies"] += 1
                _counter += 1
                current_id = _counter

            logs = [e["line"] for e in list(recent_logs)[-20:]]

            # ── Stage 2: XGBoost attack-type classification ──────────────
            attack_type, attack_conf, attack_top3 = None, None, None
            try:
                clf = get_classifier()
                if clf is not None:
                    cls = clf.classify(
                        logs,
                        source_type=source,
                        template_ids=list(fb.window_buffer)[-20:],
                        anomaly_score=float(s_ae),
                        lstm_score=float(s_lstm),
                        novel_template=(parsed.get("change_type") == "cluster_created"),
                    )
                    attack_type = cls["predicted_class"]
                    attack_conf = round(float(cls["confidence"]), 4)
                    attack_top3 = cls["top3"]
                    print(f"[XGB] #{current_id} -> {attack_type} "
                          f"({attack_conf:.2f}{', forced Unknown' if cls['forced_unknown'] else ''})")
            except Exception as clf_err:
                print(f"[XGB] classify skip: {clf_err}")

            # ── Stage 3: attack-type-aware RAG retrieval + LLM report ────
            rag_hits = retrieve_structured(tpl, top_k=3, attack_type=attack_type)
            ctx = format_context(rag_hits)
            report = generate_report(s_fin, tpl, logs, ctx, attack_type=attack_type)

            ev = AnomalyEvent(
                id=current_id,
                timestamp=datetime.now().isoformat(),
                source=source,
                template=tpl,
                score_ae=round(s_ae, 4),
                score_lstm=round(s_lstm, 4),
                score_final=round(s_fin, 4),
                severite=severity(s_fin),
                report=report,
                attack_type=attack_type,
                attack_confidence=attack_conf,
                attack_top3=attack_top3,
                rag_context=slim_hits(rag_hits),
            )
            anomalies_store.appendleft(ev)
            print(f"[ANOMALIE #{current_id}] {ev.severite} | {s_fin:.3f} | {tpl[:50]}")
            # Indexation + persistance dans Elasticsearch
            try:
                from es_client import index_anomaly
                index_anomaly(ev.dict(), stats)
            except Exception as es_err:
                print(f"[ES] Skip: {es_err}")

    except Exception as e:
        import traceback
        print(f"[ERROR] process_line: {e}")
        traceback.print_exc()


def tail_file(path: str):
    try:
        with open(path, "r", errors="replace") as f:
            f.seek(0, 2)
            while True:
                line = f.readline()
                if line:
                    process_line(line.strip(), source=os.path.basename(path))
                else:
                    time.sleep(0.1)
    except FileNotFoundError:
        print(f"[WARN] {path} non trouve")
    except Exception as e:
        print(f"[ERROR] tail_file {path}: {e}")


def _restore_from_es():
    """Rehydrate the in-memory store from Elasticsearch so detected
    anomalies (and their LLM reports) persist across restarts."""
    global _counter
    try:
        from es_client import load_recent
        events, meta = load_recent()
        # load_recent returns newest-first; append in that order to keep
        # anomalies_store newest-first (matches live appendleft semantics)
        for ev in events:
            try:
                anomalies_store.append(AnomalyEvent(**ev))
            except Exception:
                pass
        if events:
            _counter = max(e["id"] for e in events)
        stats["total_anomalies"] = int(meta.get("total_anomalies", len(events)) or len(events))
        stats["total_logs"] = int(meta.get("total_logs", 0) or 0)
        print(f"[RESTORE] {len(anomalies_store)} anomalies restaurees | "
              f"counter={_counter} logs={stats['total_logs']}")
    except Exception as e:
        print(f"[RESTORE] Skip: {e}")


@app.on_event("startup")
async def startup():
    _restore_from_es()
    for lf in LOG_FILES:
        threading.Thread(target=tail_file, args=(lf,), daemon=True).start()
        print(f"[MONITOR] {lf}")
    print("[API] LogLLM-Insight demarre OK")


@app.get("/health")
def health():
    import numpy as np
    theta_val = float(detector.theta) if detector.theta is not None else None
    return {
        "status": "ok",
        "models_loaded": bool(detector.models_loaded),
        "ae_loaded": bool(detector.autoencoder is not None),
        "lstm_loaded": bool(detector.lstm_model is not None),
        "theta": theta_val,
        "vocab_size": int(fb.vocab_size),
    }


@app.get("/stats")
def get_stats():
    return {**stats, "anomalies_stored": len(anomalies_store)}


@app.get("/anomalies")
def get_anomalies(
    limit: int = Query(50, le=200),
    severite: Optional[str] = Query(None)
):
    data = list(anomalies_store)
    if severite:
        data = [a for a in data if a.severite == severite]
    return data[:limit]


@app.get("/anomalies/{anomaly_id}")
def get_anomaly(anomaly_id: int):
    for ev in anomalies_store:
        if ev.id == anomaly_id:
            return ev
    return {"error": "Non trouve"}


@app.get("/timeline")
def get_timeline():
    return [
        {"timestamp": a.timestamp, "score": a.score_final, "severite": a.severite}
        for a in list(anomalies_store)[:100]
    ]


@app.get("/debug")
def debug():
    import numpy as np
    try:
        vec = fb.get_count_vector()
        seq = fb.get_sequence(10)
        ae_score = detector.score_ae(vec) if detector.autoencoder else "no model"
        lstm_score = detector.score_lstm(seq, 0) if detector.lstm_model else "no model"
    except Exception as e:
        ae_score = str(e)
        lstm_score = str(e)

    # Conversion numpy -> python natif
    def to_python(v):
        import numpy as np
        if isinstance(v, (np.float32, np.float64)): return float(v)
        if isinstance(v, (np.int32, np.int64)):     return int(v)
        return v

    lstm_cfg_clean = {k: to_python(v) for k, v in detector.lstm_config.items()
                      if not isinstance(v, dict)}

    return {
        "vocab_size": int(fb.vocab_size),
        "vec_shape": int(fb.get_count_vector().shape[0]),
        "ae_input_shape": str(detector.autoencoder.input_shape) if detector.autoencoder else None,
        "lstm_input_shape": str(detector.lstm_model.input_shape) if detector.lstm_model else None,
        "ae_score_test": to_python(ae_score) if not isinstance(ae_score, str) else ae_score,
        "lstm_score_test": to_python(lstm_score) if not isinstance(lstm_score, str) else lstm_score,
        "theta": float(detector.theta) if detector.theta is not None else None,
        "lstm_config": lstm_cfg_clean,
        "total_logs": stats["total_logs"],
        "total_anomalies": stats["total_anomalies"],
    }


@app.post("/test/inject")
def inject(line: str = Query(...)):
    try:
        if not line or not line.strip():
            raise HTTPException(status_code=400, detail="Ligne vide")
        process_line(line.strip(), source="test")
        return {
            "status": "ok",
            "injected": line[:100],
            "total_logs": stats["total_logs"],
            "anomalies": len(anomalies_store)
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))



