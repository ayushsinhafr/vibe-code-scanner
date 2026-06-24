"""
Basic tests for the VibeScan backend.
Run with: pytest tests/ -v
"""
import json
import pytest
from scoring import compute_score
from language_detector import detect_language


# ── Scoring Tests ────────────────────────────────────────────────────

class TestScoring:
    def test_clean_code_score_100(self):
        """No findings should produce a perfect score."""
        result = compute_score([])
        assert result["score"] == 100
        assert result["grade"] == "A"
        assert result["label"] == "Excellent"

    def test_single_high_deducts_18(self):
        """A single HIGH finding deducts 18 points."""
        findings = [{"severity": "ERROR"}]
        result = compute_score(findings)
        assert result["score"] == 82
        assert result["severity_counts"]["HIGH"] == 1

    def test_single_medium_deducts_8(self):
        """A single MEDIUM finding deducts 8 points."""
        findings = [{"severity": "WARNING"}]
        result = compute_score(findings)
        assert result["score"] == 92
        assert result["severity_counts"]["MEDIUM"] == 1

    def test_score_floors_at_zero(self):
        """Score should never go below 0."""
        findings = [{"severity": "ERROR"}] * 10  # 10 × 18 = 180 penalty
        result = compute_score(findings)
        assert result["score"] == 0
        assert result["grade"] == "F"

    def test_multiple_severities(self):
        """Mixed severity findings compute correctly."""
        findings = [
            {"severity": "ERROR"},      # -18
            {"severity": "WARNING"},    # -8
            {"severity": "INFO"},       # -1
        ]
        result = compute_score(findings)
        assert result["score"] == 73  # 100 - 18 - 8 - 1
        assert result["grade"] == "C"

    def test_grade_thresholds(self):
        """Grade boundaries are correct."""
        assert compute_score([])["grade"] == "A"  # 100
        
        # Score 75 → B
        findings_b = [{"severity": "ERROR"}]  # 82 → B
        assert compute_score(findings_b)["grade"] == "B"
        
        # Score < 20 → F
        findings_f = [{"severity": "ERROR"}] * 6  # 100 - 108 = 0 → F
        assert compute_score(findings_f)["grade"] == "F"


# ── Language Detection Tests ─────────────────────────────────────────

class TestLanguageDetection:
    def test_detect_python(self):
        code = "import os\ndef main():\n    print('hello')"
        assert detect_language(code) == "python"

    def test_detect_javascript(self):
        code = "const x = 5;\nconsole.log(x);\nfunction hello() { return 1; }"
        assert detect_language(code) == "javascript"

    def test_detect_typescript(self):
        code = "interface User { name: string; age: number; }\nconst x: string = 'hello';"
        assert detect_language(code) == "typescript"

    def test_detect_java(self):
        code = "public class Main {\n  public static void main(String[] args) {\n    System.out.println(\"Hello\");\n  }\n}"
        assert detect_language(code) == "java"

    def test_detect_go(self):
        code = 'package main\nimport "fmt"\nfunc main() {\n    fmt.Println("Hello")\n}'
        assert detect_language(code) == "go"

    def test_detect_php(self):
        code = "<?php\n$name = 'World';\necho \"Hello $name\";"
        assert detect_language(code) == "php"

    def test_hint_overrides_detection(self):
        """Explicit hint should override heuristic detection."""
        code = "print('hello')"  # Looks like Python
        assert detect_language(code, hint="javascript") == "javascript"

    def test_extension_hint(self):
        """File extension as hint should work."""
        assert detect_language("x = 1", hint=".ts") == "typescript"
        assert detect_language("x = 1", hint="py") == "python"

    def test_empty_code_defaults_python(self):
        """Empty code should default to python."""
        assert detect_language("") == "python"


# ── Scanner Integration Test ─────────────────────────────────────────

class TestScannerBasic:
    def test_import_scanner(self):
        """Scanner module should import without errors."""
        from scanner import run_scan
        assert callable(run_scan)

    def test_import_ai_explainer(self):
        """AI explainer should import and detect key availability."""
        from ai_explainer import AI_AVAILABLE, explain_findings
        assert isinstance(AI_AVAILABLE, bool)
        assert callable(explain_findings)

    def test_empty_findings_passthrough(self):
        """Empty findings list should return empty list."""
        from ai_explainer import explain_findings
        assert explain_findings([]) == []

    def test_default_fix_generation(self):
        """Default fix should return useful hints based on rule_id."""
        from ai_explainer import _default_fix
        
        sql_finding = {"rule_id": "sql-injection-fstring"}
        fix = _default_fix(sql_finding)
        assert "parameterized" in fix.lower()

        eval_finding = {"rule_id": "dangerous-eval"}
        fix = _default_fix(eval_finding)
        assert "eval" in fix.lower()

        md5_finding = {"rule_id": "weak-md5-hash"}
        fix = _default_fix(md5_finding)
        assert "sha256" in fix.lower() or "bcrypt" in fix.lower()
