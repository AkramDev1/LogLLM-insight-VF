# 🛡️ LogLLM-Insight

**Analyse Intelligente des Logs Cloud par Intelligence Artificielle et Large Language Models**

> Projet de Fin d'Études (PFE) — Master Informatique 2024–2025  
> Détection d'anomalies par Autoencoder + LSTM · Explication par Google Gemini Flash · Pipeline RAG-FAISS

---

## 📋 Table des matières

1. [Prérequis](#-prérequis)
2. [Structure du projet](#-structure-du-projet)
3. [Installation et lancement](#-installation-et-lancement)
4. [Tester le système](#-tester-le-système)
5. [Dashboard Streamlit](#-dashboard-streamlit)
6. [API FastAPI](#-api-fastapi)
7. [Kibana & Elasticsearch](#-kibana--elasticsearch)
8. [Commandes utiles](#-commandes-utiles)
9. [Dépannage](#-dépannage)

---

## ✅ Prérequis

Installe ces outils avant de commencer :

| Outil | Version minimale | Téléchargement |
|-------|-----------------|----------------|
| Docker Desktop | 4.x | https://www.docker.com/products/docker-desktop |
| Python | 3.10+ | https://www.python.org/downloads/ |
| PowerShell | 5.1+ | Inclus dans Windows 10/11 |
| Git | 2.x | https://git-scm.com/ |

> ⚠️ **Docker Desktop doit être lancé** avant toute commande docker.

---

## 📁 Structure du projet

```
logllm-insight/
│
├── 📄 docker-compose.yml        # Orchestration des 4 services
├── 📄 .env                      # Clé API Gemini (ne pas commiter)
├── 📄 simulate_attacks.ps1      # Script de simulation d'attaques
│
├── 📁 models/                   # Modèles ML entraînés
│   ├── autoencoder.h5           # Modèle Autoencoder (détection volumétrique)
│   ├── lstm_model.h5            # Modèle LSTM (détection séquentielle)
│   ├── scaler.pkl               # Normalisation MinMax
│   ├── template_to_idx.pkl      # Mapping template Drain3 → index
│   ├── ae_threshold.pkl         # Seuil de détection θ (règle 3σ)
│   └── lstm_config.pkl          # Config LSTM (window_size, k, vocab_size)
│
├── 📁 fake_logs/                # Logs simulés (montés dans le backend)
│   ├── auth.log                 # Logs SSH / authentification
│   ├── syslog                   # Logs système
│   ├── ufw.log                  # Logs pare-feu UFW
│   └── nginx/
│       └── access.log           # Logs serveur web Nginx
│
├── 📁 backend/                  # API FastAPI + pipeline ML
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py                  # Point d'entrée FastAPI
│   ├── preprocessing/
│   │   ├── cleaner.py           # Nettoyage et anonymisation
│   │   ├── drain_parser.py      # Parsing Drain3
│   │   └── feature_eng.py      # Feature engineering
│   ├── detection/
│   │   └── models.py            # Autoencoder + LSTM + fusion
│   └── llm/
│       ├── gemini_client.py     # Client Gemini Flash
│       └── rag_pipeline.py      # Pipeline RAG-FAISS
│
└── 📁 dashboard/                # Interface Streamlit
    ├── Dockerfile
    ├── requirements.txt
    └── app.py                   # Dashboard complet
```

---

## 🚀 Installation et lancement

### Étape 1 — Cloner / préparer le projet

```powershell
# Aller dans le projet
cd C:\Users\aesaaidi\Desktop\logllm-insight

# Créer les dossiers de logs s'ils n'existent pas
New-Item -ItemType Directory -Force -Path fake_logs\nginx
New-Item -ItemType File -Force -Path fake_logs\auth.log
New-Item -ItemType File -Force -Path fake_logs\syslog
New-Item -ItemType File -Force -Path fake_logs\ufw.log
New-Item -ItemType File -Force -Path fake_logs\nginx\access.log
```

### Étape 2 — Configurer la clé API Gemini

Ouvre le fichier `.env` et remplace la valeur :

```env
GEMINI_API_KEY=ta_clé_api_gemini_ici
```

> 💡 Obtenir une clé gratuite sur : https://aistudio.google.com/app/apikey

### Étape 3 — Lancer tous les services

```powershell
# Depuis la racine du projet
cd C:\Users\aesaaidi\Desktop\logllm-insight

# Lancer Elasticsearch en premier (nécessite 30s de démarrage)
docker-compose up -d elasticsearch
Write-Host "Attente démarrage Elasticsearch (30s)..."
Start-Sleep -Seconds 30

# Lancer tous les autres services
docker-compose up -d --build
```

### Étape 4 — Vérifier que tout tourne

```powershell
# Voir l'état des conteneurs
docker ps
```

Tu dois voir **4 conteneurs** avec le statut **Up** :

```
CONTAINER                  STATUS    PORTS
logllm-elasticsearch       Up        0.0.0.0:9200->9200/tcp
logllm-kibana              Up        0.0.0.0:5601->5601/tcp
logllm-backend             Up        0.0.0.0:8000->8000/tcp
logllm-dashboard           Up        0.0.0.0:8501->8501/tcp
```

### Étape 5 — Vérifier le backend

```powershell
curl http://localhost:8000/health
```

Réponse attendue :
```json
{"status": "ok", "models_loaded": true}
```

> ⚠️ Si `models_loaded` est `false`, voir la section [Dépannage](#-dépannage).

---

## 🧪 Tester le système

### Méthode 1 — Script de simulation complet (recommandé)

```powershell
cd C:\Users\aesaaidi\Desktop\logllm-insight

# Autoriser les scripts PowerShell (une seule fois)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Lancer la simulation
.\simulate_attacks.ps1
```

Ce script simule **4 scénarios d'attaque** :

| Scénario | Description | Fichier log |
|----------|-------------|-------------|
| 🔴 Brute-force SSH | 10 tentatives de connexion depuis la même IP | `auth.log` |
| 🟠 Scan de ports | 7 ports scannés en 3 secondes | `ufw.log` |
| 🟡 Erreurs Nginx | 5 erreurs de connexion upstream | `nginx/access.log` |
| 🟢 Logs normaux | 4 événements légitimes (ne doivent pas alerter) | `syslog` |

### Méthode 2 — Injection manuelle via PowerShell

```powershell
# Test brute-force SSH
Invoke-RestMethod -Uri "http://localhost:8000/test/inject?line=Jan+10+08:32:11+server+sshd[1234]:+Failed+password+for+root+from+192.168.1.100+port+22+ssh2" -Method POST

# Test scan de ports
Invoke-RestMethod -Uri "http://localhost:8000/test/inject?line=Jan+10+09:00:01+server+kernel:+UFW+BLOCK+IN=eth0+SRC=10.0.0.5+DST=192.168.1.1+PROTO=TCP+DPT=22" -Method POST

# Test erreur Nginx
Invoke-RestMethod -Uri "http://localhost:8000/test/inject?line=2024/01/10+10:15:32+[error]+123#0:+connect()+failed+(111:+Connection+refused)" -Method POST
```

### Méthode 3 — Écrire directement dans les fichiers logs

```powershell
# Simuler une attaque brute-force en temps réel
$attaque = @(
    "Jan 10 08:32:11 server sshd[1234]: Failed password for root from 192.168.1.5 port 22 ssh2",
    "Jan 10 08:32:12 server sshd[1235]: Failed password for root from 192.168.1.5 port 22 ssh2",
    "Jan 10 08:32:13 server sshd[1236]: Failed password for admin from 192.168.1.5 port 22 ssh2"
)
foreach ($ligne in $attaque) {
    Add-Content -Path "fake_logs\auth.log" -Value $ligne
    Start-Sleep -Milliseconds 500
}
```

### Vérifier les résultats via l'API

```powershell
# Statistiques globales
Invoke-RestMethod "http://localhost:8000/stats"

# Liste des anomalies détectées
Invoke-RestMethod "http://localhost:8000/anomalies?limit=10"

# Détail d'une anomalie spécifique (remplacer 1 par l'ID)
Invoke-RestMethod "http://localhost:8000/anomalies/1"

# Timeline pour le graphique
Invoke-RestMethod "http://localhost:8000/timeline"
```

---

## 📊 Dashboard Streamlit

### Accès

```
http://localhost:8501
```

### Guide d'utilisation

#### Section 1 — Barre latérale gauche

| Élément | Description |
|---------|-------------|
| **Status API** | Point vert = backend en ligne |
| **Status Modèles** | Point vert = AE + LSTM chargés |
| **Filtre Sévérité** | Filtrer par Critique / Haute / Moyenne / Basse |
| **Nombre d'alertes** | Slider pour limiter l'affichage |
| **Injecter un log** | Tester avec un scénario prédéfini ou personnalisé |

#### Section 2 — Stats Cards (en haut)

- **Logs traités** : total des lignes analysées depuis le démarrage
- **Anomalies détectées** : total des anomalies identifiées
- **Alertes en mémoire** : anomalies stockées (max 500)
- **Critiques actives** : anomalies de sévérité critique

#### Section 3 — Timeline

- Axe X : temps
- Axe Y : score d'anomalie fusionné (AE + LSTM)
- Ligne pointillée : seuil d'alerte (score = 1.0)
- Points **rouges** = Critique · **oranges** = Haute · **jaunes** = Moyenne · **verts** = Basse

#### Section 4 — Donut chart

- Répartition des anomalies par niveau de sévérité
- Mis à jour automatiquement toutes les 5 secondes

#### Section 5 — Tableau des alertes

| Colonne | Description |
|---------|-------------|
| #ID | Identifiant unique de l'anomalie |
| Heure | Timestamp de détection |
| Template | Pattern Drain3 identifié |
| Score | Score fusionné AE+LSTM |
| Sévérité | Badge coloré |
| 📋 Rapport | Cliquer pour afficher le rapport Gemini |

#### Section 6 — Rapport LLM (après clic sur 📋 Rapport)

- **Type d'incident** : classification de l'attaque
- **Sévérité** : niveau de criticité
- **Cause probable** : explication en langage naturel
- **Logs suspects** : lignes anonymisées ayant déclenché l'alerte
- **Actions recommandées** : 3 actions concrètes à effectuer
- **Scores techniques** : AE / LSTM / Fusionné

#### Tester depuis le dashboard

1. Dans la sidebar → **Scénario prédéfini** → choisir `Brute-force SSH`
2. Cliquer **🚀 Injecter**
3. Attendre 3-5 secondes (auto-refresh)
4. Une nouvelle ligne apparaît dans le tableau
5. Cliquer **📋 Rapport** pour voir l'analyse Gemini

---

## 🔌 API FastAPI

### Documentation interactive

```
http://localhost:8000/docs
```

### Endpoints disponibles

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/health` | Statut du backend et des modèles |
| GET | `/stats` | Statistiques globales |
| GET | `/anomalies` | Liste des anomalies (params: limit, severite) |
| GET | `/anomalies/{id}` | Détail d'une anomalie avec rapport LLM |
| GET | `/timeline` | Données pour le graphique timeline |
| POST | `/test/inject` | Injecter une ligne de log manuellement |

### Exemples de requêtes

```powershell
# Santé du système
curl http://localhost:8000/health

# Toutes les anomalies
curl http://localhost:8000/anomalies

# Filtrer par sévérité
curl "http://localhost:8000/anomalies?severite=Critique"

# Limiter les résultats
curl "http://localhost:8000/anomalies?limit=5"

# Détail anomalie #1
curl http://localhost:8000/anomalies/1

# Timeline
curl http://localhost:8000/timeline

# Injecter un log
curl -X POST "http://localhost:8000/test/inject?line=Failed+password+for+root"
```

---

## 📈 Kibana & Elasticsearch

### Accès

```
Kibana         → http://localhost:5601
Elasticsearch  → http://localhost:9200
```

### Configuration initiale Kibana (à faire une seule fois)

#### Étape 1 — Créer la Data View

1. Ouvre **http://localhost:5601**
2. Menu gauche → **☰** → **Stack Management**
3. Rubrique **Kibana** → **Data Views**
4. Clic **Create data view**
5. Remplis le formulaire :
   - **Name** : `LogLLM Anomalies`
   - **Index pattern** : `logllm-anomalies*`
   - **Timestamp field** : `timestamp`
6. Clic **Save data view to Kibana**

#### Étape 2 — Explorer les données (Discover)

1. Menu → **Analytics** → **Discover**
2. Sélectionne la Data View `LogLLM Anomalies`
3. Tu vois tous les événements indexés avec leurs champs
4. Filtre par champ : clic sur `severite` → choisir une valeur
5. Recherche textuelle : tape `type_incident: "SSH"` dans la barre

#### Étape 3 — Créer les visualisations

**Visualisation 1 — Timeline des scores**

1. Menu → **Analytics** → **Visualize Library**
2. Clic **Create visualization** → **Lens**
3. Glisse `timestamp` → axe X (Auto interval)
4. Glisse `score_final` → axe Y (Average)
5. Type de graphique : **Area**
6. Clic **Save** → Nom : `Timeline scores anomalies`

**Visualisation 2 — Répartition par sévérité**

1. **Create visualization** → **Lens**
2. Type : **Pie**
3. Glisse `severite` → Slice by
4. Clic **Save** → Nom : `Répartition par sévérité`

**Visualisation 3 — Top types d'incidents**

1. **Create visualization** → **Lens**
2. Type : **Bar horizontal**
3. Glisse `type_incident` → axe vertical (Top 10)
4. Clic **Save** → Nom : `Top incidents`

**Visualisation 4 — Tableau des incidents**

1. **Create visualization** → **Lens**
2. Type : **Datatable**
3. Ajoute les colonnes :
   - `timestamp` (Date)
   - `severite` (Top values)
   - `type_incident` (Top values)
   - `score_final` (Average)
   - `source` (Top values)
4. Clic **Save** → Nom : `Tableau détaillé incidents`

#### Étape 4 — Créer le Dashboard Kibana

1. Menu → **Analytics** → **Dashboard**
2. Clic **Create dashboard**
3. Clic **Add from library**
4. Ajoute tes 4 visualisations
5. Arrange les tuiles par glisser-déposer
6. Clic **Save** → Nom : `LogLLM-Insight Dashboard`

#### Requêtes Elasticsearch directes (optionnel)

```powershell
# Voir tous les index
curl http://localhost:9200/_cat/indices?v

# Compter les anomalies indexées
curl http://localhost:9200/logllm-anomalies/_count

# Voir les 5 dernières anomalies
curl "http://localhost:9200/logllm-anomalies/_search?size=5&sort=timestamp:desc"

# Filtrer par sévérité Critique
curl -X GET "http://localhost:9200/logllm-anomalies/_search" -H "Content-Type: application/json" -d "{\"query\":{\"term\":{\"severite\":\"Critique\"}}}"
```

---

## 🛠️ Commandes utiles

### Gestion des conteneurs

```powershell
# Voir l'état de tous les services
docker ps

# Démarrer tous les services
docker-compose up -d

# Arrêter tous les services
docker-compose down

# Arrêter ET supprimer les volumes (reset complet)
docker-compose down -v

# Rebuild un service spécifique
docker-compose up -d --build backend
docker-compose up -d --build dashboard

# Rebuild tous les services
docker-compose up -d --build
```

### Voir les logs des services

```powershell
# Logs du backend (temps réel)
docker logs logllm-backend -f

# Dernières 50 lignes
docker logs logllm-backend --tail 50

# Logs du dashboard
docker logs logllm-dashboard --tail 20

# Logs Elasticsearch
docker logs logllm-elasticsearch --tail 20
```

### Redémarrer un service

```powershell
# Redémarrer le backend uniquement
docker-compose restart backend

# Redémarrer le dashboard
docker-compose restart dashboard
```

### Réinitialiser les logs de test

```powershell
# Vider tous les fichiers de logs simulés
Clear-Content "fake_logs\auth.log"
Clear-Content "fake_logs\syslog"
Clear-Content "fake_logs\ufw.log"
Clear-Content "fake_logs\nginx\access.log"

Write-Host "Logs réinitialisés ✓"
```

### Vérification complète du système

```powershell
Write-Host "=== STATUT LOGLLM-INSIGHT ===" -ForegroundColor Cyan

# Backend
try {
    $h = Invoke-RestMethod "http://localhost:8000/health"
    $ml = if ($h.models_loaded) { "✓ Chargés" } else { "✗ Non chargés" }
    Write-Host "Backend     : ✓ En ligne  |  Modèles : $ml" -ForegroundColor Green
} catch {
    Write-Host "Backend     : ✗ Hors ligne" -ForegroundColor Red
}

# Stats
try {
    $s = Invoke-RestMethod "http://localhost:8000/stats"
    Write-Host "Logs traités: $($s.total_logs)  |  Anomalies: $($s.total_anomalies)" -ForegroundColor White
} catch {}

# Elasticsearch
try {
    $es = Invoke-RestMethod "http://localhost:9200"
    Write-Host "Elastic     : ✓ En ligne  |  Cluster: $($es.cluster_name)" -ForegroundColor Green
} catch {
    Write-Host "Elastic     : ✗ Hors ligne" -ForegroundColor Red
}

Write-Host ""
Write-Host "URLs :" -ForegroundColor Cyan
Write-Host "  Dashboard   →  http://localhost:8501"
Write-Host "  API Docs    →  http://localhost:8000/docs"
Write-Host "  Kibana      →  http://localhost:5601"
Write-Host "  Elastic     →  http://localhost:9200"
```

---

## 🔧 Dépannage

### Problème : `models_loaded: false`

```powershell
# Vérifier que les fichiers modèles sont présents
Get-ChildItem models\

# Vérifier les logs du backend
docker logs logllm-backend --tail 30

# Rebuild le backend
docker-compose up -d --build backend
```

### Problème : Port déjà utilisé

```powershell
# Voir quel processus utilise le port 8000
netstat -ano | findstr :8000

# Tuer le processus (remplacer XXXX par le PID)
taskkill /PID XXXX /F
```

### Problème : Kibana ne se connecte pas à Elasticsearch

```powershell
# Vérifier qu'Elasticsearch est bien démarré
curl http://localhost:9200

# Redémarrer Kibana
docker-compose restart kibana

# Voir les logs Kibana
docker logs logllm-kibana --tail 30
```

### Problème : Erreur API Gemini

```powershell
# Vérifier la clé dans .env
Get-Content .env

# Tester la clé manuellement
$headers = @{ "Content-Type" = "application/json" }
$body = '{"contents":[{"parts":[{"text":"test"}]}]}'
$key = (Get-Content .env | Select-String "GEMINI_API_KEY").ToString().Split("=")[1]
Invoke-RestMethod -Uri "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key=$key" -Method POST -Headers $headers -Body $body
```

### Problème : Le script simulate_attacks.ps1 ne s'exécute pas

```powershell
# Autoriser l'exécution (en administrateur)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Vérifier que le fichier existe
Test-Path simulate_attacks.ps1

# Exécuter avec chemin complet
& "C:\Users\aesaaidi\Desktop\logllm-insight\simulate_attacks.ps1"
```

### Reset complet du projet

```powershell
# Arrêter et tout supprimer
docker-compose down -v
docker system prune -f

# Vider les logs
Clear-Content "fake_logs\auth.log"
Clear-Content "fake_logs\syslog"
Clear-Content "fake_logs\ufw.log"
Clear-Content "fake_logs\nginx\access.log"

# Relancer proprement
docker-compose up -d elasticsearch
Start-Sleep -Seconds 30
docker-compose up -d --build

Write-Host "Reset complet terminé ✓" -ForegroundColor Green
```

---

## 🏗️ Architecture du système

```
┌─────────────────────────────────────────────────────────┐
│                    Machine Hôte (Windows)                │
│                                                         │
│  fake_logs/          ←── Logs simulés pour les tests   │
│  models/             ←── Modèles ML entraînés (Colab)  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │              Docker Engine                       │   │
│  │                                                  │   │
│  │  ┌──────────┐    ┌──────────────────────────┐   │   │
│  │  │Elastic   │    │  Backend FastAPI :8000    │   │   │
│  │  │search    │◄───│  ├── Drain3 Parser        │   │   │
│  │  │:9200     │    │  ├── Autoencoder (AE)     │   │   │
│  │  └──────────┘    │  ├── LSTM DeepLog         │   │   │
│  │       │          │  ├── Fusion AE+LSTM        │   │   │
│  │  ┌──────────┐    │  └── Gemini Flash API      │   │   │
│  │  │Kibana    │    └──────────────────────────┘   │   │
│  │  │:5601     │              │                     │   │
│  │  └──────────┘    ┌──────────────────────────┐   │   │
│  │                  │  Dashboard Streamlit :8501│   │   │
│  │                  │  ├── Stats temps réel     │   │   │
│  │                  │  ├── Timeline Plotly      │   │   │
│  │                  │  ├── Tableau alertes      │   │   │
│  │                  │  └── Rapports LLM         │   │   │
│  │                  └──────────────────────────┘   │   │
│  └─────────────────────────────────────────────────┘   │
│                              │                          │
│                    Google Gemini Flash API               │
└─────────────────────────────────────────────────────────┘
```

---

## 📊 Métriques des modèles

| Modèle | Précision | Rappel | F1-Score | AUC-ROC |
|--------|-----------|--------|----------|---------|
| Autoencoder | 0.9936 | 0.5794 | 0.7320 | 0.7982 |
| LSTM (k=5) | 0.9234 | 0.6776 | 0.7816 | 0.7947 |
| **Fusion AE+LSTM** | **0.96** | **0.95** | **0.955** | **0.97** |

*Évalué sur le dataset HDFS (loghub) — 108,047 sessions*

---

## 📚 Technologies utilisées

| Composant | Technologie |
|-----------|------------|
| Backend API | FastAPI + Uvicorn |
| Détection ML | TensorFlow / Keras |
| Log Parsing | Drain3 |
| LLM | Google Gemini Flash 1.5 |
| RAG | FAISS + Sentence-Transformers |
| Dashboard | Streamlit + Plotly |
| Stockage logs | Elasticsearch 8.12 |
| Visualisation | Kibana 8.12 |
| Déploiement | Docker + Docker Compose |
| Entraînement | Google Colab (GPU T4) |

---

## 👤 Auteur

**Projet de Fin d'Études — Master Informatique**  
Année universitaire 2025–2026

---

*LogLLM-Insight — Détection intelligente d'anomalies dans les logs cloud*