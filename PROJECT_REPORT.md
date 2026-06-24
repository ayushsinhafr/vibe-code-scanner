# 🛡 VibeScan — AI-Powered Code Security Scanner V2 (RAG Edition)

> **AI-Powered Vulnerability Detector with RAG Pipeline**
> Built by Ayush Sinha · June 2026

---

## 1. Executive Summary

VibeScan V2 is a production-grade, full-stack AI security platform that detects **OWASP Top 10 vulnerabilities** in AI-generated code. It features a complete **Retrieval-Augmented Generation (RAG) pipeline** — grounding every AI explanation in real CVE examples and OWASP documentation stored in a **ChromaDB vector database**.

The system uses a **dual-model architecture**: Google Gemini for vector embeddings (RAG retrieval) and **Groq Llama 3.3 70B** for fast, grounded text generation — avoiding rate limits while maintaining quality.

| Metric | Value |
|--------|-------|
| 72% | AI-generated code has vulnerabilities (Stanford, 2024) |
| 4 Layers | Detection pipeline (Regex → Semgrep → AST Taint → LLM+RAG) |
| 107 Chunks | OWASP knowledge base embedded in ChromaDB |
| 16 CVEs | Real-world vulnerability examples in knowledge base |
| 8 Files | OWASP A01–A10 knowledge base documents |
| 6 Languages | Python, JavaScript, TypeScript, Java, Go, PHP |
| 0 Config | No signup — paste code and scan in seconds |

---

## 2. System Architecture

### 2.1 High-Level Pipeline

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER INPUT                                   │
│           Paste Code / Upload File / GitHub URL                     │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 1: Language Detection                                        │
│  Heuristics + extension hints → Python/JS/TS/Java/Go/PHP           │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 2: Static Analysis (Semgrep)                                 │
│  Custom OWASP-mapped YAML rules (27 Python + JS/TS rules)          │
│  → Structured findings with severity, line numbers, code snippets   │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 3: AST Taint Analysis                                        │
│  Python: ast module → tracks input() / request.args → sinks        │
│  JS/TS:  regex heuristics → req.body/query → eval/exec detection   │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 4: RAG + AI Enrichment                                       │
│                                                                     │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────────────────┐  │
│  │ Gemini       │    │ ChromaDB     │    │ Groq                  │  │
│  │ Embedding    │───▶│ Vector       │───▶│ Llama 3.3 70B         │  │
│  │ (embed query)│    │ (top 3 chunks│    │ (CVE-grounded         │  │
│  │              │    │  retrieval)  │    │  explanation + fix)   │  │
│  └──────────────┘    └──────────────┘    └───────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  SCORING & DELIVERY                                                 │
│  CVSS-inspired 0-100 score → Grade A-F → JSON/PDF/Shareable Link   │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 RAG Pipeline Detail

#### Ingestion (One-Time Setup)

| Step | Action | Tool |
|------|--------|------|
| 1 | Read 8 OWASP `.txt` files from `knowledge_base/` | `ingest.py` |
| 2 | Split into ~500 char chunks with 50 char overlap | `ingest.py` |
| 3 | Embed each chunk via `gemini-embedding-001` (Google GenAI SDK) | `ingest.py` |
| 4 | Store 107 vectors in ChromaDB (cosine distance) | `ingest.py` |
| 5 | Persist to `chroma_db/` on disk | `chroma_db/` |

#### Runtime Retrieval (Every Scan)

| Step | Action | File |
|------|--------|------|
| 1 | Semgrep detects a vulnerability | `scanner.py` |
| 2 | Build query: `rule_id + owasp_category + code_snippet` | `ai_explainer.py` |
| 3 | Embed query via `gemini-embedding-001` | `retriever.py` |
| 4 | ChromaDB returns top 3 most relevant OWASP chunks | `retriever.py` |
| 5 | Chunks injected into Groq prompt as `OWASP KNOWLEDGE BASE CONTEXT` | `ai_explainer.py` |
| 6 | Groq Llama 3.3 70B outputs CVE-grounded explanation + fix code | `ai_explainer.py` |
| 7 | If RAG or AI fails → graceful fallback to heuristic fixes | `ai_explainer.py` |

### 2.3 Before vs After RAG — Real Example

| Without RAG | With RAG |
|-------------|----------|
| *"This is a SQL injection vulnerability. Use parameterized queries instead of string concatenation."* | *"This SQL injection vulnerability is dangerous because it allows an attacker to access and read all database data with minimal skill, similar to using a simple `' OR '1'` query. An attacker could exploit this to gain complete database access, enabling them to read sensitive information. This could also lead to network lateral movement."* |

---

## 3. Technology Stack

### 3.1 Backend

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| API Framework | FastAPI | 0.135.2 | REST API + async request handling |
| ASGI Server | Uvicorn | 0.42.0 | Production-ready server |
| Static Analysis | Semgrep | 1.161.0 | OWASP-mapped rule-based scanning |
| Vector DB | ChromaDB | 0.5.18 | OWASP knowledge base vector store |
| RAG Embeddings | Google GenAI SDK (`gemini-embedding-001`) | 2.9.0 | 768-dim vector embeddings |
| AI Generation | Groq SDK (`llama-3.3-70b-versatile`) | 1.5.0 | CVE-grounded explanations + fixes |
| AST Analysis | Python `ast` module | stdlib | Taint analysis for Python code |
| Database | SQLAlchemy + SQLite | 2.0.49 | Scan report persistence |
| PDF Reports | ReportLab | 4.4.7 | PDF generation |
| Rate Limiting | SlowAPI | 0.1.9 | Per-endpoint throttling |
| Env Config | python-dotenv | 1.0.0 | Environment variable loading |

### 3.2 Frontend

| Technology | Version | Purpose |
|-----------|---------|---------|
| React + TypeScript | Vite 8.0.12 | Main UI framework |
| Monaco Editor | 4.7.0 | VSCode-like code input |
| Axios | 1.16.0 | API client |
| Framer Motion | 12.38.0 | UI animations |
| Lucide React | 1.14.0 | Icons |
| react-circular-progressbar | 2.2.0 | Score gauge |
| react-hot-toast | 2.6.0 | Notifications |
| react-syntax-highlighter | 16.1.1 | Code display |

---

## 4. API Endpoints

### 4.1 Public Endpoints

| Method | Endpoint | Rate Limit | Description |
|--------|----------|------------|-------------|
| `GET` | `/` | 60/min | API info + available endpoints |
| `GET` | `/health` | 60/min | Health check + AI availability |
| `POST` | `/scan` | 30/min | Scan pasted code |
| `POST` | `/scan/file` | 20/min | Scan uploaded file |
| `POST` | `/scan/github` | 10/min | Scan GitHub repo URL |
| `GET` | `/reports/{id}` | 60/min | Retrieve saved scan report |
| `GET` | `/reports/{id}/pdf` | 30/min | Download PDF report |
| `GET` | `/docs` | — | Swagger UI documentation |

### 4.2 Admin Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/admin/api-keys` | `X-Admin-Token` | Create API key |
| `GET` | `/admin/api-keys` | `X-Admin-Token` | List API keys |

### 4.3 API-Key Protected Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/scan` | `X-API-Key` | Scan code (programmatic) |
| `POST` | `/api/scan/github` | `X-API-Key` | Scan GitHub (programmatic) |
| `POST` | `/api/scan/file` | `X-API-Key` | Scan file (programmatic) |

---

## 5. Scanning Rules

### 5.1 Python Rules (14 rules)

| Rule ID | Severity | OWASP | Pattern |
|---------|----------|-------|---------|
| `dangerous-os-system` | HIGH | A03 Injection | `os.system(...)` |
| `dangerous-subprocess-shell` | HIGH | A03 Injection | `subprocess.call(..., shell=True)` |
| `dangerous-subprocess-run-shell` | HIGH | A03 Injection | `subprocess.run(..., shell=True)` |
| `dangerous-eval` | HIGH | A03 Injection | `eval(...)` |
| `dangerous-exec` | HIGH | A03 Injection | `exec(...)` |
| `sql-injection-format-string` | HIGH | A03 Injection | `cursor.execute("..." % ...)` |
| `sql-injection-fstring` | HIGH | A03 Injection | `cursor.execute(f"...")` |
| `dangerous-pickle` | HIGH | A08 Data Integrity | `pickle.loads(...)` |
| `hardcoded-password` | MEDIUM | A07 Auth | `password = "..."` |
| `hardcoded-password-single-quote` | MEDIUM | A07 Auth | `password = '...'` |
| `weak-md5-hash` | MEDIUM | A02 Crypto | `hashlib.md5(...)` |
| `weak-sha1-hash` | MEDIUM | A02 Crypto | `hashlib.sha1(...)` |
| `insecure-random` | MEDIUM | A02 Crypto | `random.random(...)` |
| `debug-mode-flask` | MEDIUM | A05 Misconfig | `app.run(..., debug=True)` |

### 5.2 JavaScript/TypeScript Rules (13 rules)

| Rule ID | Severity | OWASP | Pattern |
|---------|----------|-------|---------|
| `xss-innerhtml` | HIGH | A03 Injection | `el.innerHTML = input` |
| `xss-document-write` | HIGH | A03 Injection | `document.write(input)` |
| `dangerous-eval` | HIGH | A03 Injection | `eval(input)` |
| `dangerous-settimeout-string` | HIGH | A03 Injection | `setTimeout("string")` |
| `dangerous-setinterval-string` | HIGH | A03 Injection | `setInterval("string")` |
| `sql-injection-template-literal` | HIGH | A03 Injection | `` db.query(`...${x}...`) `` |
| `dangerous-react-dangerouslysetinnerhtml` | HIGH | A03 Injection | `dangerouslySetInnerHTML` |
| `prototype-pollution` | HIGH | A03 Injection | `obj[__proto__] = val` |
| `hardcoded-secret-const` | MEDIUM | A07 Auth | `const apiKey = "..."` |
| `hardcoded-secret-let` | MEDIUM | A07 Auth | `let password = "..."` |
| `insecure-random-math` | MEDIUM | A02 Crypto | `Math.random()` |
| `cors-wildcard` | MEDIUM | A05 Misconfig | `Access-Control-Allow-Origin: *` |
| `no-https-url` | MEDIUM | A05 Misconfig | `url = "http://..."` |

### 5.3 AST Taint Analysis

**Python** (via `ast` module):
- **Sources**: `input()`, `request.args.get()`, `request.form.get()`, `request.json.get()`
- **Sinks**: `os.system()`, `os.popen()`, `subprocess.run()`, `subprocess.call()`, `subprocess.Popen()`, `eval()`, `exec()`
- **Tracking**: Variable assignment → binary operations → f-strings

**JavaScript/TypeScript** (regex heuristic):
- **Sources**: `req.query`, `req.body`, `req.params`, `request.query`, `request.body`
- **Sinks**: `eval()`, `Function()`, `child_process.exec()`, `child_process.execSync()`

---

## 6. Scoring System

CVSS-inspired scoring model. Each finding deducts from a base score of 100:

| Severity | Penalty | Example |
|----------|---------|---------|
| CRITICAL | -25 | — |
| HIGH | -18 | SQL injection, command injection |
| MEDIUM | -8 | Weak hashing, hardcoded secrets |
| LOW | -3 | Minor issues |
| INFO | -1 | Informational |

### Grade Thresholds

| Score Range | Grade | Label | Color |
|-------------|-------|-------|-------|
| 90-100 | **A** | Excellent | 🟢 `#00ff88` |
| 75-89 | **B** | Good | 🟢 `#88ff00` |
| 60-74 | **C** | Fair | 🟡 `#ffcc00` |
| 40-59 | **D** | Poor | 🟠 `#ff8800` |
| 20-39 | **E** | Critical Risk | 🔴 `#ff4400` |
| 0-19 | **F** | Dangerous — Do Not Deploy | 🔴 `#ff0000` |

---

## 7. Knowledge Base

8 OWASP knowledge base files containing **16 real CVEs** and secure code patterns:

| File | OWASP Category | CVEs |
|------|---------------|------|
| `a01_broken_access_control.txt` | A01: Broken Access Control | 2 CVEs |
| `a02_cryptographic_failures.txt` | A02: Cryptographic Failures | CVE-2022-0391, CVE-2020-9496 |
| `a03_injection.txt` | A03: Injection | CVE-2019-9193, CVE-2021-22911 |
| `a05_security_misconfiguration.txt` | A05: Security Misconfiguration | 2 CVEs |
| `a07_auth_failures.txt` | A07: Auth Failures | 2 CVEs |
| `a08_data_integrity.txt` | A08: Data Integrity Failures | 2 CVEs |
| `a10_ssrf.txt` | A10: SSRF | 2 CVEs |
| `secure_code_examples.txt` | Cross-cutting | 40+ secure code patterns |

**Ingestion Stats**: 107 chunks → embedded with `gemini-embedding-001` → stored in ChromaDB with cosine similarity.

---

## 8. File Structure

```
vibe-code-scanner/
├── .env                                    # GEMINI_API_KEY, GROQ_API_KEY, ADMIN_TOKEN, ALLOWED_ORIGINS
├── .env.example                            # Template for environment variables
├── requirements.txt                        # Python dependencies (pinned versions)
├── README.md                               # Project overview
│
├── backend/
│   ├── main.py                             # FastAPI app — all endpoints (scan, report, admin, API keys)
│   ├── scanner.py                          # Semgrep CLI integration + OWASP category mapping
│   ├── ai_explainer.py                     # RAG retrieval + Groq prompt construction + fallback
│   ├── taint.py                            # Python AST taint analysis + JS heuristic detection
│   ├── github_scanner.py                   # GitHub repo/file download + file extraction
│   ├── language_detector.py                # Language detection from code content
│   ├── scoring.py                          # CVSS-inspired 0-100 score + grade logic
│   ├── reporting.py                        # PDF report generation with ReportLab
│   ├── models.py                           # SQLAlchemy ORM: ScanReport + ApiKey
│   ├── db.py                               # Database connection setup
│   ├── schemas.py                          # Pydantic request/response schemas
│   ├── .env                                # Backend-specific env overrides
│   ├── vibescan.db                         # SQLite database (auto-generated)
│   │
│   ├── rules/
│   │   ├── python_rules.yaml               # 14 custom Semgrep rules for Python
│   │   └── js_rules.yaml                   # 13 custom Semgrep rules for JS/TS
│   │
│   └── rag/
│       ├── __init__.py                     # Exports get_relevant_context
│       ├── ingest.py                       # ONE-TIME: Embeds KB files into ChromaDB
│       ├── retriever.py                    # RUNTIME: Embeds query, fetches top-3 chunks
│       ├── knowledge_base/                 # 8 OWASP .txt files (16 CVEs + secure patterns)
│       │   ├── a01_broken_access_control.txt
│       │   ├── a02_cryptographic_failures.txt
│       │   ├── a03_injection.txt
│       │   ├── a05_security_misconfiguration.txt
│       │   ├── a07_auth_failures.txt
│       │   ├── a08_data_integrity.txt
│       │   ├── a10_ssrf.txt
│       │   └── secure_code_examples.txt
│       └── chroma_db/                      # AUTO-GENERATED: ChromaDB vector store (107 chunks)
│
└── frontend/
    ├── .env                                # VITE_API_URL=http://localhost:8000
    ├── package.json                        # React + TypeScript + Vite
    ├── index.html                          # Entry HTML
    ├── tsconfig.json                       # TypeScript config
    ├── src/
    │   ├── App.tsx                         # Main UI: editor, scan trigger, results display
    │   ├── api.ts                          # Axios client with VITE_API_URL
    │   └── types.ts                        # TypeScript interfaces
    └── public/                             # Static assets
```

---

## 9. Environment Variables

```env
# Root .env
GEMINI_API_KEY=<your-gemini-key>            # For RAG embeddings (gemini-embedding-001)
GROQ_API_KEY=<your-groq-key>                # For AI text generation (llama-3.3-70b)
ADMIN_TOKEN=<your-admin-token>              # For /admin/* endpoints
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000

# Frontend .env
VITE_API_URL=http://localhost:8000           # Backend URL
```

---

## 10. How to Run

```bash
# 1. Install Python dependencies
pip install -r requirements.txt
pip install groq

# 2. Set environment variables in .env

# 3. Ingest knowledge base (one-time)
python backend/rag/ingest.py
# Expected: "Total chunks embedded: 107"

# 4. Start backend
cd backend
uvicorn main:app --reload --port 8000

# 5. Start frontend (new terminal)
cd frontend
npm install
npm run dev
# → http://localhost:5173

# 6. Scan!
# Open http://localhost:5173, paste code, click "Scan Code"
```

---

## 11. Features Checklist

### ✅ Core Scanner
- [x] Code paste scan (Monaco editor)
- [x] File upload scan (.py/.js/.ts/.java/.go/.php)
- [x] GitHub URL scan (multi-file)
- [x] Language auto-detection (6 languages)
- [x] Semgrep integration (27 custom OWASP rules)
- [x] AST taint analysis (Python + JS/TS)
- [x] Security score 0-100 (CVSS-inspired)
- [x] Severity badges (HIGH/MEDIUM/LOW)
- [x] OWASP category tagging (A01-A10)

### ✅ RAG Pipeline
- [x] Knowledge base created (8 files, 16 CVEs)
- [x] ChromaDB collection populated (107 chunks)
- [x] Gemini embedding via `google-genai` SDK (`gemini-embedding-001`)
- [x] Runtime retrieval working (top 3 chunks per finding)
- [x] RAG context injected into Groq prompt
- [x] CVE-grounded explanations in output
- [x] Graceful fallback if RAG fails
- [x] RAG grounding verified end-to-end

### ✅ Frontend & UX
- [x] Monaco editor (VSCode-like code input)
- [x] Score gauge (circular progress bar)
- [x] Accordion findings list (click to expand)
- [x] Copy buttons (code/fix/link)
- [x] PDF download
- [x] Shareable report link
- [x] File path shown for GitHub scans
- [x] Env-based API URL (no hardcoding)

### ✅ Backend & Infrastructure
- [x] FastAPI backend running
- [x] CORS configured via env var
- [x] Rate limiting (SlowAPI) — 30/min scan, 10/min GitHub
- [x] DB persistence (SQLite + SQLAlchemy)
- [x] API key auth endpoints
- [x] GitHub token support
- [x] requirements.txt pinned

### ❌ TODO
- [ ] Dockerfile
- [ ] Deploy to Railway/Render

---

## 12. Competitive Landscape

| Tool | Cost | AI-Gen Code Focus | Plain English | Zero Config | RAG Grounded |
|------|------|-------------------|---------------|-------------|-------------|
| Snyk | Freemium | ❌ | Partial | ❌ | ❌ |
| SonarQube | Paid | ❌ | ❌ | ❌ | ❌ |
| Semgrep | Freemium | ❌ | ❌ | Partial | ❌ |
| CodeQL | Free | ❌ | ❌ | ❌ | ❌ |
| **VibeScan V2** | **Free** | **✅** | **✅** | **✅** | **✅** |

---

## 13. Interview Talking Points

**Q: Why did you build this?**
> 72% of AI-generated code has vulnerabilities, but no free tool targeted this specifically. Snyk and SonarQube require configuration and don't explain findings in plain English.

**Q: Describe your detection pipeline.**
> It's a 4-layer system: L1 regex pattern matching, L2 Semgrep with 27 custom OWASP-mapped YAML rules, L3 Python AST taint analysis tracking user input to dangerous sinks, and L4 LLM review with RAG-grounded explanations.

**Q: What is RAG and why did you add it?**
> RAG stands for Retrieval-Augmented Generation. Without it, the LLM hallucinated generic advice. I built a knowledge base of 8 OWASP documents with 16 real CVE examples, embedded them into ChromaDB using Gemini `gemini-embedding-001`, and retrieve the 3 most relevant chunks before every Groq API call. Explanations now cite real CVEs like CVE-2021-22911.

**Q: Why dual models (Gemini + Groq)?**
> I use Gemini `gemini-embedding-001` for vector embeddings because they're high-quality and the vectors are already stored in ChromaDB. For text generation, I switched from Gemini to Groq's Llama 3.3 70B because Gemini's free tier had aggressive rate limits (429 errors). Because I used RAG architecture, switching the LLM backend was a one-file change — demonstrating model portability.

**Q: How does the scoring work?**
> CVSS-inspired model. Each finding deducts from 100: CRITICAL -25, HIGH -18, MEDIUM -8, LOW -3, INFO -1. The score floors at 0. A/B/C/D/E/F grades map to ranges. This gives non-security users an instant sense of risk.

**Q: What would you improve next?**
> Three things: Docker + Railway deployment for a live demo. An agentic re-scan loop — apply the LLM fix and re-scan to verify it actually solved the vulnerability. A dependency CVE scanner that parses `requirements.txt` and checks against NVD.

---

## 14. Architecture Decisions & Tradeoffs

| Decision | Why |
|----------|-----|
| **Groq over Gemini for generation** | Gemini free tier rate limits (429 errors) made it unreliable. Groq's Llama 3.3 70B is fast, free (30 RPM), and produces quality JSON output. |
| **Gemini for embeddings only** | ChromaDB already has 107 vectors from `gemini-embedding-001`. Switching embedding models would require re-ingestion. |
| **ChromaDB over Pinecone/Weaviate** | Zero config, embedded (no server), persists to disk. Perfect for a portfolio project. |
| **Semgrep over custom regex** | Semgrep supports AST-aware pattern matching, reducing false positives. Custom YAML rules are easy to extend. |
| **SQLite over Postgres** | Zero config for local development. Can swap to Postgres via env var for production. |
| **Separate ingestion vs retrieval** | Ingestion runs once (107 API calls). Retrieval is per-finding (~1 API call each). This keeps runtime costs minimal. |

---

*Last updated: June 24, 2026*
