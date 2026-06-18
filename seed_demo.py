"""Re-seed the demo anomalies through the FULL 3-stage pipeline so the
dashboard shows XGBoost attack chips + top-3 bars.

For each case: feed a real multi-line window -> real AE/LSTM scores ->
real XGBoost classification -> real Ollama report (seeded with the attack
type) -> persist (with attack_type/confidence/top3) to Elasticsearch.
Covers all 6 attack classes and all 4 severity tiers. Wipes the old
(unclassified) demo set first. Restart the backend afterwards to rehydrate.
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
from classifier_service import get_service
import es_client
from es_client import index_anomaly, get_es, _create_index, ANOM_INDEX, META_INDEX

fb = FeatureBuilder("/app/models")
detector = AnomalyDetector("/app/models")
clf = get_service()
print("[SEED] classifier loaded:", clf is not None)

def severity(s):
    if s < 0.5:  return "Basse"
    if s < 1.0:  return "Moyenne"
    if s < 2.0:  return "Haute"
    return "Critique"

def F(p): return f"Jan 10 08:32:{p:02d}"

# (forced score band, source, multi-line window) — one per attack class
CASES = [
    # BruteForce — Critique
    (2.7, "auth.log",
     [f"{F(i)} srv sshd[{1200+i}]: Failed password for root from 218.22.30.51 port {55000+i} ssh2"
      for i in range(8)]),
    # ServiceCrash — Critique
    (2.4, "syslog",
     ["Jan 10 08:40:01 srv kernel: Out of memory: Killed process 4821 (java) total-vm:8G",
      "Jan 10 08:40:02 srv systemd[1]: hadoop-datanode.service: main process exited, code=killed, status=9/KILL",
      "Jan 10 08:40:02 srv kernel: java[4821]: segfault at 0 ip 00007f1a error 4 in libc.so",
      "Jan 10 08:40:03 srv systemd[1]: hadoop-datanode.service: Failed with result 'signal'."]),
    # PortScan — Haute
    (1.7, "ufw.log",
     [f"Jan 10 09:00:{i:02d} srv kernel: [UFW BLOCK] IN=eth0 SRC=10.0.0.5 DST=10.0.0.9 PROTO=TCP SPT=40000 DPT={20+i}"
      for i in range(8)]),
    # AppError500 — Haute
    (1.4, "nginx/access.log",
     ['10.0.0.5 - - [10/Jan/2025] "GET /api/v1/orders HTTP/1.1" 500 612',
      '10.0.0.6 - - [10/Jan/2025] "POST /login HTTP/1.1" 502 80',
      '10.0.0.7 - - [10/Jan/2025] "GET /health HTTP/1.1" 503 40',
      '10.0.0.8 - - [10/Jan/2025] "GET /cart HTTP/1.1" 500 120']),
    # AuthFailureBurst — Moyenne (1-3 auth failures, below brute-force threshold)
    (0.85, "auth.log",
     ["Jan 10 10:05:11 srv sshd[2210]: Failed password for admin from 192.168.1.20 port 51000 ssh2",
      "Jan 10 10:05:40 srv sshd[2213]: Failed password for admin from 192.168.1.20 port 51010 ssh2"]),
    # Unknown — HDFS corruption (out-of-scope of the 6 attack classes) — Moyenne
    (0.9, "syslog",
     ["081109 204140 30 ERROR dfs.FSNamesystem: BLOCK* CorruptReplicasMap: 12 corrupt replicas for blk_-8841 on 10.250.19.5:50010"]),
    # Unknown — slow disk — Basse
    (0.35, "syslog",
     ["081109 204015 308 WARN dfs.DataNode$BlockReceiver: Slow BlockReceiver write to disk took 612ms for block blk_-2290"]),
]

# ── Wipe the old (unclassified) demo set ─────────────────────────────
es = get_es()
if es is not None:
    es.indices.delete(index=ANOM_INDEX, ignore_unavailable=True)
    es.indices.delete(index=META_INDEX, ignore_unavailable=True)
    _create_index(es)
    print("[SEED] wiped old indices, recreated mapping")

total_logs = 0
for k, (forced, source, window) in enumerate(CASES):
    new_id = k + 1
    # Feed the window so feature state + template reflect it; keep last template
    parsed = {"template": "", "change_type": "none"}
    for ln in window:
        parsed = parse_log(normalize_log(ln))
        fb.add_event(parsed["cluster_id"])
        total_logs += 1
    tpl = parsed["template"]

    vec = fb.get_count_vector()
    if detector.autoencoder is not None:
        exp = detector.autoencoder.input_shape[-1]
        if vec.shape[0] < exp: vec = np.pad(vec, (0, exp - vec.shape[0]))
        elif vec.shape[0] > exp: vec = vec[:exp]
    s_ae = float(detector.score_ae(vec))
    seq = fb.get_sequence(detector.lstm_config.get("window_size", 10))
    s_lstm = float(detector.score_lstm(seq, next_event=parsed["cluster_id"]))

    # Stage 2 — XGBoost on the full window
    cls = clf.classify(
        window, source_type=source,
        template_ids=list(fb.window_buffer)[-20:],
        anomaly_score=s_ae, lstm_score=s_lstm,
        novel_template=(parsed.get("change_type") == "cluster_created"),
    )
    atk = cls["predicted_class"]; conf = round(float(cls["confidence"]), 4)

    s_fin = round(forced, 4); sev = severity(s_fin)
    print(f"[SEED] #{new_id} {sev:<8} {atk:<16} conf={conf:.2f} src={source} | report...")
    report = generate_report(s_fin, tpl, window, retrieve(tpl), attack_type=atk)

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
        "attack_type": atk,
        "attack_confidence": conf,
        "attack_top3": cls["top3"],
    }
    stats = {"total_logs": total_logs, "total_anomalies": new_id}
    index_anomaly(ev, stats)
    print(f"[SEED] #{new_id} OK -> {report.get('type_incident','?')[:45]} | {atk}")

print(f"\n[SEED] DONE: {len(CASES)} classified anomalies | total_logs={total_logs}")
