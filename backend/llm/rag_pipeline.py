import os
import numpy as np
import faiss
import pickle
from sentence_transformers import SentenceTransformer

_encoder = None
_index = None
_documents = []

KNOWLEDGE_BASE = [
    "SSH brute-force attack: multiple failed login attempts from the same IP in a short time window. Mitigation: block IP with fail2ban, enforce key-only authentication.",
    "Port scan detected: sequential connection attempts to multiple ports. Mitigation: configure firewall rules, enable IDS alerts.",
    "Privilege escalation attempt: unauthorized sudo usage or unexpected setuid execution. Mitigation: review sudoers, audit privileged commands.",
    "Web application attack (SQL injection, path traversal): anomalous HTTP requests with special characters. Mitigation: update WAF rules, patch application.",
    "Denial of Service: abnormally high request rate from single or multiple sources. Mitigation: rate limiting, CDN protection.",
    "Malware execution: unexpected process spawned from unusual parent, or execution from /tmp. Mitigation: isolate host, scan with antivirus.",
    "Data exfiltration: large outbound data transfer to unknown IP at unusual hours. Mitigation: block destination IP, investigate process.",
    "Log tampering: log files modified or deleted. Mitigation: restore from backup, investigate access logs.",
    "Fail2ban banned IP after repeated authentication failures on SSH service.",
    "UFW firewall blocked incoming connection on port 22 from external IP.",
]

def _init_rag():
    global _encoder, _index, _documents
    if _encoder is None:
        _encoder = SentenceTransformer("all-MiniLM-L6-v2")
        _documents = KNOWLEDGE_BASE
        embeddings = _encoder.encode(_documents, convert_to_numpy=True)
        embeddings = embeddings.astype(np.float32)
        faiss.normalize_L2(embeddings)
        _index = faiss.IndexFlatIP(embeddings.shape[1])
        _index.add(embeddings)

def retrieve_context(query: str, top_k: int = 3) -> str:
    """Récupère les documents les plus pertinents pour la requête."""
    _init_rag()
    query_vec = _encoder.encode([query], convert_to_numpy=True).astype(np.float32)
    faiss.normalize_L2(query_vec)
    scores, indices = _index.search(query_vec, top_k)
    results = [_documents[i] for i in indices[0] if i < len(_documents)]
    return "\n".join(f"- {doc}" for doc in results)