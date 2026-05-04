import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

_encoder   = None
_index     = None
_documents = []

KB = [
    "SSH brute-force: multiple failed login attempts from same IP. Fix: block IP with fail2ban, enforce key-only auth.",
    "Port scan: sequential connections to multiple ports. Fix: firewall rules, enable IDS.",
    "Privilege escalation: unexpected sudo or setuid. Fix: review sudoers, audit privileged commands.",
    "SQL injection or path traversal: anomalous HTTP requests. Fix: WAF rules, patch application.",
    "Denial of Service: high request rate from single source. Fix: rate limiting, CDN protection.",
    "Malware: unexpected process from unusual parent or /tmp. Fix: isolate host, run antivirus.",
    "Data exfiltration: large outbound transfer to unknown IP. Fix: block IP, investigate process.",
    "Log tampering: log files modified or deleted. Fix: restore backup, investigate access.",
    "Fail2ban banned IP after repeated SSH authentication failures.",
    "UFW blocked incoming connection on port 22 from external IP.",
    "Multiple HDFS block replication failures indicating storage anomaly.",
    "Nginx 500 errors loop indicating backend application crash.",
]

def _init():
    global _encoder, _index, _documents
    if _encoder is None:
        _encoder   = SentenceTransformer("all-MiniLM-L6-v2")
        _documents = KB
        emb        = _encoder.encode(_documents, convert_to_numpy=True).astype(np.float32)
        faiss.normalize_L2(emb)
        _index     = faiss.IndexFlatIP(emb.shape[1])
        _index.add(emb)

def retrieve(query: str, top_k: int = 3) -> str:
    _init()
    q = _encoder.encode([query], convert_to_numpy=True).astype(np.float32)
    faiss.normalize_L2(q)
    _, idx = _index.search(q, top_k)
    return "\n".join(f"- {_documents[i]}" for i in idx[0] if i < len(_documents))
