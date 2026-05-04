# simulate_normal_only.ps1 — Logs normaux uniquement (aucune anomalie)

$API = "http://localhost:8000"

Write-Host "========================================" -ForegroundColor Green
Write-Host "  TEST LOGS NORMAUX (AUCUNE ANOMALIE)" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

function Inject($line) {
    $encoded = [uri]::EscapeDataString($line)
    try {
        Invoke-RestMethod -Uri "$API/test/inject?line=$encoded" `
                          -Method POST -ErrorAction Stop | Out-Null
        Write-Host "    OK : $($line.Substring(0, [Math]::Min(70,$line.Length)))" `
                   -ForegroundColor DarkGray
    } catch {
        Write-Host "    ERR: $_" -ForegroundColor Red
    }
    Start-Sleep -Milliseconds 300
}

# ─────────────────────────────────────────────
# 1. SSH normal activity
# ─────────────────────────────────────────────
Write-Host "`n[1/4] SSH normal login" -ForegroundColor Yellow

Inject "Jan 10 08:30:01 server sshd[1234]: Accepted password for user1 from 192.168.1.10 port 22 ssh2"
Inject "Jan 10 08:30:05 server sshd[1235]: session opened for user user1"
Inject "Jan 10 08:35:10 server sshd[1236]: session closed for user user1"

# ─────────────────────────────────────────────
# 2. Nginx normal traffic
# ─────────────────────────────────────────────
Write-Host "`n[2/4] HTTP normal requests" -ForegroundColor Yellow

Inject "192.168.1.20 - - [10/Jan/2024:09:00:01] \"GET /index.html HTTP/1.1\" 200 1024"
Inject "192.168.1.21 - - [10/Jan/2024:09:00:05] \"GET /about.html HTTP/1.1\" 200 2048"
Inject "192.168.1.22 - - [10/Jan/2024:09:00:08] \"POST /login HTTP/1.1\" 200 512"

# ─────────────────────────────────────────────
# 3. HDFS normal operations
# ─────────────────────────────────────────────
Write-Host "`n[3/4] HDFS normal logs" -ForegroundColor Yellow

Inject "blk_1234567890 81109 206000 400 INFO dfs.DataNode PacketResponder PacketResponder 0 for block blk_1234567890 terminating"
Inject "blk_1234567890 81109 206001 401 INFO dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: blockMap updated blk_1234567890"
Inject "blk_1234567890 81109 206002 402 INFO dfs.DataNode PacketResponder Received block blk_1234567890"

# ─────────────────────────────────────────────
# 4. System normal activity
# ─────────────────────────────────────────────
Write-Host "`n[4/4] System normal activity" -ForegroundColor Yellow

Inject "Jan 10 10:00:01 server systemd[1]: Started Daily Cleanup of Temporary Directories."
Inject "Jan 10 10:00:05 server CRON[2222]: (root) CMD (run-parts /etc/cron.hourly)"
Inject "Jan 10 10:00:10 server systemd[1]: Finished Daily Cleanup."

# ─────────────────────────────────────────────
# Attente traitement
# ─────────────────────────────────────────────
Write-Host "`nAttente traitement (5s)..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

# ─────────────────────────────────────────────
# Résultats attendus
# ─────────────────────────────────────────────
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "  RESULTATS TEST NORMAL" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

try {
    $stats = Invoke-RestMethod -Uri "$API/stats"
    Write-Host "  Logs traités    : $($stats.total_logs)"     -ForegroundColor White
    Write-Host "  Anomalies       : $($stats.total_anomalies)" -ForegroundColor Red
    Write-Host "  Alertes stored  : $($stats.anomalies_stored)" -ForegroundColor Yellow
} catch {
    Write-Host "Erreur stats : $_" -ForegroundColor Red
}

Write-Host "`nDashboard : http://localhost:8501" -ForegroundColor Green
Write-Host "API Docs  : http://localhost:8000/docs" -ForegroundColor Green