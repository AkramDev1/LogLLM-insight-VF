# simulate_attacks.ps1
# Simule 4 scénarios d'attaque réels

$API = "http://localhost:8000"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  LogLLM-Insight - Simulation d'attaques" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# ── Scénario 1 : Brute-force SSH ───────────────────────────────────
Write-Host "`n[1/4] Brute-force SSH en cours..." -ForegroundColor Yellow

$ssh_logs = @(
    "Jan 10 08:32:11 server sshd[1234]: Failed password for root from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:12 server sshd[1235]: Failed password for root from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:13 server sshd[1236]: Failed password for admin from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:14 server sshd[1237]: Failed password for root from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:15 server sshd[1238]: Invalid user test from 192.168.1.100 port 22",
    "Jan 10 08:32:16 server sshd[1239]: Failed password for nobody from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:17 server sshd[1240]: Failed password for oracle from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:18 server sshd[1241]: Invalid user ubuntu from 192.168.1.100 port 22",
    "Jan 10 08:32:19 server sshd[1242]: Failed password for root from 192.168.1.100 port 22 ssh2",
    "Jan 10 08:32:20 server sshd[1243]: Failed password for admin from 192.168.1.100 port 22 ssh2"
)

foreach ($log in $ssh_logs) {
    Add-Content -Path "fake_logs\auth.log" -Value $log
    $encoded = [uri]::EscapeDataString($log)
    try {
        Invoke-RestMethod -Uri "$API/test/inject?line=$encoded" -Method POST | Out-Null
    } catch {}
    Start-Sleep -Milliseconds 200
}
Write-Host "  -> 10 tentatives SSH injectées" -ForegroundColor Green

# ── Scénario 2 : Scan de ports ─────────────────────────────────────
Write-Host "`n[2/4] Scan de ports en cours..." -ForegroundColor Yellow

$scan_logs = @(
    "Jan 10 09:00:01 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=22",
    "Jan 10 09:00:02 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=80",
    "Jan 10 09:00:02 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=443",
    "Jan 10 09:00:03 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=3306",
    "Jan 10 09:00:03 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=5432",
    "Jan 10 09:00:04 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=6379",
    "Jan 10 09:00:04 server kernel: [UFW BLOCK] IN=eth0 OUT= SRC=10.0.0.5 DST=192.168.1.1 PROTO=TCP DPT=8080"
)

foreach ($log in $scan_logs) {
    Add-Content -Path "fake_logs\ufw.log" -Value $log
    $encoded = [uri]::EscapeDataString($log)
    try {
        Invoke-RestMethod -Uri "$API/test/inject?line=$encoded" -Method POST | Out-Null
    } catch {}
    Start-Sleep -Milliseconds 200
}
Write-Host "  -> 7 blocages UFW injectés" -ForegroundColor Green

# ── Scénario 3 : Erreurs Nginx ─────────────────────────────────────
Write-Host "`n[3/4] Erreurs Nginx en cours..." -ForegroundColor Yellow

$nginx_logs = @(
    "2024/01/10 10:15:32 [error] 123#0: *1 connect() failed (111: Connection refused) while connecting to upstream",
    "2024/01/10 10:15:33 [error] 123#0: *2 connect() failed (111: Connection refused) while connecting to upstream",
    "2024/01/10 10:15:34 [error] 124#0: *3 upstream timed out (110: Connection timed out)",
    "2024/01/10 10:15:35 [error] 124#0: *4 connect() failed (111: Connection refused) while connecting to upstream",
    "2024/01/10 10:15:36 [error] 125#0: *5 no live upstreams while connecting to upstream"
)

foreach ($log in $nginx_logs) {
    Add-Content -Path "fake_logs\nginx\access.log" -Value $log
    $encoded = [uri]::EscapeDataString($log)
    try {
        Invoke-RestMethod -Uri "$API/test/inject?line=$encoded" -Method POST | Out-Null
    } catch {}
    Start-Sleep -Milliseconds 200
}
Write-Host "  -> 5 erreurs Nginx injectées" -ForegroundColor Green

# ── Scénario 4 : Comportement normal (ne doit PAS déclencher) ──────
Write-Host "`n[4/4] Logs normaux en cours..." -ForegroundColor Yellow

$normal_logs = @(
    "Jan 10 11:00:01 server sshd[2000]: Accepted publickey for deploy from 192.168.1.10 port 54321 ssh2",
    "Jan 10 11:00:05 server systemd[1]: Started Daily apt download activities.",
    "Jan 10 11:00:10 server CRON[2001]: pam_unix(cron:session): session opened for user root",
    "Jan 10 11:00:15 server systemd[1]: logrotate.service: Succeeded."
)

foreach ($log in $normal_logs) {
    Add-Content -Path "fake_logs\syslog" -Value $log
    $encoded = [uri]::EscapeDataString($log)
    try {
        Invoke-RestMethod -Uri "$API/test/inject?line=$encoded" -Method POST | Out-Null
    } catch {}
    Start-Sleep -Milliseconds 200
}
Write-Host "  -> 4 logs normaux injectés (ne doivent pas alerter)" -ForegroundColor Green

# ── Résultat final ─────────────────────────────────────────────────
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "  Simulation terminée !" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan

Start-Sleep -Seconds 3

$stats = Invoke-RestMethod -Uri "$API/stats" -Method GET
Write-Host "`nRésultats :"
Write-Host "  Logs traités   : $($stats.total_logs)"    -ForegroundColor White
Write-Host "  Anomalies      : $($stats.total_anomalies)" -ForegroundColor Red
Write-Host "  Alertes stored : $($stats.anomalies_stored)" -ForegroundColor Yellow

Write-Host "`nOuvre le dashboard : http://localhost:8501" -ForegroundColor Cyan