import os
from datetime import datetime

_es = None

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

def index_anomaly(event: dict):
    es = get_es()
    if es is None:
        return
    try:
        doc = {
            "timestamp":      event.get("timestamp"),
            "source":         event.get("source", "unknown"),
            "template":       event.get("template", ""),
            "score_ae":       float(event.get("score_ae", 0)),
            "score_lstm":     float(event.get("score_lstm", 0)),
            "score_final":    float(event.get("score_final", 0)),
            "severite":       event.get("severite", "Inconnue"),
            "type_incident":  event.get("report", {}).get("type_incident", ""),
            "cause_probable": event.get("report", {}).get("cause_probable", ""),
            "actions":        str(event.get("report", {}).get("actions", [])),
        }
        es.index(index="logllm-anomalies", document=doc)
        print(f"[ES] Anomalie indexee: {doc['severite']} | {doc['type_incident'][:40]}")
    except Exception as e:
        print(f"[ES] Erreur indexation: {e}")
