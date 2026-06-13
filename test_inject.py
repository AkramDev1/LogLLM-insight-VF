"""Controlled E2E test — sequential, never overloads the backend.

Injects varied HDFS templates one line at a time, fully waiting for each
(including its synchronous Ollama report) before sending the next.
Stops at TARGET_ANOMALIES or MAX_LOGS, whichever comes first.
"""
import urllib.parse
import urllib.request
import json
import time

BASE = "http://localhost:8000"
TARGET_ANOMALIES = 99      # not the limiter for this run
MAX_LOGS = 10              # small, light test

# Varied HDFS templates — incl. rare WARN/ERROR ones that drive reconstruction
# error up. Mixing many distinct templates lights up many indices => anomalies.
def blk(n): return f"blk_-{1608999687919862900 + n}"

TEMPLATES = [
    "081109 203615 148 INFO dfs.DataNode$DataXceiver: Receiving block {b} src: /10.250.19.{n}:54106 dest: /10.250.19.{n}:50010",
    "081109 204005 35 INFO dfs.FSNamesystem: BLOCK* NameSystem.addStoredBlock: blockMap updated: 10.250.19.{n}:50010 is added to {b} size 67108864",
    "081109 204015 308 INFO dfs.DataNode$PacketResponder: PacketResponder 1 for block {b} terminating",
    "081109 204106 329 WARN dfs.DataNode$DataXceiver: writeBlock {b} received exception java.io.IOException: Connection reset by peer",
    "081109 204130 34 INFO dfs.FSNamesystem: BLOCK* NameSystem.delete: {b} is added to invalidSet of 10.250.19.{n}:50010",
    "081109 204140 30 ERROR dfs.DataNode$DataXceiver: 10.250.19.{n}:50010:DataXceiver java.io.IOException: Block {b} is not valid",
    "081109 204200 40 WARN dfs.PendingReplicationMonitor: PendingReplicationMonitor timed out block {b}",
    "081109 204220 60 WARN dfs.DataNode: Unexpected error trying to delete block {b}. BlockInfo not found in volumeMap",
    "081109 204230 70 ERROR dfs.FSNamesystem: BLOCK* NameSystem.addStoredBlock: Redundant addStoredBlock request for {b}",
    "081109 204240 80 WARN dfs.DataNode$DataXceiver: {b} received exception java.io.EOFException",
]


def post(line, timeout=180):
    """POST one line; backend returns only after the (sync) report is done."""
    url = f"{BASE}/test/inject?line=" + urllib.parse.quote(line)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="POST"),
                                    timeout=timeout) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}


def stats():
    with urllib.request.urlopen(f"{BASE}/stats", timeout=10) as r:
        return json.loads(r.read())


print(f"Target: {TARGET_ANOMALIES} anomalies / max {MAX_LOGS} logs (sequential)\n")
i = 0
while True:
    line = TEMPLATES[i % len(TEMPLATES)].format(b=blk(i * 7), n=100 + i % 150)
    post(line)                       # blocks until this line is fully processed
    s = stats()
    logs = s["total_logs"]
    anoms = s["anomalies_stored"]
    print(f"  log {logs:>3} | anomalies stored: {anoms:>2}")
    i += 1
    if anoms >= TARGET_ANOMALIES:
        print(f"\nReached {anoms} anomalies — stopping.")
        break
    if logs >= MAX_LOGS:
        print(f"\nReached {logs} logs — stopping ({anoms} anomalies).")
        break

print("FINAL:", stats())
