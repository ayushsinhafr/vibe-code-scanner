import os
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from groq import Groq
import logging

# Try to import RAG retriever
try:
    from rag.retriever import get_relevant_context
    RAG_AVAILABLE = True
except ImportError:
    RAG_AVAILABLE = False
    get_relevant_context = None

logger = logging.getLogger(__name__)

# ── API Key ────────────────────────────────────────────────────────────────
# Set your Groq API key in the environment:
#   Windows PowerShell: $env:GROQ_API_KEY="your-key-here"
#   Linux/Mac:          export GROQ_API_KEY="your-key-here"
# Get a FREE key at: https://console.groq.com/keys
# ──────────────────────────────────────────────────────────────────────────

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
AI_AVAILABLE = bool(GROQ_API_KEY)

if AI_AVAILABLE:
    _client = Groq(api_key=GROQ_API_KEY)
else:
    _client = None


def explain_findings(findings: list) -> list:
    """
    Enrich each finding with:
      - plain_english: Why it's dangerous (simple terms)
      - fix_suggestion: Concrete, copy-paste-ready fixed code
    Returns the enriched list.
    """
    if not findings:
        return findings

    if not AI_AVAILABLE:
        # Graceful fallback — return findings with the semgrep message as explanation
        return [
            {
                **f,
                "plain_english": f.get("message", "See rule message above."),
                "fix_suggestion": _default_fix(f),
                "ai_status": "no_key",
            }
            for f in findings
        ]

    def _enrich_finding(finding):
        """Enrich a single finding (runs in thread pool)."""
        try:
            plain_english, fix_suggestion = _call_llm(finding)
            return {
                **finding,
                "plain_english": plain_english,
                "fix_suggestion": fix_suggestion,
                "ai_status": "ok",
            }
        except Exception as e:
            logger.error(f"AI enrichment failed for {finding.get('rule_id')}: {e}")
            return {
                **finding,
                "plain_english": finding.get("message", "See rule message above."),
                "fix_suggestion": _default_fix(finding),
                "ai_status": "error",
            }

    # Parallel AI calls — max 5 concurrent (Groq free tier: 30 RPM)
    with ThreadPoolExecutor(max_workers=5) as executor:
        enriched = list(executor.map(_enrich_finding, findings))
    return enriched


def _call_llm(finding: dict) -> tuple[str, str]:
    """Call Groq LLM to explain a single finding with RAG context if available."""
    rule = finding.get("rule_id", "unknown")
    message = finding.get("message", "")
    severity = finding.get("severity_label", finding.get("severity", "UNKNOWN"))
    code_snippet = finding.get("code_snippet", "")
    language = finding.get("language", "python")
    owasp = finding.get("owasp_category", "")

    # Try to get RAG context
    rag_context = ""
    if RAG_AVAILABLE and get_relevant_context:
        try:
            # Build query from finding details
            query = f"{rule} {owasp} {code_snippet}"
            rag_context = get_relevant_context(query, n_results=3)
            if rag_context:
                logger.info(f"[RAG] Retrieved context for {rule}")
        except Exception as e:
            logger.warning(f"[RAG] Failed to retrieve context: {e}")
            rag_context = ""

    # Build prompt with or without RAG context
    if rag_context:
        prompt = f"""You are a senior application security engineer. 
Use the following OWASP knowledge base context to provide grounded, specific advice:

=== OWASP KNOWLEDGE BASE CONTEXT ===
{rag_context}
=== END CONTEXT ===

A code security scan detected the following vulnerability:

- Rule ID: {rule}
- Severity: {severity}
- OWASP Category: {owasp}
- Language: {language}
- Issue: {message}
- Vulnerable code: {code_snippet if code_snippet else "N/A"}

Using the knowledge base context above, respond ONLY with a valid JSON object (no markdown, no extra text):
{{
  "plain_english": "2-3 sentences explaining WHY this is dangerous and what an attacker could do. Reference the CVE examples or patterns from the knowledge base. Write for a non-security audience.",
  "fix_suggestion": "The corrected code snippet that fixes this specific vulnerability, based on the secure patterns from the knowledge base. Include only the fixed code, no explanation."
}}"""
    else:
        # Fallback prompt if RAG unavailable
        prompt = f"""You are a senior application security engineer. 
A code security scan detected the following vulnerability:

- Rule ID: {rule}
- Severity: {severity}
- OWASP Category: {owasp}
- Language: {language}
- Issue: {message}
- Vulnerable code: {code_snippet if code_snippet else "N/A"}

Respond ONLY with a valid JSON object (no markdown, no extra text):
{{
  "plain_english": "2-3 sentences explaining WHY this is dangerous and what an attacker could do. Write for a non-security audience.",
  "fix_suggestion": "The corrected code snippet that fixes this specific vulnerability. Include only the fixed code, no explanation."
}}"""

    try:
        response = _client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        text = response.choices[0].message.content.strip()

        # Strip markdown fences if present
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1])

        data = json.loads(text)
        plain = data.get("plain_english", message)
        fix = data.get("fix_suggestion", "")
        return plain, fix

    except json.JSONDecodeError:
        # Model returned non-JSON — extract what we can
        return message, _default_fix(finding)
    except Exception as e:
        error_msg = str(e)
        if "API_KEY_INVALID" in error_msg or "API key not valid" in error_msg or "invalid_api_key" in error_msg:
            return message, "⚠ Invalid Groq API key. Check your GROQ_API_KEY environment variable."
        return message, _default_fix(finding)


def _default_fix(finding: dict) -> str:
    """Generate a basic fix hint based on rule ID when AI is unavailable."""
    rule = finding.get("rule_id", "").lower()
    fixes = {
        "sql": "Use parameterized queries: cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))",
        "eval": "Remove eval(). Parse/validate input explicitly instead.",
        "exec": "Remove exec(). Use safer alternatives specific to your use case.",
        "pickle": "Use json.loads() instead of pickle.loads() for untrusted data.",
        "md5": "Replace hashlib.md5() with hashlib.sha256() or use bcrypt for passwords.",
        "sha1": "Replace hashlib.sha1() with hashlib.sha256() or better.",
        "password": "Use environment variables: import os; key = os.getenv('SECRET_KEY')",
        "secret": "Use environment variables: import os; key = os.getenv('SECRET_KEY')",
        "debug": "Set debug=False in production: app.run(debug=False)",
        "random": "Use the secrets module: import secrets; token = secrets.token_hex(32)",
        "xss": "Sanitize output. Use textContent instead of innerHTML. Use DOMPurify for HTML.",
        "innerhtml": "Replace innerHTML with textContent, or sanitize with DOMPurify.sanitize(input)",
        "cors": "Restrict CORS to specific domains instead of wildcard *",
    }
    for keyword, fix in fixes.items():
        if keyword in rule:
            return fix
    return "Review OWASP guidelines for this vulnerability type: https://owasp.org/Top10/"
