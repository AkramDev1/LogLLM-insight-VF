import urllib.parse, urllib.request, json
BASE="http://localhost:8000"
def inject(line):
    url=f"{BASE}/test/inject?line="+urllib.parse.quote(line)
    try:
        with urllib.request.urlopen(urllib.request.Request(url,method="POST"),timeout=200) as r:
            return json.loads(r.read())
    except Exception as e: return {"error":str(e)}
def dbg():
    with urllib.request.urlopen(f"{BASE}/debug",timeout=15) as r:
        return json.loads(r.read())
def blk(n): return f"blk_-{1608999687919862900+n}"

# Candidate distinct real HDFS templates
C = [
 "081109 203615 148 INFO dfs.DataNode$DataXceiver: Receiving block {b} src: /10.250.19.{n}:54106 dest: /10.250.19.{n}:50010",
 "081109 222018 854 WARN dfs.DataNode$DataXceiver: 10.250.7.{n}:50010:Got exception while serving {b} to /10.250.7.{n}:",
 "081109 210020 999 INFO dfs.DataNode$DataTransfer: 10.250.10.{n}:50010:Transmitted block {b} to /10.250.10.{n}:50010",
 "081109 215513 666 INFO dfs.FSDataset: Deleting block {b} file /mnt/hadoop/dfs/data/current/subdir/{b}",
 "081109 213000 222 INFO dfs.DataNode$BlockReceiver: Receiving empty packet for block {b}",
]
print("baseline:", round(dbg()["ae_score_test"],3))
# Burst one template heavily, watch score climb
for j in range(40):
    line=C[1].format(b=blk(9000+j), n=100+j)  # repeat the WARN-serving template
    inject(line)
    if j%5==4:
        print(f"  after {j+1} WARN-serve bursts: ae={round(dbg()['ae_score_test'],3)}")
