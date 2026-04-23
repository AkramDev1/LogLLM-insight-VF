import os
from datetime import datetime
from elasticsearch import Elasticsearch

_es = None

def get_es():
    global _es
    if _es is None:
        host = os.getenv("ES_HOST", "http://elasticsearch:9200")
        try:
            _es = Elasticsearch(host)
            if _es.ping():
                print("[ES] Elasticsearch connecté ✓")
                _create_index()
            else:
                print("[ES] Elasticsearch non disponible")
                _es = None
        except Exception as e:
            print(f"[ES] Erreur connexion : {e}")
            _es = None
    return _es

def _create_index():
    es = _es
    if es is None:
        return
    mapping = {
        "mappings": {
            "properties": {
                "timestamp":   {"type": "date"},
                "source":      {"type": "keyword"},
                "template":    {"type": "text"},
                "score_ae":    {"type": "float"},
                "score_lstm":  {"type": "float"},
                "score_final": {"type": "float"},
                "severite":    {"type": "keyword"},
                "type_incident":   {"type": "keyword"},
                "cause_probable":  {"type": "text"},
            }
        }
    }
    if not es.indices.exists(index="logllm-anomalies"):
        es.indices.create(index="logllm-anomalies", body=mapping)
        print("[ES] Index logllm-anomalies créé ✓")

def index_anomaly(event: dict):
    es = get_es()
    if es is None:
        return
    try:
        doc = {
            "timestamp":   event.get("timestamp"),
            "source":      event.get("source"),
            "template":    event.get("template"),
            "score_ae":    event.get("score_ae"),
            "score_lstm":  event.get("score_lstm"),
            "score_final": event.get("score_final"),
            "severite":    event.get("severite"),
            "type_incident":  event.get("report", {}).get("type_incident", ""),
            "cause_probable": event.get("report", {}).get("cause_probable", ""),
        }
        es.index(index="logllm-anomalies", body=doc)
    except Exception as e:
        print(f"[ES] Erreur indexation : {e}")