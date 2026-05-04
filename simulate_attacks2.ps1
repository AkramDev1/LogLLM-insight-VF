# simulate_anomalies_only.ps1 — Injection anomalies uniquement

$API = "http://localhost:8000"

Write-Host "========================================" -ForegroundColor Red
Write-Host "  TEST ANOMALIES UNIQUEMENT (STRESS)" -ForegroundColor Red
Write-Host "========================================" -ForegroundColor Red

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
    Start-Sleep -Milliseconds 200
}

# ─────────────────────────────────────────────
# 1. SSH BRUTE FORCE (10 erreurs auth)
# ─────────────────────────────────────────────
Write-Host "`n[1/4] SSH Bruteforce (10 erreurs auth)" -ForegroundColor Yellow

for ($i=1; $i -le 10; $i++) {
    Inject "Jan 10 08:32:$i server sshd[1234]: Failed password for root from 192.168.1.5 port 22 ssh2"
}

# ─────────────────────────────────────────────
# 2. PORT SCAN (multi ports)
# ─────────────────────────────────────────────
Write-Host "`n[2/4] Port Scan" -ForegroundColor Yellow

$ports = 22, 23, 80, 443, 8080, 3306, 21, 25

foreach ($p in $ports) {
    Inject "Jan 10 09:00:01 server kernel: UFW BLOCK IN=eth0 SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=$p"
}

# ─────────────────────────────────────────────
# 3. NGINX ERRORS (attaque web)
# ─────────────────────────────────────────────
Write-Host "`n[3/4] Nginx anomalies" -ForegroundColor Yellow

Inject "2024/01/10 10:15:32 [error] 123#0: *1 connect() failed (111: Connection refused)"
Inject "2024/01/10 10:15:33 [error] 123#0: *2 upstream timed out"
Inject "2024/01/10 10:15:34 [error] 123#0: *3 open() '/var/www/admin.php' failed"
Inject "2024/01/10 10:15:35 [error] 123#0: *4 client sent invalid request"

# ─────────────────────────────────────────────
# 4. HDFS CRITICAL ERRORS (dataset style)
# ─────────────────────────────────────────────
Write-Host "`n[4/4] HDFS anomalies critiques" -ForegroundColor Yellow

for ($i=200; $i -lt 210; $i++) {
    Inject "blk_-999999999999999999 81109 $i ERROR dfs.DataNode DatanodeRegistration Exception encountered"
}

# ─────────────────────────────────────────────
# Attente traitement
# ─────────────────────────────────────────────
Write-Host "`nAttente traitement (5s)..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

# ─────────────────────────────────────────────
# Résultats
# ─────────────────────────────────────────────
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "  RESULTATS TEST ANOMALIES" -ForegroundColor Cyan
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