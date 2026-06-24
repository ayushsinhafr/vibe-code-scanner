# 🛡 VibeScan — AI-Powered Code Security Scanner

> Detect OWASP Top 10 vulnerabilities in AI-generated code. Powered by RAG + Groq.

[![Python](https://img.shields.io/badge/Python-3.11+-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-green)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB)](https://react.dev)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## 🎯 What It Does

**72% of AI-generated code has security vulnerabilities** (Stanford, 2024). VibeScan scans code from ChatGPT, Copilot, or Cursor and generates an instant security report with:

- 🔍 **4-layer detection** — Regex → Semgrep → AST taint analysis → AI enrichment
- 🧠 **RAG-grounded explanations** — Real CVE examples from OWASP knowledge base
- 📋 **Copy-paste fixes** — AI-generated secure code replacements
- 📊 **CVSS-inspired scoring** — 0-100 score with A-F grades
- 📄 **PDF reports** — Downloadable security reports with shareable links

## 🏗️ Architecture

```
User Input → Language Detection → Semgrep (27 rules) → AST Taint Analysis
     ↓
RAG Pipeline: Gemini Embedding → ChromaDB (107 chunks) → Top 3 OWASP context
     ↓
Groq Llama 3.3 70B → CVE-grounded explanation + fix code
     ↓
Scoring Engine (0-100) → React UI / PDF / Shareable Link
```

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- [Groq API Key](https://console.groq.com/keys) (free)
- [Gemini API Key](https://aistudio.google.com/apikey) (free, for RAG embeddings)

### Setup

```bash
# 1. Clone
git clone https://github.com/yourusername/vibe-code-scanner.git
cd vibe-code-scanner

# 2. Configure
cp .env.example .env
# Edit .env with your API keys

# 3. Install backend
pip install -r requirements.txt

# 4. Ingest knowledge base (one-time)
cd backend && python rag/ingest.py
# Expected: "Total chunks embedded: 107"

# 5. Start backend
uvicorn main:app --reload --port 8000

# 6. Install & start frontend (new terminal)
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173** and paste some code to scan!

### Docker (Alternative)

```bash
docker-compose up --build
# Backend: http://localhost:8000
# Frontend: http://localhost:5173
```

## 🔧 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Backend | FastAPI + Uvicorn | REST API |
| Analysis | Semgrep + Python AST | Static analysis + taint tracking |
| RAG | ChromaDB + Gemini Embeddings | OWASP knowledge retrieval |
| AI | Groq (Llama 3.3 70B) | CVE-grounded explanations |
| Frontend | React + TypeScript + Vite | UI |
| Editor | Monaco Editor | VSCode-like code input |
| Database | SQLAlchemy + SQLite | Report persistence |

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/scan` | Scan pasted code |
| `POST` | `/scan/file` | Scan uploaded file |
| `POST` | `/scan/github` | Scan GitHub repo/file URL |
| `GET` | `/reports/{id}` | Get saved report |
| `GET` | `/reports/{id}/pdf` | Download PDF report |
| `GET` | `/docs` | Swagger UI |

## 🧪 Testing

```bash
cd backend
pytest tests/ -v
```

## 📁 Project Structure

```
├── backend/
│   ├── main.py              # FastAPI app + endpoints
│   ├── scanner.py           # Semgrep integration
│   ├── ai_explainer.py      # RAG + Groq AI enrichment
│   ├── taint.py             # AST taint analysis
│   ├── scoring.py           # CVSS-inspired scoring
│   ├── rules/               # Custom Semgrep YAML rules
│   └── rag/
│       ├── ingest.py        # Knowledge base → ChromaDB
│       ├── retriever.py     # Runtime OWASP context retrieval
│       └── knowledge_base/  # 8 OWASP files, 16 CVEs
├── frontend/
│   └── src/App.tsx          # React UI
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## 📜 License

MIT

---

Built by **Ayush Sinha** · June 2026
