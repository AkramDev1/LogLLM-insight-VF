# simulate_attacks.ps1 — Version API uniquement (sans Add-Content)

$API = "http://localhost:8000"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  LogLLM-Insight - Simulation d'attaques" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

function Inject($line) {
    $encoded = [uri]::EscapeDataString($line)
    try {
        Invoke-RestMethod -Uri "$API/test/inject?line=$encoded" `
                          -Method POST -ErrorAction Stop | Out-Null
        Write-Host "    OK : $($line.Substring(0, [Math]::Min(60,$line.Length)))" `
                   -ForegroundColor DarkGray
    } catch {
        Write-Host "    ERR: $_" -ForegroundColor Red
    }
    Start-Sleep -Milliseconds 300
}

# ── Scénario 1 : Brute-force SSH ───────────────────────────────────
Write-Host "`n[1/4] Brute-force SSH..." -ForegroundColor Yellow

Inject "blk_-1608999687919862906 81109 203615 148 INFO dfs.DataNode PacketResponder Exception in receiveBlock for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203616 149 INFO dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: blockMap updated blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203617 150 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203618 151 INFO dfs.DataNode PacketResponder Exception in receiveBlock for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203619 152 WARN dfs.DataNode DataXceiver Exception for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203620 153 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203621 154 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203622 155 ERROR dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock request"
Inject "blk_-1608999687919862906 81109 203623 156 ERROR dfs.DataNode DataXceiver Exception for block blk_-1608999687919862906"
Inject "blk_-1608999687919862906 81109 203624 157 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906"

Write-Host "  -> 10 logs HDFS anormaux injectés" -ForegroundColor Green

# ── Scénario 2 : Séquence anormale ─────────────────────────────────
Write-Host "`n[2/4] Séquence anormale bloc HDFS..." -ForegroundColor Yellow

Inject "blk_-3544583377289625738 81109 204000 200 ERROR dfs.DataNode DatanodeRegistration Exception for block blk_-3544583377289625738"
Inject "blk_-3544583377289625738 81109 204001 201 ERROR dfs.DataNode DataXceiver Exception for block blk_-3544583377289625738"
Inject "blk_-3544583377289625738 81109 204002 202 ERROR dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock"
Inject "blk_-3544583377289625738 81109 204003 203 WARN dfs.DataNode DataXceiver Exception for block blk_-3544583377289625738"
Inject "blk_-3544583377289625738 81109 204004 204 ERROR dfs.DataNode DatanodeRegistration Exception encountered"
Inject "blk_-3544583377289625738 81109 204005 205 ERROR dfs.DataNode PacketResponder Exception in receiveBlock"

Write-Host "  -> 6 erreurs bloc injectées" -ForegroundColor Green

# ── Scénario 3 : Erreurs répétées ──────────────────────────────────
Write-Host "`n[3/4] Erreurs répétées DataNode..." -ForegroundColor Yellow

Inject "blk_-9876543210123456789 81109 205000 300 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-9876543210123456789"
Inject "blk_-9876543210123456789 81109 205001 301 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-9876543210123456789"
Inject "blk_-9876543210123456789 81109 205002 302 ERROR dfs.DataNode DataXceiver Exception for block blk_-9876543210123456789"
Inject "blk_-9876543210123456789 81109 205003 303 ERROR dfs.DataNode PacketResponder Exception in receiveBlock blk_-9876543210123456789"
Inject "blk_-9876543210123456789 81109 205004 304 WARN dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock"

Write-Host "  -> 5 erreurs DataNode injectées" -ForegroundColor Green

# ── Scénario 4 : Logs normaux ───────────────────────────────────────
Write-Host "`n[4/4] Logs normaux (ne doivent pas alerter)..." -ForegroundColor Yellow

Inject "blk_1234567890 81109 206000 400 INFO dfs.DataNode PacketResponder PacketResponder 0 for block blk_1234567890 terminating"
Inject "blk_1234567890 81109 206001 401 INFO dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: blockMap updated blk_1234567890"
Inject "blk_1234567890 81109 206002 402 INFO dfs.DataNode PacketResponder PacketResponder 1 for block blk_1234567890 terminating"
Inject "blk_1234567890 81109 206003 403 INFO dfs.DataNode PacketResponder Received block blk_1234567890"

Write-Host "  -> 4 logs normaux injectés" -ForegroundColor Green

# ── Attente et résultats ────────────────────────────────────────────
Write-Host "`nAttente traitement (5s)..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "  Résultats" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

try {
    $stats = Invoke-RestMethod -Uri "$API/stats"
    Write-Host "  Logs traités    : $($stats.total_logs)"     -ForegroundColor White
    Write-Host "  Anomalies       : $($stats.total_anomalies)" -ForegroundColor Red
    Write-Host "  Alertes stored  : $($stats.anomalies_stored)" -ForegroundColor Yellow
} catch {
    Write-Host "  Erreur stats : $_" -ForegroundColor Red
}

Write-Host ""
try {
    $anomalies = Invoke-RestMethod -Uri "$API/anomalies?limit=5"
    if ($anomalies.Count -gt 0) {
        Write-Host "  Dernières anomalies détectées :" -ForegroundColor Yellow
        foreach ($a in $anomalies) {
            Write-Host "    #$($a.id) [$($a.severite)] score=$($a.score_final)" `
                       -ForegroundColor White
        }
    } else {
        Write-Host "  Aucune anomalie détectée" -ForegroundColor Gray
    }
} catch {}

Write-Host "`nDashboard : http://localhost:8501" -ForegroundColor Cyan
Write-Host "API Docs  : http://localhost:8000/docs" -ForegroundColor Cyan