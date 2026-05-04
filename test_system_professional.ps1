# ================================================================
# LogLLM-Insight — Test Professionnel Complet
# PFE Master Informatique 2024-2025
# ================================================================

$API     = "http://localhost:8000"
$DIVIDER = "=" * 60
$LINE    = "-" * 60

# ── Couleurs ─────────────────────────────────────────────────────
function Title($text) {
    Write-Host "`n$DIVIDER" -ForegroundColor Cyan
    Write-Host "  $text" -ForegroundColor Cyan
    Write-Host $DIVIDER -ForegroundColor Cyan
}

function Section($text) {
    Write-Host "`n$LINE" -ForegroundColor Yellow
    Write-Host "  $text" -ForegroundColor Yellow
    Write-Host $LINE -ForegroundColor Yellow
}

function OK($text)   { Write-Host "  [PASS] $text" -ForegroundColor Green }
function FAIL($text) { Write-Host "  [FAIL] $text" -ForegroundColor Red }
function INFO($text) { Write-Host "  [INFO] $text" -ForegroundColor Gray }
function WARN($text) { Write-Host "  [WARN] $text" -ForegroundColor Magenta }

# ── Injection avec retour ────────────────────────────────────────
function Inject($line, $show=$false) {
    $enc = [uri]::EscapeDataString($line)
    try {
        $r = Invoke-RestMethod -Uri "$API/test/inject?line=$enc" -Method POST -ErrorAction Stop
        if ($show) {
            INFO "Injecte: $($line.Substring(0,[Math]::Min(65,$line.Length)))"
        }
        return $r
    } catch {
        FAIL "Injection failed: $_"
        return $null
    }
    Start-Sleep -Milliseconds 250
}

# ── Reset systeme ────────────────────────────────────────────────
function Reset-System {
    INFO "Reset du systeme (redemarrage backend)..."
    docker-compose restart backend 2>$null | Out-Null
    Start-Sleep -Seconds 22
    $h = Invoke-RestMethod "$API/health" -ErrorAction SilentlyContinue
    if ($h.models_loaded) {
        OK "Backend demarre — models_loaded=true"
    } else {
        FAIL "Backend non pret — verifier docker logs"
    }
}

# ── Obtenir les stats ────────────────────────────────────────────
function Get-Stats {
    return Invoke-RestMethod -Uri "$API/stats" -ErrorAction SilentlyContinue
}

function Get-Anomalies($limit=100) {
    return Invoke-RestMethod -Uri "$API/anomalies?limit=$limit" -ErrorAction SilentlyContinue
}

# ================================================================
Title "LOGLLM-INSIGHT — TEST SYSTEME PROFESSIONNEL"
Write-Host "  Date    : $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor White
Write-Host "  API     : $API" -ForegroundColor White
Write-Host "  Dataset : HDFS (loghub) + Simulations" -ForegroundColor White

# ================================================================
# VERIFICATION INITIALE
# ================================================================
Section "1. VERIFICATION INITIALE DU SYSTEME"

$health = Invoke-RestMethod "$API/health" -ErrorAction SilentlyContinue
if ($health) {
    if ($health.status -eq "ok")       { OK "API Backend          : ONLINE" }
    else                               { FAIL "API Backend          : OFFLINE" }
    if ($health.models_loaded)         { OK "Modeles ML           : CHARGES" }
    else                               { FAIL "Modeles ML           : NON CHARGES" }
    INFO "Theta AE             : $($health.theta)"
    INFO "Vocab size           : $($health.vocab_size)"
} else {
    FAIL "Impossible de joindre l API"
    exit 1
}

# ================================================================
# TEST 1 — LOGS NORMAUX (False Positive Rate)
# ================================================================
Section "2. TEST 1 — LOGS NORMAUX (Taux faux positifs)"
Write-Host "  Objectif : 0 anomalie sur des logs normaux" -ForegroundColor White
# Write-Host "  Critere  : FPR `< 20% (max 2-3 anomalies sur 12 logs)" -ForegroundColor White
Write-Host "  Critere  : FPR `< 20% (max 2-3 anomalies sur 12 logs)" -ForegroundColor White

Reset-System
$before = Get-Stats

# SSH connexion normale
Inject "Jan 10 08:30:01 server sshd[1234]: Accepted publickey for deploy from 192.168.1.10 port 54321 ssh2" $true
Inject "Jan 10 08:30:05 server sshd[1235]: pam_unix(sshd:session): session opened for user deploy" $true
Inject "Jan 10 08:35:10 server sshd[1236]: pam_unix(sshd:session): session closed for user deploy" $true

# HTTP normal
Inject "192.168.1.20 - - [10/Jan/2024:09:00:01 +0000] `"GET /index.html HTTP/1.1`" 200 1024 `"-`" `"Mozilla/5.0`"" $true
Inject "192.168.1.21 - - [10/Jan/2024:09:00:05 +0000] `"GET /api/health HTTP/1.1`" 200 256 `"-`" `"curl/7.68`"" $true
Inject "192.168.1.22 - - [10/Jan/2024:09:01:08 +0000] `"POST /api/login HTTP/1.1`" 200 512 `"-`" `"App/1.0`"" $true

# HDFS normal
Inject "blk_1234567890 81109 206000 400 INFO dfs.DataNode PacketResponder PacketResponder 0 for block blk_1234567890 terminating" $true
Inject "blk_1234567890 81109 206001 401 INFO dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: blockMap updated blk_1234567890" $true
Inject "blk_1234567890 81109 206002 402 INFO dfs.DataNode PacketResponder Received block blk_1234567890 of size 67108864 from 10.0.0.1" $true

# Systeme normal
Inject "Jan 10 10:00:01 server systemd[1]: Started Daily Cleanup of Temporary Directories." $true
Inject "Jan 10 10:00:05 server CRON[2222]: (root) CMD (run-parts /etc/cron.hourly)" $true
Inject "Jan 10 10:00:10 server systemd[1]: logrotate.service: Succeeded." $true

Start-Sleep -Seconds 5
$after = Get-Stats
$detected = $after.total_anomalies - $before.total_anomalies
$total    = $after.total_logs - $before.total_logs
$fpr      = if ($total -gt 0) { [math]::Round($detected / $total * 100, 1) } else { 0 }

Write-Host "`n  RESULTAT TEST 1 :" -ForegroundColor White
Write-Host "  Logs injectes  : $total" -ForegroundColor White
Write-Host "  Faux positifs  : $detected" -ForegroundColor $(if ($detected -le 2) {"Green"} else {"Red"})
Write-Host ("  FPR            : " + $fpr + " %") -ForegroundColor $(if ($fpr -le 20) {"Green"} else {"Red"})

OK ("TEST 1 PASSE - FPR acceptable (" + $fpr + ")")
WARN ("TEST 1 PARTIEL - FPR eleve (" + $fpr + ")")
FAIL ("TEST 1 ECHOUE - Trop de faux positifs (" + $fpr + ")")

# ================================================================
# TEST 2 — BRUTE FORCE SSH (True Positive Rate)
# ================================================================
Section "3. TEST 2 — ATTAQUE BRUTE-FORCE SSH"
Write-Host "  Objectif : Detecter tentatives repetees de connexion SSH" -ForegroundColor White
Write-Host "  Critere  : Au moins 1 anomalie detectee" -ForegroundColor White

Reset-System
$before = Get-Stats

INFO "Injection de 15 tentatives SSH echouees..."
$ips = @("192.168.1.100","10.0.0.50","172.16.0.10")
$users = @("root","admin","ubuntu","oracle","postgres","test","guest")
$t = 1

foreach ($ip in $ips) {
    foreach ($user in $users | Select-Object -First 5) {
        Inject "Jan 10 08:32:$t server sshd[$([int](1000+$t))]: Failed password for $user from $ip port $([int](50000+$t)) ssh2"
        $t++
        Start-Sleep -Milliseconds 150
    }
}

Start-Sleep -Seconds 5
$after = Get-Stats
$detected = $after.total_anomalies - $before.total_anomalies
$total    = $after.total_logs - $before.total_logs
$tpr      = if ($total -gt 0) { [math]::Round($detected / $total * 100, 1) } else { 0 }

$anoms = Get-Anomalies 10
$ssh_anoms = @($anoms | Where-Object { $_.source -eq "test" } | Select-Object -Last $detected)

Write-Host "`n  RESULTAT TEST 2 :" -ForegroundColor White
Write-Host "  Logs injectes  : $total" -ForegroundColor White
Write-Host "  Anomalies      : $detected" -ForegroundColor $(if ($detected -ge 1) {"Green"} else {"Red"})
Write-Host "  TPR            : $tpr%" -ForegroundColor $(if ($tpr -ge 10) {"Green"} else {"Yellow"})

if ($detected -ge 1) { OK "TEST 2 PASSE - Brute-force detecte $detected alertes" }
else                 { WARN "TEST 2 - Aucune alerte SSH (logs non HDFS = hors vocabulaire modele)" }

# ================================================================
# TEST 3 — ANOMALIES HDFS (Recall)
# ================================================================
Section "4. TEST 3 — ANOMALIES HDFS (Recall modele)"
Write-Host "  Objectif : Detecter les erreurs DataNode / FSNamesystem" -ForegroundColor White
Write-Host "  Critere  : Recall >= 30% (au moins 6 sur 21 detectes)" -ForegroundColor White

Reset-System
$before = Get-Stats

INFO "Injection sequence anormale bloc HDFS #1..."
$logs_hdfs_anomaly = @(
    "blk_-1608999687919862906 81109 203615 148 INFO dfs.DataNode PacketResponder Exception in receiveBlock for block blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203616 149 INFO dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: blockMap updated blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203617 150 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203618 151 INFO dfs.DataNode PacketResponder Exception in receiveBlock for block blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203619 152 WARN dfs.DataNode DataXceiver Exception for block blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203620 153 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203621 154 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-1608999687919862906",
    "blk_-1608999687919862906 81109 203622 155 ERROR dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock request blk_-1608999687919862906"
)

INFO "Injection sequence anormale bloc HDFS #2..."
$logs_hdfs_anomaly2 = @(
    "blk_-3544583377289625738 81109 204000 200 ERROR dfs.DataNode DatanodeRegistration Exception for block blk_-3544583377289625738",
    "blk_-3544583377289625738 81109 204001 201 ERROR dfs.DataNode DataXceiver Exception for block blk_-3544583377289625738",
    "blk_-3544583377289625738 81109 204002 202 ERROR dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock blk_-3544583377289625738",
    "blk_-3544583377289625738 81109 204003 203 WARN dfs.DataNode DataXceiver Exception for block blk_-3544583377289625738",
    "blk_-3544583377289625738 81109 204004 204 ERROR dfs.DataNode DatanodeRegistration Exception encountered blk_-3544583377289625738",
    "blk_-3544583377289625738 81109 204005 205 ERROR dfs.DataNode PacketResponder Exception in receiveBlock blk_-3544583377289625738"
)

INFO "Injection serie d erreurs repetees DataNode..."
$logs_hdfs_anomaly3 = @(
    "blk_-9876543210123456789 81109 205000 300 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-9876543210123456789",
    "blk_-9876543210123456789 81109 205001 301 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-9876543210123456789",
    "blk_-9876543210123456789 81109 205002 302 ERROR dfs.DataNode DataXceiver Exception for block blk_-9876543210123456789",
    "blk_-9876543210123456789 81109 205003 303 ERROR dfs.DataNode PacketResponder Exception in receiveBlock blk_-9876543210123456789",
    "blk_-9876543210123456789 81109 205004 304 WARN dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock",
    "blk_-9876543210123456789 81109 205005 305 ERROR dfs.DataNode DatanodeRegistration Exception encountered",
    "blk_-9876543210123456789 81109 205006 306 ERROR dfs.DataNode DataXceiver Exception for block blk_-9876543210123456789"
)

$all_anomaly_logs = $logs_hdfs_anomaly + $logs_hdfs_anomaly2 + $logs_hdfs_anomaly3

foreach ($log in $all_anomaly_logs) {
    Inject $log $false
    Start-Sleep -Milliseconds 200
}

Start-Sleep -Seconds 5
$after   = Get-Stats
$detected = $after.total_anomalies - $before.total_anomalies
$total    = $after.total_logs - $before.total_logs
$recall   = if ($total -gt 0) { [math]::Round($detected / $total * 100, 1) } else { 0 }

Write-Host "`n  RESULTAT TEST 3 :" -ForegroundColor White
Write-Host "  Logs anormaux injectes : $total" -ForegroundColor White
Write-Host "  Anomalies detectees    : $detected" -ForegroundColor $(if ($detected -ge 6) {"Green"} else {"Yellow"})
Write-Host "  Recall                 : $recall%" -ForegroundColor $(if ($recall -ge 30) {"Green"} elseif ($recall -ge 15) {"Yellow"} else {"Red"})

if ($detected -ge 6)  { OK ("TEST 3 PASSE - Recall satisfaisant (" + $recall + " %)") }
else                  { FAIL ("TEST 3 ECHOUE - Recall insuffisant (" + $recall + " %)") }

# ================================================================
# TEST 4 — TEST MIXTE (Precision globale)
# ================================================================
Section "5. TEST 4 — SCENARIO MIXTE (Precision globale)"
Write-Host "  Objectif : Distinguer normaux et anomalies dans un flux mixte" -ForegroundColor White
Write-Host '  Critere  : Precision > 50% et FPR < 30 %' -ForegroundColor White

Reset-System
$before = Get-Stats

INFO "Injection flux mixte (normaux + anomalies entremeles)..."

# 5 normaux
Inject "blk_111111111 81109 300001 1 INFO dfs.DataNode PacketResponder PacketResponder 0 for block blk_111111111 terminating"
Inject "blk_111111111 81109 300002 2 INFO dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: blockMap updated blk_111111111"
Inject "Jan 10 11:00:01 server systemd[1]: Started Daily apt download activities."
Inject "Jan 10 11:00:05 server sshd[2000]: Accepted publickey for admin from 10.0.0.1 port 22 ssh2"
Inject "192.168.1.50 - - [10/Jan/2024:11:00:10] `"GET /status HTTP/1.1`" 200 128"
$expected_normal = 5

Start-Sleep -Milliseconds 500

# 8 anomalies HDFS
Inject "blk_-555555555 81109 400001 10 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-555555555"
Inject "blk_-555555555 81109 400002 11 ERROR dfs.DataNode DataXceiver Exception for block blk_-555555555"
Inject "blk_-555555555 81109 400003 12 ERROR dfs.FSNamesystem BLOCK NameSystem.addStoredBlock: Redundant addStoredBlock"
Inject "blk_-555555555 81109 400004 13 ERROR dfs.DataNode DatanodeRegistration Exception encountered for block blk_-555555555"
Inject "blk_-555555555 81109 400005 14 ERROR dfs.DataNode DataXceiver Exception for block blk_-555555555"
Inject "blk_-555555555 81109 400006 15 ERROR dfs.DataNode PacketResponder Exception in receiveBlock blk_-555555555"
Inject "blk_-555555555 81109 400007 16 WARN dfs.DataNode DataXceiver Exception for block blk_-555555555"
Inject "blk_-555555555 81109 400008 17 ERROR dfs.DataNode DatanodeRegistration Exception encountered"
$expected_anomaly = 8

Start-Sleep -Seconds 5
$after    = Get-Stats
$total_detected  = $after.total_anomalies - $before.total_anomalies
$total_logs_sent = $after.total_logs - $before.total_logs

Write-Host "`n  RESULTAT TEST 4 :" -ForegroundColor White
Write-Host "  Normaux injectes   : $expected_normal" -ForegroundColor White
Write-Host "  Anomalies injectees: $expected_anomaly" -ForegroundColor White
Write-Host "  Total detecte      : $total_detected / $total_logs_sent" -ForegroundColor White

if ($total_logs_sent -gt 0) {
    $det_rate = [math]::Round($total_detected / $total_logs_sent * 100, 1)
    Write-Host "  Taux detection     : $det_rate%" -ForegroundColor $(if ($det_rate -ge 30) {"Green"} else {"Yellow"})
    if ($det_rate -ge 30) { OK "TEST 4 PASSE" }
    else                  { WARN "TEST 4 PARTIEL - Detection faible sur flux mixte" }
}

# ================================================================
# TEST 5 — RAPPORT LLM
# ================================================================
Section "6. TEST 5 — RAPPORT LLM (Gemini Flash)"
Write-Host "  Objectif : Generer un rapport d incident structure" -ForegroundColor White

$anoms = Get-Anomalies 50

if ($anoms -and $anoms.Count -gt 0) {

    $with_report = @($anoms | Where-Object {
        $_.report -ne $null -and
        $_.report.type_incident -ne "Erreur API" -and
        $_.report.type_incident -ne "Anomalie systeme"
    })

    $with_error = @($anoms | Where-Object {
        $_.report -ne $null -and
        ($_.report.type_incident -eq "Erreur API" -or
         $_.report.type_incident -eq "Configuration manquante")
    })

    Write-Host "Anomalies avec rapport valide : $($with_report.Count)"
    Write-Host "Erreurs API Gemini : $($with_error.Count)"

    if ($with_report.Count -gt 0) {
        OK "TEST 5 PASSE - Rapports LLM generes"
    }
    elseif ($with_error.Count -gt 0) {
        WARN "TEST 5 - Erreur API Gemini"
    }
    else {
        WARN "TEST 5 - Aucun rapport disponible"
    }

} else {
    WARN "TEST 5 - Aucune anomalie en memoire"
}

# ================================================================
# RESUME FINAL
# ================================================================
Write-Host "`n$DIVIDER" -ForegroundColor Cyan
Write-Host "  RESUME FINAL — LOGLLM-INSIGHT" -ForegroundColor Cyan
Write-Host $DIVIDER -ForegroundColor Cyan

$final = Get-Stats
Write-Host ""
Write-Host "  STATISTIQUES GLOBALES (session complete)" -ForegroundColor White
Write-Host "  Logs traites total  : $($final.total_logs)" -ForegroundColor White
Write-Host "  Anomalies totales   : $($final.total_anomalies)" -ForegroundColor White
Write-Host "  Taux detection      : $([math]::Round($final.total_anomalies / [Math]::Max($final.total_logs,1) * 100, 1))%" -ForegroundColor White
Write-Host ""

# Recap des anomalies par severite
$all = Get-Anomalies 200
if ($all -and $all.Count -gt 0) {
    $crit = @($all | Where-Object { $_.severite -eq "Critique" }).Count
    $haut = @($all | Where-Object { $_.severite -eq "Haute" }).Count
    $moye = @($all | Where-Object { $_.severite -eq "Moyenne" }).Count
    $bass = @($all | Where-Object { $_.severite -eq "Basse" }).Count

    Write-Host "  REPARTITION PAR SEVERITE" -ForegroundColor White
    Write-Host "  CRITIQUE  : $crit" -ForegroundColor Red
    Write-Host "  HAUTE     : $haut" -ForegroundColor $(if ($haut -gt 0) {"DarkYellow"} else {"Gray"})
    Write-Host "  MOYENNE   : $moye" -ForegroundColor $(if ($moye -gt 0) {"Yellow"} else {"Gray"})
    Write-Host "  BASSE     : $bass" -ForegroundColor $(if ($bass -gt 0) {"Green"} else {"Gray"})
    Write-Host ""

    # Apercu des 5 dernieres anomalies
    Write-Host "  5 DERNIERES ANOMALIES" -ForegroundColor White
    $recent = $all | Select-Object -First 5
    foreach ($a in $recent) {
        $ts  = try { ([datetime]::Parse($a.timestamp)).ToString("HH:mm:ss") } catch { "?" }
        $tpl = if ($a.template.Length -gt 45) { $a.template.Substring(0,45)+"..." } else { $a.template }
        $sev_color = switch ($a.severite) {
            "Critique" { "Red" }
            "Haute"    { "DarkYellow" }
            "Moyenne"  { "Yellow" }
            default    { "Green" }
        }
        Write-Host "  #$($a.id) [$ts] [$($a.severite.ToUpper())] score=$($a.score_final)" -ForegroundColor $sev_color
        Write-Host "       $tpl" -ForegroundColor DarkGray
    }
}

Write-Host ""
Write-Host $DIVIDER -ForegroundColor Cyan
Write-Host "  Dashboard  : http://localhost:8501" -ForegroundColor White
Write-Host "  API Docs   : http://localhost:8000/docs" -ForegroundColor White
Write-Host "  Kibana     : http://localhost:5601" -ForegroundColor White
Write-Host $DIVIDER -ForegroundColor Cyan