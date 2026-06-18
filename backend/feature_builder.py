from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable, Optional

import numpy as np

from weak_labels import (
    RE_ANY_IPV4,
    RE_AUTH_FAIL,
    RE_CRASH,
    RE_DST_PORT_IPCOLON,
    RE_DST_PORT_LABELED,
    RE_HTTP_5XX,
    RE_PORT_SCAN_HINT,
    RE_SRC_IP,
    _distinct_dst_ports,
)


RE_HTTP_4XX = re.compile(r"(\"[A-Z]+\s+\S+\s+HTTP/\d+\.\d+\"\s+4\d{2}\b|status[=:]\s*4\d{2}|HTTP\s*4\d{2})", re.IGNORECASE)
RE_HTTP_2XX = re.compile(r"(\"[A-Z]+\s+\S+\s+HTTP/\d+\.\d+\"\s+2\d{2}\b|status[=:]\s*2\d{2})", re.IGNORECASE)
RE_HTTP_METHOD = re.compile(r"\"([A-Z]{3,7})\s+\S+\s+HTTP/", re.IGNORECASE)
RE_USER = re.compile(r"(?:for|user)\s+(\w+)\s+from", re.IGNORECASE)
RE_ACCEPTED = re.compile(r"Accepted (?:publickey|password)", re.IGNORECASE)
RE_SUDO = re.compile(r"\bsudo\b", re.IGNORECASE)
RE_SEGFAULT = re.compile(r"segfault|status=\d+/SEGV", re.IGNORECASE)
RE_OOM = re.compile(r"out of memory|oom[_ -]?killer|killed process", re.IGNORECASE)
RE_KERNEL_PANIC = re.compile(r"kernel panic", re.IGNORECASE)
RE_SYSTEMD_FAIL = re.compile(r"systemd\[\d+\]:.*(?:failed|main process exited)", re.IGNORECASE)


CANONICAL_SOURCES = ("syslog", "sshd", "hdfs", "nginx", "kernel", "auth")


def _count(pat: re.Pattern, lines: Iterable[str]) -> int:
    return sum(1 for line in lines if pat.search(line))


def _distinct(pat: re.Pattern, lines: Iterable[str], group: int = 1) -> set[str]:
    out: set[str] = set()
    for line in lines:
        for m in pat.finditer(line):
            out.add(m.group(group))
    return out


def _distinct_methods(lines: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for line in lines:
        for m in RE_HTTP_METHOD.finditer(line):
            out.add(m.group(1).upper())
    return out


def _template_entropy(ids: list[int]) -> float:
    if not ids:
        return 0.0
    n = len(ids)
    counts = Counter(ids)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def _max_run_length(ids: list[int]) -> int:
    if not ids:
        return 0
    best = cur = 1
    for i in range(1, len(ids)):
        if ids[i] == ids[i - 1]:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


FEATURE_NAMES: list[str] = [
    "failed_auth_count",
    "accepted_login_count",
    "distinct_src_ips",
    "distinct_dst_ports",
    "distinct_users",
    "http_5xx_count",
    "http_4xx_count",
    "http_2xx_count",
    "http_method_diversity",
    "sudo_count",
    "kernel_panic_flag",
    "oom_flag",
    "segfault_flag",
    "systemd_fail_flag",
    "port_scan_hint_flag",
    "crash_any_flag",
    "unique_template_count",
    "template_entropy",
    "max_template_run_length",
    "novel_template_flag",
    "anomaly_score",
    "lstm_score",
] + [f"source_{s}" for s in CANONICAL_SOURCES]


def build_features(
    raw_logs: list[str],
    *,
    source_type: str = "syslog",
    template_ids: Optional[list[int]] = None,
    anomaly_score: float = 0.0,
    lstm_score: float = 0.0,
    novel_template: bool = False,
) -> np.ndarray:
    template_ids = template_ids or []
    feats: dict[str, float] = {
        "failed_auth_count": _count(RE_AUTH_FAIL, raw_logs),
        "accepted_login_count": _count(RE_ACCEPTED, raw_logs),
        "distinct_src_ips": len(_distinct(RE_SRC_IP, raw_logs)),
        "distinct_dst_ports": len(_distinct_dst_ports(raw_logs)),
        "distinct_users": len(_distinct(RE_USER, raw_logs)),
        "http_5xx_count": _count(RE_HTTP_5XX, raw_logs),
        "http_4xx_count": _count(RE_HTTP_4XX, raw_logs),
        "http_2xx_count": _count(RE_HTTP_2XX, raw_logs),
        "http_method_diversity": len(_distinct_methods(raw_logs)),
        "sudo_count": _count(RE_SUDO, raw_logs),
        "kernel_panic_flag": float(_count(RE_KERNEL_PANIC, raw_logs) >= 1),
        "oom_flag": float(_count(RE_OOM, raw_logs) >= 1),
        "segfault_flag": float(_count(RE_SEGFAULT, raw_logs) >= 1),
        "systemd_fail_flag": float(_count(RE_SYSTEMD_FAIL, raw_logs) >= 1),
        "port_scan_hint_flag": float(_count(RE_PORT_SCAN_HINT, raw_logs) >= 1),
        "crash_any_flag": float(_count(RE_CRASH, raw_logs) >= 1),
        "unique_template_count": float(len(set(template_ids))),
        "template_entropy": _template_entropy(template_ids),
        "max_template_run_length": float(_max_run_length(template_ids)),
        "novel_template_flag": float(bool(novel_template)),
        "anomaly_score": float(anomaly_score),
        "lstm_score": float(lstm_score),
    }
    src = source_type if source_type in CANONICAL_SOURCES else "syslog"
    for s in CANONICAL_SOURCES:
        feats[f"source_{s}"] = float(s == src)
    return np.array([feats[n] for n in FEATURE_NAMES], dtype=np.float32)
