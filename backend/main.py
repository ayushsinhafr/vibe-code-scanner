import json
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from scanner import run_scan
from ai_explainer import explain_findings, AI_AVAILABLE
from scoring import compute_score
from language_detector import detect_language, EXTENSION_MAP
import os
import tempfile
from dotenv import load_dotenv

from db import init_db, get_db
from models import ApiKey, ScanReport
from reporting import build_report_pdf
from github_scanner import fetch_github_sources
from taint import taint_findings

from schemas import ScanRequest, GitHubScanRequest, ApiKeyCreateRequest

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

# Load .env files — root first (has GROQ_API_KEY, GEMINI_API_KEY), then backend
from pathlib import Path
_root_env = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_root_env)
load_dotenv()  # Also load backend/.env for overrides

app = FastAPI(
    title="Vibe-Code Security Scanner",
    description="AI-powered vulnerability detector for AI-generated code",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


def _rate_limit_key(request: Request) -> str:
    return request.headers.get("X-API-Key") or get_remote_address(request)


limiter = Limiter(key_func=_rate_limit_key)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

init_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()
    ]
    or ["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared language → extension mapping
from scanner import EXT_MAP as _SCANNER_EXT_MAP
EXT_MAP = {
    "python": "py",
    "javascript": "js",
    "typescript": "ts",
    "java": "java",
    "go": "go",
    "php": "php",
}


# Maximum code input size (500KB)
MAX_CODE_SIZE = 500_000


def _scan_and_store(*, code: str, language_hint: str, input_type: str, source_url: str | None, db) -> dict:
    if not code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")

    if len(code) > MAX_CODE_SIZE:
        raise HTTPException(status_code=413, detail=f"Code too large. Maximum {MAX_CODE_SIZE // 1000}KB allowed.")

    language = (language_hint or "auto").lower().strip()
    if language in ("auto", "") or language not in EXT_MAP:
        language = detect_language(code, hint=language_hint)

    ext = EXT_MAP.get(language, "py")
    temp_file = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=f".{ext}", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            temp_file = tmp.name

        findings = run_scan(temp_file, language=language)

    finally:
        if temp_file and os.path.exists(temp_file):
            os.remove(temp_file)

    real_findings = [f for f in findings if not f.get("is_error")]
    scanner_errors = [f for f in findings if f.get("is_error")]

    # AST/taint layer (best-effort)
    real_findings.extend(taint_findings(code, language))

    enriched = explain_findings(real_findings)
    score_data = compute_score(enriched)

    report = ScanReport(
        input_type=input_type,
        source_url=source_url,
        language=language,
        score=int(score_data.get("score", 0)),
        grade=str(score_data.get("grade", "")),
        label=str(score_data.get("label", "")),
        color=str(score_data.get("color", "")),
        findings_json=json.dumps(enriched, ensure_ascii=False),
        scanner_errors_json=json.dumps(scanner_errors, ensure_ascii=False),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "status": "completed",
        "report_id": report.id,
        "share_url": f"/report/{report.id}",
        "language": language,
        "findings": enriched,
        "score": score_data,
        "scanner_errors": scanner_errors,
        "total_findings": len(enriched),
        "ai_available": AI_AVAILABLE,
    }


@app.get("/")
@limiter.limit("60/minute")
def home(request: Request):
    return {
        "message": "Vibe-Code Security Scanner API v2 🔍",
        "status": "running",
        "ai_available": AI_AVAILABLE,
        "endpoints": [
            "/scan",
            "/scan/file",
            "/scan/github",
            "/reports/{id}",
            "/reports/{id}/pdf",
            "/health",
            "/docs",
            "/api/scan",
            "/api/scan/file",
            "/api/scan/github",
        ],
    }


@app.get("/health")
@limiter.limit("60/minute")
def health(request: Request):
    return {
        "status": "ok",
        "ai_available": AI_AVAILABLE,
        "ai_provider": "Groq Llama 3.3 70B" if AI_AVAILABLE else "None (set GROQ_API_KEY)",
    }


@app.post("/scan")
@limiter.limit("30/minute")
def scan_code(payload: ScanRequest, request: Request, db=Depends(get_db)):
    """Scan a pasted code snippet."""
    return _scan_and_store(
        code=payload.code,
        language_hint=payload.language,
        input_type="paste",
        source_url=None,
        db=db,
    )


@app.post("/scan/github")
@limiter.limit("10/minute")
def scan_github(req: GitHubScanRequest, request: Request, db=Depends(get_db)):
    try:
        files = fetch_github_sources(req.url, max_files=req.max_files, max_bytes=req.max_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"GitHub fetch failed: {str(e)}")

    all_findings: list[dict] = []
    language = req.language.lower().strip() if req.language else "auto"

    for gf in files:
        file_lang = language
        if file_lang in ("auto", ""):
            file_lang = detect_language(gf.content, hint=gf.path)

        ext = EXT_MAP.get(file_lang, "py")
        temp_file = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=f".{ext}", delete=False, encoding="utf-8"
            ) as tmp:
                tmp.write(gf.content)
                temp_file = tmp.name

            findings = run_scan(temp_file, language=file_lang)
            findings = [f for f in findings if not f.get("is_error")]
            for f in findings:
                f["file_path"] = gf.path

            # taint layer
            tfind = taint_findings(gf.content, file_lang, file_path=gf.path)
            findings.extend(tfind)

            all_findings.extend(findings)
        finally:
            if temp_file and os.path.exists(temp_file):
                os.remove(temp_file)

    enriched = explain_findings(all_findings)
    score_data = compute_score(enriched)

    report = ScanReport(
        input_type="github",
        source_url=req.url,
        language=language if language not in ("", "auto") else "auto",
        score=int(score_data.get("score", 0)),
        grade=str(score_data.get("grade", "")),
        label=str(score_data.get("label", "")),
        color=str(score_data.get("color", "")),
        findings_json=json.dumps(enriched, ensure_ascii=False),
        scanner_errors_json=json.dumps([], ensure_ascii=False),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "status": "completed",
        "report_id": report.id,
        "share_url": f"/report/{report.id}",
        "language": report.language,
        "findings": enriched,
        "score": score_data,
        "scanner_errors": [],
        "total_findings": len(enriched),
        "ai_available": AI_AVAILABLE,
    }


@app.post("/scan/file")
@limiter.limit("20/minute")
async def scan_file(file: UploadFile = File(...), request: Request = None, db=Depends(get_db)):
    """Scan an uploaded source code file."""
    filename = file.filename or "uploaded_file"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "py"
    language = EXTENSION_MAP.get(ext, "python")

    content = await file.read()
    try:
        code = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="File must be a UTF-8 text source code file."
        )

    if not code.strip():
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    return _scan_and_store(
        code=code,
        language_hint=language,
        input_type="upload",
        source_url=filename,
        db=db,
    )


@app.get("/reports/{report_id}")
@limiter.limit("60/minute")
def get_report(report_id: str, request: Request, db=Depends(get_db)):
    report = db.query(ScanReport).filter(ScanReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    findings = json.loads(report.findings_json)
    errors = json.loads(report.scanner_errors_json)
    score_data = {
        "score": report.score,
        "grade": report.grade,
        "label": report.label,
        "color": report.color,
        "severity_counts": _count_severities(findings),
        "total_findings": len(findings),
    }

    return {
        "status": "completed",
        "report_id": report.id,
        "share_url": f"/report/{report.id}",
        "created_at": report.created_at.isoformat() + "Z",
        "input_type": report.input_type,
        "source_url": report.source_url,
        "language": report.language,
        "findings": findings,
        "score": score_data,
        "scanner_errors": errors,
        "total_findings": len(findings),
        "ai_available": AI_AVAILABLE,
    }


@app.get("/reports/{report_id}/pdf")
@limiter.limit("30/minute")
def get_report_pdf(report_id: str, request: Request, db=Depends(get_db)):
    report = db.query(ScanReport).filter(ScanReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    findings = json.loads(report.findings_json)
    score_data = {
        "score": report.score,
        "grade": report.grade,
        "label": report.label,
        "color": report.color,
    }
    pdf_bytes = build_report_pdf(
        report_id=report.id,
        created_at=report.created_at,
        language=report.language,
        source_url=report.source_url,
        score=score_data,
        findings=findings,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=VibeScan-Report-{report.id}.pdf"
        },
    )


def _count_severities(findings: list[dict]) -> dict:
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "INFO": 0}
    for f in findings:
        sev = (f.get("severity_label") or f.get("severity") or "LOW").upper()
        if sev not in counts:
            sev = "LOW"
        counts[sev] += 1
    return counts


def _require_admin(x_admin_token: str | None) -> None:
    expected = os.getenv("ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=500, detail="ADMIN_TOKEN is not set on the server")
    if not x_admin_token or x_admin_token != expected:
        raise HTTPException(status_code=401, detail="Invalid admin token")


def require_api_key(x_api_key: str = Header(..., alias="X-API-Key"), db=Depends(get_db)) -> str:
    key = (x_api_key or "").strip()
    if not key:
        raise HTTPException(status_code=401, detail="Missing API key")
    exists = db.query(ApiKey).filter(ApiKey.key == key).first()
    if not exists:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return key


@app.post("/admin/api-keys")
@limiter.limit("10/minute")
def create_api_key(payload: ApiKeyCreateRequest, request: Request, db=Depends(get_db), x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")):
    _require_admin(x_admin_token)
    name = payload.name.strip() or "default"
    key = secrets.token_hex(32)
    db.add(ApiKey(key=key, name=name))
    db.commit()
    return {"name": name, "key": key}


@app.get("/admin/api-keys")
@limiter.limit("10/minute")
def list_api_keys(request: Request, db=Depends(get_db), x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")):
    _require_admin(x_admin_token)
    rows = db.query(ApiKey).order_by(ApiKey.created_at.desc()).all()
    return {
        "keys": [
            {"name": r.name, "key": r.key, "created_at": r.created_at.isoformat() + "Z"}
            for r in rows
        ]
    }


@app.post("/api/scan")
@limiter.limit("60/minute")
def api_scan_code(payload: ScanRequest, request: Request, db=Depends(get_db), _key: str = Depends(require_api_key)):
    return _scan_and_store(
        code=payload.code,
        language_hint=payload.language,
        input_type="paste",
        source_url=None,
        db=db,
    )


@app.post("/api/scan/github")
@limiter.limit("30/minute")
def api_scan_github(req: GitHubScanRequest, request: Request, db=Depends(get_db), _key: str = Depends(require_api_key)):
    return scan_github(req, request=request, db=db)


@app.post("/api/scan/file")
@limiter.limit("30/minute")
async def api_scan_file(file: UploadFile = File(...), request: Request = None, db=Depends(get_db), _key: str = Depends(require_api_key)):
    return await scan_file(file=file, request=request, db=db)
