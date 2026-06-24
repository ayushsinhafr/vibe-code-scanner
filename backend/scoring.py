"""
CVSS-inspired security scoring engine.
Produces a 0-100 score where 100 = perfectly clean code.
"""

# Penalty weights per severity level
SEVERITY_WEIGHTS = {
    "CRITICAL": 25,
    "ERROR": 18,    # Semgrep uses ERROR for high severity
    "HIGH": 18,
    "WARNING": 8,   # Semgrep uses WARNING for medium severity
    "MEDIUM": 8,
    "LOW": 3,
    "INFO": 1,
}

# Grade thresholds
GRADE_THRESHOLDS = [
    (90, "A", "Excellent", "#00ff88"),
    (75, "B", "Good", "#88ff00"),
    (60, "C", "Fair", "#ffcc00"),
    (40, "D", "Poor", "#ff8800"),
    (20, "E", "Critical Risk", "#ff4400"),
    (0,  "F", "Dangerous — Do Not Deploy", "#ff0000"),
]


def compute_score(findings: list) -> dict:
    """
    Compute overall security score from a list of findings.
    Returns: { score, grade, label, color, severity_counts }
    """
    severity_counts = {
        "CRITICAL": 0,
        "HIGH": 0,
        "MEDIUM": 0,
        "LOW": 0,
        "INFO": 0,
    }

    total_penalty = 0

    for f in findings:
        raw_severity = f.get("severity", "LOW").upper()

        # Normalize Semgrep's ERROR/WARNING to HIGH/MEDIUM
        normalized = _normalize_severity(raw_severity)

        # Update counts
        if normalized in severity_counts:
            severity_counts[normalized] += 1
        else:
            severity_counts["LOW"] += 1

        # Add weighted penalty
        weight = SEVERITY_WEIGHTS.get(raw_severity, SEVERITY_WEIGHTS["LOW"])
        total_penalty += weight

    # Score: start at 100, subtract penalties (floor at 0)
    score = max(0, 100 - total_penalty)

    # Determine grade
    grade, label, color = _get_grade(score)

    return {
        "score": score,
        "grade": grade,
        "label": label,
        "color": color,
        "severity_counts": severity_counts,
        "total_findings": len(findings),
    }


def _normalize_severity(raw: str) -> str:
    """Map Semgrep severity names to standard levels."""
    mapping = {
        "ERROR": "HIGH",
        "WARNING": "MEDIUM",
        "INFO": "LOW",
        "CRITICAL": "CRITICAL",
        "HIGH": "HIGH",
        "MEDIUM": "MEDIUM",
        "LOW": "LOW",
    }
    return mapping.get(raw, "LOW")


def _get_grade(score: int) -> tuple[str, str, str]:
    for threshold, grade, label, color in GRADE_THRESHOLDS:
        if score >= threshold:
            return grade, label, color
    return "F", "Dangerous — Do Not Deploy", "#ff0000"
