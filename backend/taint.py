import ast
import re


def taint_findings(code: str, language: str, *, file_path: str | None = None) -> list[dict]:
    if language == "python":
        return _python_taint(code, file_path=file_path)
    if language in {"javascript", "typescript"}:
        return _js_taint(code, file_path=file_path)
    return []


# ---------------- Python (ast) ----------------

_SOURCES_PY_CALLS = {
    "input",
}


def _python_taint(code: str, *, file_path: str | None) -> list[dict]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    tainted: set[str] = set()
    findings: list[dict] = []

    class V(ast.NodeVisitor):
        def visit_Assign(self, node: ast.Assign):
            # var = input() or var = request.args.get(...)
            is_source = _is_python_source(node.value)
            if is_source:
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        tainted.add(t.id)
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call):
            # sink(var)
            sink = _python_sink_name(node)
            if sink and any(_expr_is_tainted(a, tainted) for a in node.args):
                findings.append(_mk(
                    rule_id=f"taint-{sink}",
                    severity="ERROR",
                    severity_label="HIGH",
                    owasp_category="A03 — Injection",
                    line_start=getattr(node, "lineno", 0),
                    line_end=getattr(node, "end_lineno", getattr(node, "lineno", 0)),
                    code_snippet=_line(code, getattr(node, "lineno", 0)),
                    message=f"Taint flow: untrusted input reaches {sink}() without validation.",
                    language="python",
                    plain_english="User-controlled input appears to flow into a dangerous sink without sanitization. An attacker may be able to execute commands or inject payloads.",
                    fix_suggestion="Validate and sanitize input before use; avoid shell execution APIs; use parameterized queries for databases.",
                    file_path=file_path,
                ))
            self.generic_visit(node)

    V().visit(tree)
    return findings


def _is_python_source(expr: ast.AST) -> bool:
    # input()
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in _SOURCES_PY_CALLS:
        return True

    # request.args.get(...) / request.form.get(...)
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
        attr = expr.func
        if attr.attr == "get" and isinstance(attr.value, ast.Attribute):
            if attr.value.attr in {"args", "form", "json"} and isinstance(attr.value.value, ast.Name):
                if attr.value.value.id == "request":
                    return True

    return False


def _python_sink_name(call: ast.Call) -> str | None:
    # os.system(x), subprocess.run(x, shell=True), eval(x), exec(x)
    f = call.func
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
        if f.value.id == "os" and f.attr in {"system", "popen"}:
            return f"os.{f.attr}"
        if f.value.id == "subprocess" and f.attr in {"run", "call", "Popen"}:
            return f"subprocess.{f.attr}"

    if isinstance(f, ast.Name) and f.id in {"eval", "exec"}:
        return f.id

    return None


def _expr_is_tainted(expr: ast.AST, tainted: set[str]) -> bool:
    if isinstance(expr, ast.Name):
        return expr.id in tainted
    if isinstance(expr, ast.BinOp):
        return _expr_is_tainted(expr.left, tainted) or _expr_is_tainted(expr.right, tainted)
    if isinstance(expr, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) and _expr_is_tainted(v.value, tainted) for v in expr.values)
    return False


# ---------------- JS/TS (heuristic) ----------------

_JS_SOURCE = re.compile(r"\b(req\.(query|body|params)|request\.(query|body|params))\b")


def _js_taint(code: str, *, file_path: str | None) -> list[dict]:
    findings: list[dict] = []
    if not _JS_SOURCE.search(code):
        return findings

    sinks = [
        (re.compile(r"\beval\s*\("), "eval"),
        (re.compile(r"\bFunction\s*\("), "Function"),
        (re.compile(r"child_process\.(exec|execSync)\s*\("), "child_process.exec"),
    ]

    lines = code.splitlines()
    for i, line in enumerate(lines, start=1):
        for rx, name in sinks:
            if rx.search(line):
                findings.append(_mk(
                    rule_id=f"taint-{name}",
                    severity="ERROR",
                    severity_label="HIGH",
                    owasp_category="A03 — Injection",
                    line_start=i,
                    line_end=i,
                    code_snippet=line.strip(),
                    message=f"Potential taint flow: request data present and {name}() used.",
                    language="javascript",
                    plain_english="This code appears to combine user-controlled request data with a dangerous execution API. An attacker could inject payloads.",
                    fix_suggestion="Avoid dynamic code execution. Validate/whitelist inputs; use safe APIs and parameterized queries.",
                    file_path=file_path,
                ))
    return findings


def _line(code: str, lineno: int) -> str:
    if lineno <= 0:
        return ""
    lines = code.splitlines()
    if 1 <= lineno <= len(lines):
        return lines[lineno - 1].strip()
    return ""


def _mk(**kwargs) -> dict:
    return {
        "rule_id": kwargs["rule_id"],
        "severity": kwargs["severity"],
        "severity_label": kwargs["severity_label"],
        "owasp_category": kwargs["owasp_category"],
        "line_start": kwargs["line_start"],
        "line_end": kwargs["line_end"],
        "code_snippet": kwargs["code_snippet"],
        "message": kwargs["message"],
        "language": kwargs["language"],
        "plain_english": kwargs["plain_english"],
        "fix_suggestion": kwargs["fix_suggestion"],
        "file_path": kwargs.get("file_path"),
    }
