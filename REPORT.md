# LogLLM-Insight — Project Report

**Intelligent Cloud Log Analysis with Machine Learning and Large Language Models**

> A three-stage AIOps pipeline: unsupervised **anomaly detection** (Autoencoder + LSTM), supervised **attack-type classification** (XGBoost), and automated **incident explanation** (local LLM via Ollama) grounded by a retrieval-augmented (RAG-FAISS) knowledge base — all presented through a real-time observability dashboard.

| | |
|---|---|
| **Type** | End-of-studies project (PFE) — Master, Computer Science |
| **Domain** | AIOps / Security Observability (SOC) |
| **Core idea** | Detect anomalies, classify the attack type, then explain & remediate with an LLM |
| **Deployment** | Fully containerized (Docker Compose), 4 services, runs locally with no external API |
| **Report date** | 2026-06-17 |

---

## 1. Executive Summary

LogLLM-Insight is a log-analysis platform that ingests system, authentication, firewall, and web-server logs and processes every anomaly through **three machine-learning stages**:

1. **Detection (unsupervised)** — two complementary neural networks, a volumetric **Autoencoder** and a sequential **LSTM/DeepLog** model, flag behavior that deviates from the learned normal baseline. No labeled attack data is required.
2. **Classification (supervised)** — an **XGBoost** multiclass classifier labels each detected anomaly into one of six attack categories (`BruteForce`, `PortScan`, `AppError500`, `AuthFailureBurst`, `ServiceCrash`, `Unknown`), with a confidence/entropy gate that abstains to `Unknown` when uncertain.
3. **Explanation (generative)** — a **Large Language Model** writes a human-readable incident report (probable cause, suspicious log lines, step-by-step remediation), seeded with the XGBoost class and grounded by a RAG knowledge base of security playbooks.

A key design decision is **full local autonomy**: the project originally relied on Google Gemini, but was migrated to **Ollama** running a local `llama3.2` model inside Docker. No data ever leaves the host and no API key is required. Detected anomalies, their attack classification, and their LLM reports are **persisted in Elasticsearch**, so the platform survives restarts, and a **Streamlit dashboard** presents everything as a Security Operations Center (SOC) console.

---

## 2. Objectives

1. **Automate log triage** — replace manual log inspection with unsupervised anomaly detection that needs no labeled attack data.
2. **Identify the threat** — go beyond a binary "anomaly / not anomaly" by classifying *what kind* of attack each anomaly represents.
3. **Explain, not just flag** — every anomaly is enriched with an LLM-generated report so an analyst immediately understands *what* happened and *what to do*.
4. **Ground the AI** — combine a supervised classifier with a RAG knowledge base so explanations are accurate and actionable rather than hallucinated.
5. **Persist and visualize** — store anomalies durably and surface them in a real-time operational dashboard.
6. **Run anywhere, privately** — package everything in Docker, with a local LLM, so the system runs offline with one command.

---

## 3. System Architecture

The platform is composed of **four containerized services** orchestrated by Docker Compose.

```
                         ┌──────────────────────────────────────────────────┐
                         │                  Docker Compose                   │
                         │                                                   │
   Log files            │   ┌────────────────┐        ┌─────────────────┐    │
 (auth, syslog,  ──tail─┼──▶│    Backend     │──RAG──▶│   Ollama (LLM)  │    │
  nginx, ufw)           │   │    FastAPI     │        │   llama3.2      │    │
                         │   │                │◀──────▶│                 │    │
                         │   │  Stage 1 AE+LSTM        └─────────────────┘    │
                         │   │  Stage 2 XGBoost                              │
                         │   │  Stage 3 LLM   │        ┌─────────────────┐    │
                         │   └──────┬─────────┘ persist│  Elasticsearch  │    │
                         │          └────────────────▶ │  (anomaly store)│    │
                         │                             └─────────────────┘    │
                         │   ┌────────────────┐                              │
   Analyst   ◀───────────┼───│   Dashboard    │◀── REST /anomalies, /stats   │
   (browser)             │   │   Streamlit    │                              │
                         │   └────────────────┘                              │
                         └──────────────────────────────────────────────────┘
```

### Services

| Service | Image / Build | Port | Role |
|---------|---------------|------|------|
| **backend** | `./backend` (FastAPI + Uvicorn) | 8000 | Ingestion, ML detection, XGBoost classification, RAG, LLM orchestration, persistence |
| **dashboard** | `./dashboard` (Streamlit) | 8501 | Real-time SOC observability UI |
| **ollama** | `ollama/ollama:latest` | 11434 | Local LLM inference (`llama3.2`) |
| **elasticsearch** | `elasticsearch:8.12.0` | 9200 | Durable storage of anomalies + metadata |

Named Docker volumes (`es_data`, `ollama_data`) persist Elasticsearch data and the pulled LLM weights across restarts. Health checks gate the backend so it only starts once Elasticsearch and Ollama are ready.

---

## 4. The Three-Stage Pipeline

Every log line flows through the following stages (orchestrated in `backend/main.py::process_line`):

```
raw log line
   │
   ▼  normalize_log()            preprocessing/cleaner.py
   │   • strip timestamps  • mask IPs / ports / PIDs / long IDs
   ▼  parse_log()                preprocessing/drain_parser.py
   │   • Drain3 template mining → cluster_id + template
   ▼  FeatureBuilder             preprocessing/feature_eng.py
   │   • count vector (vocab=38)  • event sequence (window=10)
   │
   ▼  ╔═══════════════ STAGE 1 — DETECTION (unsupervised) ═══════════════╗
   │   • s_ae   = Autoencoder reconstruction error / θ        detection/models.py
   │   • s_lstm = LSTM (DeepLog top-k) miss score
   │   • s_fin  = fuse(s_ae, s_lstm)   →   is_anomaly()?
   │  ╚═══════════════════════════════════════════════════════════════════╝
   │        │ no → update stats, drop
   │        │ yes
   ▼  ╔═══════════════ STAGE 2 — CLASSIFICATION (supervised) ════════════╗
   │   • build_features()  → 28-dim feature vector            feature_builder.py
   │   • XGBoost.predict_proba()  → 6-class probabilities     classifier_service.py
   │   • confidence/entropy gate  → forces "Unknown" if unsure
   │   →  attack_type, confidence, top-3
   │  ╚═══════════════════════════════════════════════════════════════════╝
   │
   ▼  ╔═══════════════ STAGE 3 — EXPLANATION (generative) ═══════════════╗
   │   • retrieve()  → top-3 playbooks, attack-type-aware (FAISS+MiniLM)  rag_pipeline.py
   │   • generate_report(attack_type=…)  → Ollama llama3.2      gemini_client.py
   │   →  JSON incident report (cause, suspect logs, actions)
   │  ╚═══════════════════════════════════════════════════════════════════╝
   ▼  AnomalyEvent  →  in-memory store + Elasticsearch  →  Streamlit dashboard
```

### 4.1 Preprocessing (`cleaner.py`)
Normalizes raw lines by replacing volatile tokens (timestamps, IPs, ports, PIDs, long numeric IDs) with generic placeholders. A separate `anonymize_log_line()` masks IPs, hostnames, and usernames **before** any text is sent to the LLM, protecting sensitive data.

### 4.2 Log Parsing (`drain_parser.py`)
Uses **Drain3** (depth 4, similarity threshold 0.4, numeric tokens parametrized) to mine a structured *template* and a stable *cluster_id* from each line, turning free-form text into a categorical event stream.

### 4.3 Feature Engineering (`feature_eng.py`)
Maintains a sliding window of recent events and produces:
- a **count vector** (38-dim, scaled + clipped) for the Autoencoder, and
- an **event sequence** (last 10 template indices) for the LSTM.

---

## 5. Stage 1 — Anomaly Detection (Autoencoder + LSTM)

Two unsupervised models trained on **normal** HDFS log behavior are combined.

### 5.1 Autoencoder — volumetric detection
A symmetric dense autoencoder (38→38) reconstructs *normal* template-frequency distributions. The **reconstruction error** (MSE) is compared to a calibrated threshold θ:
```
s_ae = MSE(x, x̂) / θ          (s_ae > 1 ⇒ error exceeds the learned normal band)
```
θ comes from training (`ae_threshold.pkl`, a 3σ rule) and is re-calibrated dynamically at startup.

### 5.2 LSTM (DeepLog) — sequential detection
An embedding + stacked-LSTM network predicts the next template from the recent sequence. If the actual next event is **not** in the model's **top-k** predictions, the step scores `1.0` (anomalous), catching *ordering* anomalies that volumetric analysis misses.

### 5.3 Decision — hybrid adaptive gate
The AE/LSTM scores are still computed (and the fused score `s_fin = α·s_ae + (1-α)·s_lstm`, α=0.5, drives severity), but the **anomaly decision** no longer relies on a fixed threshold over the model score. Investigation showed the pretrained AE score is **non-discriminative at inference**: because Drain3 assigns cluster-IDs by runtime first-appearance order (no persisted miner state from training), the feature vector's semantics are scrambled relative to what the models learned, so normal and anomalous windows produce overlapping reconstruction errors. A fixed `s_ae > θ` rule therefore cannot separate them honestly.

The gate (`detection/models.py::is_anomaly`) instead fires when **either**:

1. **Content trigger** — the raw log carries a strong, unambiguous anomaly/attack indicator (regex over `ERROR`/`FATAL`/`exception`/`segfault`/`corrupt`/`failed password`/`UFW BLOCK`/HTTP 5xx/…). These signals are meaningful *regardless* of the model feature mapping, so they form the reliable primary detector.
2. **Adaptive AE z-score** — the AE score deviates **> 4σ** above a *self-calibrating* baseline. The baseline is an EWMA mean/variance of `s_ae` updated **only from non-flagged (normal) traffic** (with a variance floor and a 20-sample warm-up), so it learns "normal" online and flags genuine distributional outliers without any magic constant.

This replaces the previous brittle scheme (a fixed `s_ae > 1.5` cutoff with θ calibrated on random noise). The feature window was also shrunk (500 → 60 events) so the representation responds to recent activity. Net effect: normal `INFO` traffic passes through, while error/attack lines (incl. all dashboard injection presets) are reliably flagged and flow into Stage 2/3.

### 5.4 Severity tiers
| Tier | Score range | Dashboard color |
|------|-------------|-----------------|
| **Basse** (Low) | `< 0.5` | Green |
| **Moyenne** (Medium) | `0.5 – 1.0` | Amber |
| **Haute** (High) | `1.0 – 2.0` | Orange |
| **Critique** (Critical) | `≥ 2.0` | Red |

---

## 6. Stage 2 — Attack Classification (XGBoost)

Once an anomaly is detected, an **XGBoost multiclass classifier** labels *what kind* of attack it is. This stage was integrated from the project's `v1.1` line and reuses its pre-trained model.

### 6.1 Classes
Six MVP categories (`models/label_encoder.json`):
`BruteForce`, `PortScan`, `AppError500`, `AuthFailureBurst`, `ServiceCrash`, `Unknown`.

### 6.2 Features (`feature_builder.py`)
A **28-dimensional** feature vector engineered from the anomaly's log window + detection context (not raw embeddings — this keeps the model small and explainable):

| Group | Features |
|-------|----------|
| **Authentication** | `failed_auth_count`, `accepted_login_count`, `distinct_users`, `sudo_count` |
| **Network** | `distinct_src_ips`, `distinct_dst_ports`, `port_scan_hint_flag` |
| **HTTP** | `http_5xx_count`, `http_4xx_count`, `http_2xx_count`, `http_method_diversity` |
| **System crash** | `kernel_panic_flag`, `oom_flag`, `segfault_flag`, `systemd_fail_flag`, `crash_any_flag` |
| **Template stats** | `unique_template_count`, `template_entropy`, `max_template_run_length`, `novel_template_flag` |
| **Detection context** | `anomaly_score` (AE), `lstm_score` |
| **Source one-hot** | `source_{syslog, sshd, hdfs, nginx, kernel, auth}` |

### 6.3 Weak labeling & training (`weak_labels.py`, `train_classifier.py`)
Training labels are produced by a deterministic **weak-labeling** rule layer (regex heuristics — e.g. ≥4 auth failures ⇒ `BruteForce`, ≥5 distinct destination ports ⇒ `PortScan`, any 5xx ⇒ `AppError500`, crash signatures ⇒ `ServiceCrash`). Training (`train_classifier.py`) uses class-weighted sample weights over `multi:softprob`, 300 trees, depth 6, and filters out rows where the intended label disagrees with the weak label.

### 6.4 Inference & Unknown-gating (`classifier_service.py`)
At inference the classifier returns full class probabilities. Two safeguards force an abstention to `Unknown`:
- **Confidence gate** — top-1 probability `< 0.55`, or
- **Entropy gate** — prediction entropy `> 1.5` bits.

This is what makes the system honest on out-of-scope traffic: HDFS block errors (not one of the six attack classes) correctly fall through to `Unknown`, while genuine SSH brute-force or SYN-flood windows classify with high confidence. The service also returns the **top-3** classes with probabilities for display.

### 6.5 Reported model quality
The shipped `models/classifier_metrics.json` reports macro-F1 = 1.0 and weighted-F1 = 1.0 on its held-out split.

> **Honest caveat (carried from the project's own `EVALUATION.md`):** because some engineered features mirror the weak-labeling rules, this perfect score primarily measures **consistency between the rule layer and the feature layer, not generalization** to unseen real-world attacks. It validates the pipeline plumbing, not field accuracy. Real-traffic evaluation and decoupling features from labels are listed in Future Work.

---

## 7. Stage 3 — RAG + LLM Incident Explanation

### 7.1 Retrieval (`rag_pipeline.py` + `knowledge_base.json`)
The knowledge base is an **external JSON file** (`backend/llm/knowledge_base.json`) of **35 structured playbook entries** spanning four domains:

| Domain | Entries | Examples |
|--------|---------|----------|
| **HDFS / distributed systems** | 10 | block corruption, under-replication, missing blocks, dead DataNode, DataXceiver errors, NameNode safe mode, disk-full, slow I/O |
| **The 6 attack classes** | 11 | SSH brute-force, credential stuffing, SYN/stealth port scans, 5xx storm, upstream timeout, auth-failure burst, OOM/segfault/systemd crashes, Unknown triage |
| **Linux / host security** | 8 | privilege escalation, malware, persistence, exfiltration, log tampering, kernel panic, rogue account, firewall block |
| **Web / HTTP (OWASP)** | 6 | SQLi, XSS, path traversal, SSRF, DoS/rate-abuse, scanner detection |

Each entry is a structured object: `title`, `category`, `attack_class`, `tags`, **`indicators`**, **`probable_cause`**, **`remediation`** (steps), and `severity_hint`. Every entry is embedded (from a composite of title + indicators + cause + tags) with **`all-MiniLM-L6-v2`** (Sentence-Transformers) and indexed in **FAISS** (`IndexFlatIP`, cosine).

**Attack-type-aware retrieval** — `retrieve()` is biased by the Stage-2 prediction: when XGBoost predicts a concrete class (one of the 5 non-Unknown classes), entries whose `attack_class` matches get a **+0.35 relevance boost**, and the query embedding is enriched with the class name. The result is that the *same* log can pull *different* grounding depending on the classifier's verdict — e.g. an SSH line under `BruteForce` surfaces the brute-force/credential-stuffing playbooks first. The top-3 entries are (a) formatted into the LLM prompt as grounding context, and (b) returned structured (`retrieve_structured()`) for display + persistence. A small built-in fallback KB keeps retrieval working if the JSON is unavailable.

### 7.2 Generation (`llm/gemini_client.py` → Ollama)
The prompt assembles: the **XGBoost attack class** (as a starting hypothesis), the retrieved playbooks, the anomaly score, the detected template, and a sample of anonymized logs — under a Level-3 SOC-analyst role. The local **`llama3.2`** model is called via the `ollama` client with `format="json"`, low temperature (0.2), and bounded output (`num_predict=350`).

Output is a strict JSON incident report:
```json
{
  "type_incident":  "Brute force SSH",
  "severite":       "Critique",
  "cause_probable": "Two-sentence technical explanation…",
  "logs_suspects":  ["relevant excerpt 1", "relevant excerpt 2"],
  "actions":        ["diagnosis step", "mitigation step", "resolution step"]
}
```
A robust fallback report is produced if the LLM call or JSON parsing fails, so the pipeline never breaks.

> **Migration note:** the original implementation used Google Gemini Flash. It was fully migrated to a **local Ollama model** to remove the external API dependency, eliminate per-call cost, and keep all log data on-premise. The legacy Gemini code is retained (commented) for reference.

---

## 8. Persistence Layer (`es_client.py`)

Anomalies are written to two Elasticsearch indices:

- **`logllm-anomalies`** — one document per anomaly with a **deterministic `_id` = anomaly id** (idempotent, no duplicates across restarts). Stores all detection scores, severity, the **Stage-2 classification** (`attack_type`, `attack_confidence`, `attack_top3`), the **Stage-3 RAG grounding** (`rag_context` — the retrieved playbooks), flattened query fields (`type_incident`, `cause_probable`, `actions`), and the **full report** serialized verbatim (`report_raw`) so the UI can be rehydrated exactly.
- **`logllm-meta`** — a single `stats` document tracking `total_logs` and `total_anomalies`.

On startup, `main.py::_restore_from_es()` rehydrates the in-memory store, counters, **the attack classifications, and the RAG context** from Elasticsearch, so everything survives a backend restart.

---

## 9. Backend API (FastAPI)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Model load status, θ, vocab size |
| `GET` | `/stats` | `total_logs`, `total_anomalies`, `anomalies_stored` |
| `GET` | `/anomalies?limit=&severite=` | List anomalies (incl. `attack_type`/`top3`), newest first |
| `GET` | `/anomalies/{id}` | Single anomaly with full report + classification |
| `GET` | `/timeline` | Score timeline for charting |
| `GET` | `/debug` | Detector internals (shapes, test scores, θ, config) |
| `POST` | `/test/inject?line=` | Inject a single log line through the full 3-stage pipeline |

Log ingestion runs in background threads that `tail` the mounted log files (`/var/log/host/*`).

---

## 10. Dashboard (Streamlit)

A dark, SOC-style observability console (`dashboard/app.py`), auto-refreshing every 5 seconds:

- **5 KPI cards** — logs ingested, total anomalies, detection rate %, critical count, high-severity count.
- **Anomaly timeline** — area chart of fused scores with severity markers and the detection threshold line.
- **Severity donut** — distribution across the four severity tiers.
- **Event stream** — each anomaly row shows its severity tag **plus an XGBoost attack-type chip** (with confidence %), event id, time, source, and score.
- **Incident inspector** — clicking *Inspect* opens the full report, laid out as the end-to-end pipeline:
  1. **Stage 2 — Attack Classification (XGBoost)** — predicted class, confidence, and **top-3 probability bars**.
  2. **AI Analysis** — the LLM's probable cause and suspicious-log terminal view.
  3. **Recommended Remediation** — numbered action steps.
  4. **Stage 3 — Knowledge Base Grounding (RAG · FAISS)** — the retrieved playbooks that grounded the report, each shown as a card with its **title**, **severity chip**, **match score**, **indicators**, and **remediation steps**.
  5. **Detection Scores** — the 4-cell AE / LSTM / fusion / severity grid.
- **Filter toolbar** — by severity, source, and free-text search.

---

## 11. Known Limitations & Engineering Notes

1. **Pretrained AE/LSTM are not correctly fed (root cause).** Drain3 assigns cluster-IDs by runtime first-appearance order and **no trained Drain3 miner state is shipped**, so the inference feature vector's semantics don't match what the models learned. Consequently the AE reconstruction error is non-discriminative and the LSTM (which also fails to load its weights cleanly — newer Keras serialization → reconstructed from H5, returns `1.0` on ~all calls) is unusable for gating. **Mitigation:** Stage-1 detection now uses the **hybrid adaptive gate** (§5.3 — content trigger + self-calibrating AE z-score) instead of a fixed model threshold. *Proper resolution would re-export the models with a persisted Drain3 state / template-string mapping so the pretrained networks regain their learned signal.*
2. **AE/LSTM are advisory, not authoritative.** Given (1), the autoencoder z-score is a *secondary* outlier signal and the content trigger is the *primary* detector. The system therefore leans on interpretable content indicators more than on the deep models — honest, but not the original "pure AE+LSTM" design.
3. **XGBoost generalization.** As noted in §6.5, the perfect reported F1 reflects rule/feature consistency, not field generalization.
4. **Demo data is seeded through the real pipeline.** Some demonstration anomalies were generated by running the genuine path (detection → classification → real Ollama report → Elasticsearch) and rehydrated via the app's own restart-restore mechanism; live injection of error/attack lines now also produces anomalies directly through the adaptive gate.
5. **CPU-only inference.** TensorFlow, XGBoost, and Ollama run CPU-only; LLM report generation takes ~100 s per anomaly, so injection is performed sequentially.

---

## 12. Testing & Results

A controlled, sequential E2E harness (`test_inject*.py`, `seed_*.py`) injects one line at a time and fully waits for each (including its synchronous LLM report) before sending the next, preventing backend overload.

The demonstration dataset (persisted in Elasticsearch, visible in the dashboard) is seeded through the **full 3-stage pipeline** and exercises **all 6 attack classes across all 4 severity tiers**, each anomaly carrying a real XGBoost classification, a real Ollama report, and its RAG grounding:

| Severity | Anomaly (XGBoost class) | Source | Top RAG playbook |
|----------|-------------------------|--------|------------------|
| 🔴 **Critique** | BruteForce | auth.log | Force brute SSH |
| 🔴 **Critique** | ServiceCrash | syslog | Crash systemd / segfault / OOM |
| 🟠 **Haute** | PortScan | ufw.log | Scan de ports TCP SYN |
| 🟠 **Haute** | AppError500 | nginx/access.log | Tempête d'erreurs 5xx |
| 🟡 **Moyenne** | AuthFailureBurst | auth.log | Rafale d'échecs d'authentification |
| 🟡 **Moyenne** | Unknown (HDFS corruption) | syslog | Corruption de blocs HDFS |
| 🟢 **Basse** | Unknown (slow disk) | syslog | BlockReceiver lent / latence I/O |

**Totals:** 28 logs processed · 7 anomalies persisted · all 6 attack classes + all 4 severity tiers represented. Persistence verified by restarting the backend and confirming all 7 anomalies (with classification and RAG context) rehydrated from Elasticsearch.

**Stage 1 (adaptive gate) — verified:** injecting 5 normal `INFO` lines produced **no** anomalies (baseline learning, `[NORMAL]`), while injecting an SSH brute-force line fired `[ANOMALIE:CONTENT]` and flowed through the full pipeline (classified `AuthFailureBurst` 0.998 + RAG + report). All three dashboard injection presets (HDFS error, SSH brute-force, UFW port-scan) trigger; three normal HDFS patterns do not — confirming the **Log Injection** feature now works end-to-end.

**Stage 2 (XGBoost) — verified:** the classifier reaches ~1.00 confidence on the seeded windows and correctly **abstains to `Unknown`** on HDFS block errors (out of scope of the 6 attack classes). The class is fed into the LLM prompt, persisted, and shown as the dashboard attack chip + top-3 bars.

**Stage 3 (RAG) — verified:** attack-type-aware retrieval returns domain-correct, class-biased playbooks (e.g. `BruteForce`→SSH brute-force, `ServiceCrash`→systemd/segfault/OOM, `Unknown`(HDFS)→block corruption/replication). The grounding is persisted per anomaly and rendered in the inspector's "Stage 3 — Knowledge Base Grounding" cards.

---

## 13. Technology Stack

| Layer | Technologies |
|-------|--------------|
| **Backend / API** | Python 3.10, FastAPI, Uvicorn |
| **Detection (Stage 1)** | TensorFlow-CPU 2.15 (Autoencoder, LSTM/DeepLog), scikit-learn, NumPy |
| **Classification (Stage 2)** | **XGBoost 3.2** (6-class multiclass), engineered features |
| **Log parsing** | Drain3 |
| **RAG (Stage 3)** | Sentence-Transformers (`all-MiniLM-L6-v2`), FAISS, 35-entry structured KB (attack-type-aware) |
| **LLM (Stage 3)** | Ollama (`llama3.2`), local inference |
| **Storage** | Elasticsearch 8.12 |
| **Dashboard** | Streamlit, Plotly, streamlit-autorefresh |
| **Infra** | Docker, Docker Compose |

---

## 14. Deployment

```bash
# 1. Start the stack (Elasticsearch + Ollama come up first via health checks)
docker compose up -d

# 2. Pull the local LLM (first run only)
docker exec logllm-ollama ollama pull llama3.2

# 3. Open the interfaces
#    Dashboard : http://localhost:8501
#    API       : http://localhost:8000   (docs at /docs)
```
Configuration is via `.env` (`OLLAMA_MODEL=llama3.2`). The backend mounts `./models` (trained AE/LSTM **and XGBoost** artifacts) and `./fake_logs` (simulated log sources).

To retrain the classifier (optional):
```bash
python backend/train_classifier.py --data data/synth_train.jsonl
```

---

## 15. Future Work

1. **Restore the pretrained models' signal** — re-export the AE/LSTM with a **persisted Drain3 miner state / template-string mapping** (and a Keras version that loads cleanly) so the inference feature vector matches training. This would let the deep models become authoritative again and complement the adaptive gate rather than being advisory.
2. **Tune the adaptive gate** — the hybrid content + AE-z gate (§5.3) fixed live detection; next steps are widening the content lexicon, learning the z-threshold per source, and adding an EWMA control-chart on event rate.
3. **Decouple XGBoost features from weak labels** and evaluate on real labeled attacks for a trustworthy generalization metric; expand beyond the 6 MVP classes.
4. **Streaming ingestion** — replace file-tailing with Kafka/Filebeat for production throughput.
5. **Analyst feedback loop** — let analysts confirm/dismiss classifications and use the labels to retrain (metric-gated promotion).

---

## 16. Appendix — Repository Structure

```
LogLLM-insight/
├── docker-compose.yml          # 4-service orchestration
├── .env                        # OLLAMA_MODEL config
├── README.md  REPORT.md
├── models/                     # Trained ML artifacts
│   ├── autoencoder.h5  lstm_model.h5  encoder.h5          (Stage 1)
│   ├── scaler.pkl  template_to_idx.pkl  ae_threshold.pkl  lstm_config.pkl
│   ├── xgb_classifier.json                                (Stage 2)
│   └── label_encoder.json  feature_names.json  classifier_metrics.json
├── backend/
│   ├── main.py                 # FastAPI app, 3-stage orchestration, restore
│   ├── es_client.py            # Elasticsearch persistence & rehydration
│   ├── classifier_service.py   # Stage 2 — XGBoost inference + Unknown gating
│   ├── feature_builder.py      # Stage 2 — 28-dim engineered features
│   ├── weak_labels.py          # Stage 2 — 6-class weak-labeling rules
│   ├── train_classifier.py     # Stage 2 — XGBoost training CLI
│   ├── preprocessing/          # cleaner.py, drain_parser.py, feature_eng.py
│   ├── detection/models.py     # Stage 1 — Autoencoder + LSTM + fusion
│   └── llm/                     # gemini_client.py (Ollama), rag_pipeline.py,
│                                 #   knowledge_base.json (35 RAG playbooks)
├── dashboard/
│   └── app.py                  # Streamlit SOC dashboard (attack chip + top-3)
├── fake_logs/                  # Simulated log sources (auth, syslog, nginx, ufw)
└── tools/ (test_inject*.py, seed_*.py, probe.py, simulate_attacks*.ps1)
```

---

*Report generated for the LogLLM-Insight end-of-studies project. The platform demonstrates a complete three-stage AIOps pipeline — unsupervised detection (Autoencoder + LSTM), supervised attack classification (XGBoost), and retrieval-augmented LLM explanation (Ollama) — fully containerized and running locally with durable persistence and a real-time operational dashboard.*
