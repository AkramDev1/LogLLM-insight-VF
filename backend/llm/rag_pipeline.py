"""RAG retrieval over a structured security knowledge base.

Improvements over the original 12-line version:
  * Knowledge base is now an EXTERNAL JSON file (knowledge_base.json) with rich
    structured entries (title, category, attack_class, tags, indicators,
    probable_cause, remediation, severity_hint) covering HDFS/distributed
    systems, the 6 XGBoost attack classes, Linux/host security, and web/OWASP.
  * Each entry is embedded from a composite text (title + indicators + cause +
    tags) for stronger semantic matching.
  * retrieve() is ATTACK-TYPE-AWARE: when the XGBoost classifier predicts a
    concrete class, entries of that class get a relevance boost.
  * retrieve_structured() returns the matched entries as dicts (used by the
    dashboard inspector); retrieve() returns a formatted string for the prompt.

Fully offline. Falls back to a small built-in KB if the JSON is missing.
"""
import os
import json
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

_encoder = None
_index = None
_entries: list[dict] = []

_KB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.json")

# Minimal fallback so retrieval never hard-fails if the JSON is unavailable.
_FALLBACK = [
    {"id": "fallback", "title": "Anomalie détectée", "category": "generic",
     "attack_class": None, "tags": ["anomaly"],
     "indicators": "Comportement déviant détecté dans les logs.",
     "probable_cause": "Cause indéterminée — investigation manuelle requise.",
     "remediation": ["Examiner les logs bruts", "Corréler avec les changements récents"],
     "severity_hint": "Moyenne"},
]

# Boost added to an entry's cosine similarity when its attack_class matches the
# predicted class (the 5 concrete classes only — 'Unknown' is too broad to bias).
_CLASS_BOOST = 0.35
_CONCRETE_CLASSES = {"BruteForce", "PortScan", "AppError500", "AuthFailureBurst", "ServiceCrash"}


def _embed_text(e: dict) -> str:
    tags = " ".join(e.get("tags", []))
    return (f"{e.get('title','')}. {e.get('indicators','')} "
            f"{e.get('probable_cause','')} {tags}")


def _load_kb() -> list[dict]:
    try:
        with open(_KB_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            return data
    except Exception as ex:
        print(f"[RAG] KB load failed ({ex}); using fallback")
    return _FALLBACK


def _init():
    global _encoder, _index, _entries
    if _encoder is not None:
        return
    _encoder = SentenceTransformer("all-MiniLM-L6-v2")
    _entries = _load_kb()
    texts = [_embed_text(e) for e in _entries]
    emb = _encoder.encode(texts, convert_to_numpy=True).astype(np.float32)
    faiss.normalize_L2(emb)
    _index = faiss.IndexFlatIP(emb.shape[1])
    _index.add(emb)
    print(f"[RAG] Knowledge base chargee: {len(_entries)} entrees structurees")


def retrieve_structured(query: str, top_k: int = 3, attack_type: str | None = None) -> list[dict]:
    """Return the top_k matching KB entries (dicts), attack-type-aware."""
    _init()
    if not _entries:
        return []
    # Enrich the query embedding with the predicted class for better matching.
    q_text = f"{attack_type}. {query}" if attack_type and attack_type in _CONCRETE_CLASSES else query
    q = _encoder.encode([q_text], convert_to_numpy=True).astype(np.float32)
    faiss.normalize_L2(q)
    # Score ALL entries, then re-rank with the class boost.
    sims, idxs = _index.search(q, len(_entries))
    sims, idxs = sims[0], idxs[0]
    scored = []
    bias = attack_type in _CONCRETE_CLASSES if attack_type else False
    for sim, i in zip(sims, idxs):
        e = _entries[int(i)]
        score = float(sim)
        if bias and e.get("attack_class") == attack_type:
            score += _CLASS_BOOST
        scored.append((score, e))
    scored.sort(key=lambda t: t[0], reverse=True)
    out = []
    for score, e in scored[:top_k]:
        item = dict(e)
        item["_score"] = round(score, 4)
        out.append(item)
    return out


def format_context(hits: list[dict]) -> str:
    """Render structured KB hits into a context string for the LLM prompt."""
    if not hits:
        return ""
    blocks = []
    for e in hits:
        rem = e.get("remediation", [])
        rem_txt = " ; ".join(rem) if isinstance(rem, list) else str(rem)
        blocks.append(
            f"- [{e.get('title','?')}] (sévérité typique: {e.get('severity_hint','?')})\n"
            f"  Indicateurs: {e.get('indicators','')}\n"
            f"  Cause probable: {e.get('probable_cause','')}\n"
            f"  Remédiation: {rem_txt}"
        )
    return "\n".join(blocks)


# Keys kept when persisting a hit alongside an anomaly (for the dashboard).
_PERSIST_KEYS = ("title", "category", "attack_class", "severity_hint",
                 "indicators", "probable_cause", "remediation", "_score")


def slim_hits(hits: list[dict]) -> list[dict]:
    """Trim KB hits to the fields the dashboard inspector needs."""
    return [{k: h.get(k) for k in _PERSIST_KEYS} for h in hits]


def retrieve(query: str, top_k: int = 3, attack_type: str | None = None) -> str:
    """Formatted context string for the LLM prompt (backward compatible)."""
    return format_context(retrieve_structured(query, top_k=top_k, attack_type=attack_type))
