from __future__ import annotations

import re
from typing import Iterable, Optional


CLASSES = (
    "BruteForce",
    "PortScan",
    "AppError500",
    "AuthFailureBurst",
    "ServiceCrash",
    "Unknown",
)


RE_AUTH_FAIL = re.compile(
    r"(failed password|authentication failure|invalid user|pam_unix\(\w+\): auth|access denied|"
    r"login failed|user .* not allowed)",
    re.IGNORECASE,
)
RE_SRC_IP = re.compile(r"from\s+(\d{1,3}(?:\.\d{1,3}){3})", re.IGNORECASE)
RE_ANY_IPV4 = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")
RE_DST_PORT_LABELED = re.compile(r"(?:dpt|dport|dst[_-]?port|to port)\s*[:=]?\s*(\d{2,5})", re.IGNORECASE)
RE_DST_PORT_IPCOLON = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}:(\d{2,5})\b")
RE_PORT_SCAN_HINT = re.compile(r"(syn[_ -]?scan|port[_ -]?scan|nmap|masscan|scan detected)", re.IGNORECASE)
RE_HTTP_5XX = re.compile(r"(\"[A-Z]+\s+\S+\s+HTTP/\d+\.\d+\"\s+5\d{2}\b|status[=:]\s*5\d{2}|HTTP\s*5\d{2}|"
                         r"\b5\d{2}\s+Internal Server Error|Bad Gateway|Service Unavailable|Gateway Timeout)",
                         re.IGNORECASE)
RE_CRASH = re.compile(
    r"(kernel panic|oom[_ -]?killer|out of memory|segfault|core dumped|killed process|"
    r"cannot allocate memory|disk full|no space left|service .* failed|daemon died|"
    r"systemd\[\d+\]: .* failed|fatal error|main process exited, code=killed|"
    r"status=\d+/SEGV|status=\d+/ABRT|status=\d+/KILL|exitcode=)",
    re.IGNORECASE,
)


BRUTE_FORCE_MIN = 4
PORT_SCAN_MIN_DISTINCT_PORTS = 5


def _count_matches(pat: re.Pattern, lines: Iterable[str]) -> int:
    return sum(1 for line in lines if pat.search(line))


def _distinct(pat: re.Pattern, lines: Iterable[str], group: int = 1) -> set[str]:
    out: set[str] = set()
    for line in lines:
        for m in pat.finditer(line):
            out.add(m.group(group))
    return out


def label_service_crash(lines: list[str]) -> bool:
    return _count_matches(RE_CRASH, lines) >= 1


def label_app_error_500(lines: list[str]) -> bool:
    return _count_matches(RE_HTTP_5XX, lines) >= 1


def label_brute_force(lines: list[str]) -> bool:
    auth_fail_count = _count_matches(RE_AUTH_FAIL, lines)
    return auth_fail_count >= BRUTE_FORCE_MIN


def _distinct_dst_ports(lines: list[str]) -> set[str]:
    ports: set[str] = set()
    for line in lines:
        for m in RE_DST_PORT_LABELED.finditer(line):
            ports.add(m.group(1))
        for m in RE_DST_PORT_IPCOLON.finditer(line):
            ports.add(m.group(1))
    return ports


def label_port_scan(lines: list[str]) -> bool:
    if _count_matches(RE_PORT_SCAN_HINT, lines) >= 1:
        return True
    return len(_distinct_dst_ports(lines)) >= PORT_SCAN_MIN_DISTINCT_PORTS


def label_auth_failure_burst(lines: list[str]) -> bool:
    auth_fail_count = _count_matches(RE_AUTH_FAIL, lines)
    return 1 <= auth_fail_count < BRUTE_FORCE_MIN


def label_window(raw_logs: list[str], source_type: Optional[str] = None) -> str:
    if label_service_crash(raw_logs):
        return "ServiceCrash"
    if label_app_error_500(raw_logs):
        return "AppError500"
    if label_brute_force(raw_logs):
        return "BruteForce"
    if label_port_scan(raw_logs):
        return "PortScan"
    if label_auth_failure_burst(raw_logs):
        return "AuthFailureBurst"
    return "Unknown"
