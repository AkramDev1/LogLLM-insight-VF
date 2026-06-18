import os
import json
from datetime import datetime

_es = None
ANOM_INDEX = "logllm-anomalies"
META_INDEX = "logllm-meta"

def get_es():
    global _es
    if _es is not None:
        return _es
    try:
        from elasticsearch import Elasticsearch
        host = os.getenv("ES_HOST", "http://elasticsearch:9200")
        client = Elasticsearch(host, request_timeout=5)
        if client.ping():
            _create_index(client)
            _es = client
            print("[ES] Elasticsearch connecte OK")
        else:
            print("[ES] Elasticsearch non disponible")
    except Exception as e:
        print(f"[ES] Erreur connexion: {e}")
    return _es

def _create_index(es):
    try:
        if not es.indices.exists(index="logllm-anomalies"):
            mapping = {
                "mappings": {
                    "properties": {
                        "timestamp":       {"type": "date"},
                        "source":          {"type": "keyword"},
                        "template":        {"type": "text"},
                        "score_ae":        {"type": "float"},
                        "score_lstm":      {"type": "float"},
                        "score_final":     {"type": "float"},
                        "severite":        {"type": "keyword"},
                        "attack_type":       {"type": "keyword"},
                        "attack_confidence": {"type": "float"},
                        "type_incident":   {"type": "keyword"},
                        "cause_probable":  {"type": "text"},
                        "actions":         {"type": "text"}
                    }
                }
            }
            es.indices.create(index="logllm-anomalies", body=mapping)
            print("[ES] Index logllm-anomalies cree")
    except Exception as e:
        print(f"[ES] Erreur creation index: {e}")

def index_anomaly(event: dict, stats: dict = None):
    es = get_es()
    if es is None:
        return
    try:
        report = event.get("report") or {}
        doc = {
            "id":             event.get("id"),
            "timestamp":      event.get("timestamp"),
            "source":         event.get("source", "unknown"),
            "template":       event.get("template", ""),
            "score_ae":       float(event.get("score_ae", 0)),
            "score_lstm":     float(event.get("score_lstm", 0)),
            "score_final":    float(event.get("score_final", 0)),
            "severite":       event.get("severite", "Inconnue"),
            # Stage 2 — XGBoost attack-type classification
            "attack_type":       event.get("attack_type"),
            "attack_confidence": event.get("attack_confidence"),
            "attack_top3":       json.dumps(event.get("attack_top3") or [], ensure_ascii=False),
            # Stage 3 — RAG knowledge-base context (grounding playbooks)
            "rag_context":       json.dumps(event.get("rag_context") or [], ensure_ascii=False),
            # Flat fields for querying / dashboards
            "type_incident":  report.get("type_incident", ""),
            "cause_probable": report.get("cause_probable", ""),
            "actions":        str(report.get("actions", [])),
            # Full report kept verbatim so the dashboard can be rehydrated on restart
            "report_raw":     json.dumps(report, ensure_ascii=False),
        }
        # Deterministic _id = anomaly id -> idempotent, no duplicates across restarts
        es.index(index=ANOM_INDEX, id=str(event.get("id")), document=doc)
        if stats is not None:
            es.index(index=META_INDEX, id="stats", document={
                "total_logs":      int(stats.get("total_logs", 0)),
                "total_anomalies": int(stats.get("total_anomalies", 0)),
                "updated":         datetime.now().isoformat(),
            })
        print(f"[ES] Anomalie indexee: {doc['severite']} | {doc['type_incident'][:40]}")
    except Exception as e:
        print(f"[ES] Erreur indexation: {e}")


def load_recent(limit: int = 500):
    """Reload persisted anomalies + stats from Elasticsearch on startup.
    Returns (events_newest_first, meta_dict)."""
    es = get_es()
    if es is None:
        return [], {}
    events = []
    try:
        es.indices.refresh(index=ANOM_INDEX)
        res = es.search(index=ANOM_INDEX, size=limit,
                        query={"match_all": {}},
                        sort=[{"timestamp": {"order": "desc"}}])
        for hit in res["hits"]["hits"]:
            src = hit["_source"]
            try:
                report = json.loads(src.get("report_raw") or "{}")
            except Exception:
                report = {}
            try:
                attack_top3 = json.loads(src.get("attack_top3") or "[]")
            except Exception:
                attack_top3 = []
            try:
                rag_context = json.loads(src.get("rag_context") or "[]")
            except Exception:
                rag_context = []
            events.append({
                "id":          int(src.get("id") or 0),
                "timestamp":   src.get("timestamp", ""),
                "source":      src.get("source", "unknown"),
                "template":    src.get("template", ""),
                "score_ae":    float(src.get("score_ae", 0)),
                "score_lstm":  float(src.get("score_lstm", 0)),
                "score_final": float(src.get("score_final", 0)),
                "severite":    src.get("severite", "Inconnue"),
                "attack_type":       src.get("attack_type"),
                "attack_confidence": src.get("attack_confidence"),
                "attack_top3":       attack_top3,
                "rag_context":       rag_context,
                "report":      report,
            })
        print(f"[ES] {len(events)} anomalies rechargees depuis Elasticsearch")
    except Exception as e:
        print(f"[ES] load_recent: aucun historique ({e})")
    meta = {}
    try:
        m = es.get(index=META_INDEX, id="stats")
        meta = m.get("_source", {})
    except Exception:
        pass
    return events, meta
