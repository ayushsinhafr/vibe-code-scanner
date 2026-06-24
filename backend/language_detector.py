"""
Heuristic language detector for code snippets.
Used when user doesn't explicitly specify the language.
"""

import re

# Heuristic keyword/pattern signatures per language
LANGUAGE_SIGNATURES = {
    "python": [
        r"^\s*def\s+\w+\s*\(",
        r"^\s*import\s+\w+",
        r"^\s*from\s+\w+\s+import",
        r"^\s*class\s+\w+[\(:]",
        r"print\s*\(",
        r"if __name__\s*==\s*['\"]__main__['\"]",
        r"\.py\b",
    ],
    "javascript": [
        r"const\s+\w+\s*=",
        r"let\s+\w+\s*=",
        r"var\s+\w+\s*=",
        r"function\s+\w+\s*\(",
        r"=>\s*{",
        r"console\.log\s*\(",
        r"require\s*\(",
        r"module\.exports",
        r"document\.",
        r"window\.",
    ],
    "typescript": [
        r":\s*(string|number|boolean|void|any|never)\b",
        r"interface\s+\w+\s*{",
        r"type\s+\w+\s*=",
        r"<[A-Z]\w*>",
        r"as\s+(string|number|boolean|any)\b",
        r"import\s+.*\s+from\s+['\"]",
    ],
    "java": [
        r"public\s+(static\s+)?class\s+\w+",
        r"public\s+static\s+void\s+main",
        r"System\.out\.print",
        r"import\s+java\.",
        r"@Override",
        r"new\s+\w+\(",
        r"throws\s+\w+",
    ],
    "go": [
        r"^package\s+\w+",
        r"^import\s+\(",
        r"func\s+\w+\s*\(",
        r":=\s",
        r"fmt\.Print",
        r"go\s+func",
    ],
    "php": [
        r"<\?php",
        r"\$\w+\s*=",
        r"echo\s+",
        r"->",
        r"mysqli_",
        r"PDO::",
    ],
}

SUPPORTED_LANGUAGES = ["python", "javascript", "typescript", "java", "go", "php"]

# File extension → language map
EXTENSION_MAP = {
    "py": "python",
    "js": "javascript",
    "mjs": "javascript",
    "cjs": "javascript",
    "ts": "typescript",
    "tsx": "typescript",
    "jsx": "javascript",
    "java": "java",
    "go": "go",
    "php": "php",
}


def detect_language(code: str, hint: str = "") -> str:
    """
    Detect programming language from a code snippet.
    - hint: optional language name or file extension from the user
    Returns a language string (e.g. 'python', 'javascript')
    """
    if hint:
        hint_lower = hint.lower().strip(".")
        # Check if hint is a known extension
        if hint_lower in EXTENSION_MAP:
            return EXTENSION_MAP[hint_lower]
        # Check if hint is a direct language name
        if hint_lower in SUPPORTED_LANGUAGES:
            return hint_lower

    # Score each language based on pattern matches
    scores = {lang: 0 for lang in LANGUAGE_SIGNATURES}
    for lang, patterns in LANGUAGE_SIGNATURES.items():
        for pattern in patterns:
            matches = re.findall(pattern, code, re.MULTILINE)
            scores[lang] += len(matches)

    # TypeScript check: if it looks like both JS and TS, prefer TS
    if scores["typescript"] > 0 and scores["javascript"] > 0:
        scores["javascript"] = 0  # TS wins

    best_lang = max(scores, key=scores.get)
    if scores[best_lang] == 0:
        return "python"  # Safe default

    return best_lang
