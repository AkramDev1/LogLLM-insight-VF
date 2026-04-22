import re
from datetime import datetime

# Patterns à anonymiser avant envoi au LLM
IP_PATTERN = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
USER_PATTERN = re.compile(r'(?:for|user)\s+(\w+)', re.IGNORECASE)
HOST_PATTERN = re.compile(r'\b(?:[a-zA-Z0-9-]+\.){2,}[a-zA-Z]{2,}\b')
TIMESTAMP_PATTERNS = [
    re.compile(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?'),
    re.compile(r'\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}'),
    re.compile(r'\d{6}\s+\d{6}'),
]

def clean_log_line(line: str) -> str:
    """Nettoie une ligne de log brute."""
    line = line.strip()
    for pattern in TIMESTAMP_PATTERNS:
        line = pattern.sub('<TIMESTAMP>', line)
    return line

def anonymize_log_line(line: str) -> str:
    """Anonymise une ligne avant envoi au LLM."""
    line = IP_PATTERN.sub('<IP>', line)
    line = HOST_PATTERN.sub('<HOST>', line)
    line = USER_PATTERN.sub(lambda m: m.group(0).replace(m.group(1), '<USER>'), line)
    return line

def normalize_log(line: str) -> str:
    """Nettoyage + normalisation complète."""
    line = clean_log_line(line)
    # Remplacement des valeurs dynamiques par des tokens génériques
    line = re.sub(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', '<IP>', line)
    line = re.sub(r'port\s+\d+', 'port <PORT>', line, flags=re.IGNORECASE)
    line = re.sub(r'pid\s*[=:]\s*\d+', 'pid=<PID>', line, flags=re.IGNORECASE)
    line = re.sub(r'\b\d{10,}\b', '<ID>', line)
    return line