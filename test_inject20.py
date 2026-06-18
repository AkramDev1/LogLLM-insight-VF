"""Add 20 logs, aiming for 5 anomalies within them (sequential, safe)."""
import urllib.parse, urllib.request, json

BASE = "http://localhost:8000"
ADD_LOGS = 20
TARGET_NEW_ANOMALIES = 5

def blk(n): return f"blk_-{1608999687919862900 + n}"

# Mix: "normal" INFO lines (low score) + bursty varied WARN/ERROR lines that
# light up many distinct indices -> push AE reconstruction error over threshold.
NORMAL = [
    "081109 203615 148 INFO dfs.DataNode$DataXceiver: Receiving block {b} src: /10.250.19.{n}:54106 dest: /10.250.19.{n}:50010",
    "081109 204005 35 INFO dfs.FSNamesystem: BLOCK* NameSystem.addStoredBlock: blockMap updated: 10.250.19.{n}:50010 is added to {b} size 67108864",
    "081109 204015 308 INFO dfs.DataNode$PacketResponder: PacketResponder 1 for block {b} terminating",
]
ANOMALOUS = [
    "081109 204106 329 WARN dfs.DataNode$DataXceiver: writeBlock {b} received exception java.io.IOException: Connection reset by peer",
    "081109 204140 30 ERROR dfs.DataNode$DataXceiver: 10.250.19.{n}:50010:DataXceiver java.io.IOException: Block {b} is not valid",
    "081109 204200 40 WARN dfs.PendingReplicationMonitor: PendingReplicationMonitor timed out block {b}",
    "081109 204220 60 WARN dfs.DataNode: Unexpected error trying to delete block {b}. BlockInfo not found in volumeMap",
    "081109 204230 70 ERROR dfs.FSNamesystem: Redundant addStoredBlock request received for {b}",
    "081109 204240 80 WARN dfs.DataNode$DataXceiver: {b} received exception java.io.EOFException",
    "081109 204250 90 ERROR dfs.FSNamesystem: BLOCK* NameSystem.heartbeatCheck: lost heartbeat from 10.250.19.{n}:50010",
    "081109 204300 99 WARN dfs.DataBlockScanner: Adding an already existing block {b} to verification queue",
]

def post(line, timeout=240):
    url = f"{BASE}/test/inject?line=" + urllib.parse.quote(line)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=timeout) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

def stats():
    with urllib.request.urlopen(f"{BASE}/stats", timeout=10) as r:
        return json.loads(r.read())

s0 = stats()
base_logs, base_anoms = s0["total_logs"], s0["total_anomalies"]
print(f"Start: logs={base_logs} anomalies={base_anoms}")
print(f"Goal:  +{ADD_LOGS} logs, +{TARGET_NEW_ANOMALIES} anomalies\n")

i = 0
while True:
    new_anoms = stats()["total_anomalies"] - base_anoms
    logs_added = stats()["total_logs"] - base_logs
    # While under target anomalies, send anomaly-driving lines; else send normal.
    if new_anoms < TARGET_NEW_ANOMALIES:
        line = ANOMALOUS[i % len(ANOMALOUS)].format(b=blk(i * 13 + 500), n=100 + i % 150)
    else:
        line = NORMAL[i % len(NORMAL)].format(b=blk(i * 13 + 500), n=100 + i % 150)
    post(line)
    s = stats()
    la = s["total_logs"] - base_logs
    na = s["total_anomalies"] - base_anoms
    flag = " <-- ANOMALY" if na > new_anoms else ""
    print(f"  +log {la:>2}/{ADD_LOGS} | +anomalies {na}/{TARGET_NEW_ANOMALIES}{flag}")
    i += 1
    if la >= ADD_LOGS:
        print(f"\nReached {la} added logs ({na} new anomalies).")
        break

print("FINAL:", stats())
