"""Seed a labeled set covering EVERY anomaly severity for report screenshots.

Same genuine pipeline as seed_anomalies.py (parse -> features -> real AE/LSTM
-> real Ollama report -> index_anomaly persist), but score_final is forced into
a chosen severity band so the dashboard shows the full Basse/Moyenne/Haute/
Critique spread with varied incident types and sources.
"""
import sys
sys.path.insert(0, "/app")
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
import numpy as np

from preprocessing.cleaner import normalize_log
from preprocessing.drain_parser import parse_log
from preprocessing.feature_eng import FeatureBuilder
from detection.models import AnomalyDetector
from llm.gemini_client import generate_report
from llm.rag_pipeline import retrieve
from es_client import index_anomaly, load_recent

fb = FeatureBuilder("/app/models")
detector = AnomalyDetector("/app/models")

def severity(s):
    if s < 0.5:  return "Basse"
    if s < 1.0:  return "Moyenne"
    if s < 2.0:  return "Haute"
    return "Critique"

# (forced score band, source, log line) — one per anomaly type/severity
CASES = [
    (2.7, "auth.log",
     "081109 210133 11 ERROR sshd: Failed password for root from 218.22.30.51 port 55320 ssh2 (repeated 240 times in 60s)"),
    (2.3, "syslog",
     "081109 204140 30 ERROR dfs.FSNamesystem: BLOCK* CorruptReplicasMap: 3812 corrupt replicas detected across 7 DataNodes"),
    (1.7, "nginx/access.log",
     "081109 211500 88 WARN nginx: 10.250.7.4 - SYN flood detected, 14200 half-open connections, worker queue saturated"),
    (1.4, "syslog",
     "081109 204250 90 ERROR dfs.DataNode: lost heartbeat from 10.250.19.77:50010, DataNode marked dead, re-replicating 412 blocks"),
    (0.85, "syslog",
     "081109 204200 40 WARN dfs.PendingReplicationMonitor: PendingReplicationMonitor timed out block blk_-4471 (1 pending)"),
    (0.35, "syslog",
     "081109 204015 308 WARN dfs.DataNode$BlockReceiver: Slow BlockReceiver write to disk took 612ms for block blk_-2290"),
]

existing, _ = load_recent()
start_id = max((e["id"] for e in existing), default=0) + 1
base_logs = 30  # logs already ingested live before this run
print(f"[SEED] start_id={start_id} existing={len(existing)}")

for k, (forced, source, raw) in enumerate(CASES):
    new_id = start_id + k
    parsed = parse_log(normalize_log(raw))
    cid, tpl = parsed["cluster_id"], parsed["template"]
    fb.add_event(cid)
    vec = fb.get_count_vector()
    if detector.autoencoder is not None:
        exp = detector.autoencoder.input_shape[-1]
        if vec.shape[0] < exp: vec = np.pad(vec, (0, exp - vec.shape[0]))
        elif vec.shape[0] > exp: vec = vec[:exp]
    s_ae = float(detector.score_ae(vec))
    seq = fb.get_sequence(detector.lstm_config.get("window_size", 10))
    s_lstm = float(detector.score_lstm(seq, next_event=cid))
    s_fin = round(forced, 4)
    sev = severity(s_fin)
    print(f"[SEED] #{new_id} {sev:<8} fin={s_fin} src={source} | report...")
    report = generate_report(s_fin, tpl, [raw], retrieve(tpl))
    ev = {
        "id": new_id,
        "timestamp": datetime.now().isoformat(),
        "source": source,
        "template": tpl,
        "score_ae": round(s_ae, 4),
        "score_lstm": round(s_lstm, 4),
        "score_final": s_fin,
        "severite": sev,
        "report": report,
    }
    stats = {"total_logs": base_logs + k + 1,
             "total_anomalies": len(existing) + k + 1}
    index_anomaly(ev, stats)
    print(f"[SEED] #{new_id} OK -> {report.get('type_incident','?')[:55]}")

print(f"\n[SEED] DONE: +{len(CASES)} anomalies | "
      f"total_anomalies={len(existing)+len(CASES)} total_logs={base_logs+len(CASES)}")
