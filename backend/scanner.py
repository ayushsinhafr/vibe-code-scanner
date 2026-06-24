import subprocess
import json
import os
import re

RULES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules")

# Map language → rules file
RULES_MAP = {
    "python": os.path.join(RULES_DIR, "python_rules.yaml"),
    "javascript": os.path.join(RULES_DIR, "js_rules.yaml"),
    "typescript": os.path.join(RULES_DIR, "js_rules.yaml"),  # shared JS/TS rules
    "java": None,   # fallback to auto
    "go": None,     # fallback to auto
    "php": None,    # fallback to auto
}

# Extension per language for temp file creation
EXT_MAP = {
    "python": "py",
    "javascript": "js",
    "typescript": "ts",
    "java": "java",
    "go": "go",
    "php": "php",
}

# OWASP category mapping based on rule name keywords
OWASP_MAP = {
    "sql": "A03 — Injection",
    "injection": "A03 — Injection",
    "eval": "A03 — Injection",
    "exec": "A03 — Injection",
    "command": "A03 — Injection",
    "xss": "A03 — Injection",
    "innerHTML": "A03 — Injection",
    "password": "A07 — Auth Failures",
    "secret": "A07 — Auth Failures",
    "hardcoded": "A07 — Auth Failures",
    "auth": "A01 — Broken Access Control",
    "md5": "A02 — Cryptographic Failures",
    "sha1": "A02 — Cryptographic Failures",
    "crypto": "A02 — Cryptographic Failures",
    "hash": "A02 — Cryptographic Failures",
    "pickle": "A08 — Data Integrity Failures",
    "deserializ": "A08 — Data Integrity Failures",
    "debug": "A05 — Security Misconfiguration",
    "cors": "A05 — Security Misconfiguration",
    "random": "A02 — Cryptographic Failures",
    "ssrf": "A10 — SSRF",
    "path": "A05 — Security Misconfiguration",
    "prototype": "A03 — Injection",
}


def _map_owasp(rule_id: str, message: str) -> str:
    combined = (rule_id + " " + message).lower()
    for keyword, category in OWASP_MAP.items():
        if keyword in combined:
            return category
    return "A05 — Security Misconfiguration"


def _normalize_severity(raw: str) -> str:
    mapping = {
        "ERROR": "HIGH",
        "WARNING": "MEDIUM",
        "INFO": "LOW",
        "CRITICAL": "CRITICAL",
        "HIGH": "HIGH",
        "MEDIUM": "MEDIUM",
        "LOW": "LOW",
    }
    return mapping.get(raw.upper(), "MEDIUM")


def run_scan(file_path: str, language: str = "python") -> list:
    """
    Runs Semgrep on the given file.
    Returns a list of structured finding dicts.
    """
    abs_file_path = os.path.abspath(file_path)

    if not os.path.exists(abs_file_path):
        return [_error_finding(f"File not found: {abs_file_path}")]

    rules_file = RULES_MAP.get(language)
    if rules_file and os.path.exists(rules_file):
        config_arg = rules_file
    else:
        # Fallback: use Semgrep auto config (requires network on first run)
        config_arg = "auto"

    try:
        result = subprocess.run(
            [
                "semgrep",
                "--config", config_arg,
                abs_file_path,
                "--json",
                "--no-git-ignore",
                "--quiet",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )

        stdout = result.stdout.strip()
        if not stdout:
            return []

        return _parse_semgrep_json(stdout, language)

    except subprocess.TimeoutExpired:
        return [_error_finding("Scan timed out after 60 seconds.")]
    except FileNotFoundError:
        return [_error_finding("Semgrep is not installed. Run: pip install semgrep")]
    except Exception as e:
        return [_error_finding(f"Scan error: {str(e)}")]


def _parse_semgrep_json(raw_json: str, language: str) -> list:
    """Parse Semgrep JSON output into structured finding dicts."""
    try:
        data = json.loads(raw_json)
        results = data.get("results", [])
        errors = data.get("errors", [])

        if errors and not results:
            return [_error_finding(f"Semgrep rule error: {errors[0].get('message', 'Unknown error')}")]

        findings = []
        for r in results:
            rule_id = r.get("check_id", "unknown-rule")
            message = r.get("extra", {}).get("message", "No description available.")
            raw_severity = r.get("extra", {}).get("severity", "WARNING")
            line_start = r.get("start", {}).get("line", 0)
            line_end = r.get("end", {}).get("line", line_start)
            code_snippet = r.get("extra", {}).get("lines", "").strip()

            findings.append({
                "rule_id": rule_id,
                "severity": raw_severity,          # raw: ERROR, WARNING, etc.
                "severity_label": _normalize_severity(raw_severity),  # normalized: HIGH, MEDIUM etc.
                "owasp_category": _map_owasp(rule_id, message),
                "line_start": line_start,
                "line_end": line_end,
                "code_snippet": code_snippet,
                "message": message,
                "language": language,
                "file_path": None,
                # These will be filled by ai_explainer
                "plain_english": "",
                "fix_suggestion": "",
            })

        return findings

    except json.JSONDecodeError as e:
        return [_error_finding(f"Failed to parse scan output: {e}")]


def _error_finding(msg: str) -> dict:
    return {
        "rule_id": "scanner-error",
        "severity": "INFO",
        "severity_label": "INFO",
        "owasp_category": "N/A",
        "line_start": 0,
        "line_end": 0,
        "code_snippet": "",
        "message": msg,
        "language": "unknown",
        "plain_english": msg,
        "fix_suggestion": "",
        "is_error": True,
    }
