import { useEffect, useState, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import Editor from '@monaco-editor/react';
import { Upload, FileCode, ChevronDown, Copy, Check, ShieldAlert, ShieldCheck, Zap, Link as LinkIcon, FileDown, ArrowLeft } from 'lucide-react';
import { CircularProgressbar, buildStyles } from 'react-circular-progressbar';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import toast, { Toaster } from 'react-hot-toast';
import { API_BASE, api } from './api';
import type { Finding, ScanResponse, InputMode, Language } from './types';
import 'react-circular-progressbar/dist/styles.css';
import './index.css';

const LANGUAGES: { value: Language; label: string }[] = [
  { value: 'auto', label: '🔍 Auto Detect' },
  { value: 'python', label: '🐍 Python' },
  { value: 'javascript', label: '🟨 JavaScript' },
  { value: 'typescript', label: '🔷 TypeScript' },
  { value: 'java', label: '☕ Java' },
  { value: 'go', label: '🐹 Go' },
  { value: 'php', label: '🐘 PHP' },
];

const SAMPLE_CODE = `from flask import Flask, request, jsonify
import sqlite3

app = Flask(__name__)
app.run(debug=True)

SECRET_KEY = "super_secret_password_123"

@app.route('/user')
def get_user():
    user_id = request.args.get('id')
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
    result = cursor.fetchone()
    return jsonify({'user': result, 'password': result[2]})

import pickle, base64
def load_data(data):
    return pickle.loads(base64.b64decode(data))

import hashlib
def hash_password(pw):
    return hashlib.md5(pw.encode()).hexdigest()
`;

const SEVERITY_ORDER: Record<string, number> = {
  CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3, INFO: 4,
};


function getPillClass(label: string): string {
  return `pill-${label.toLowerCase()}`;
}

// ── Finding Card ───────────────────────────────────
function FindingCard({ finding, index }: { finding: Finding; index: number }) {
  const [open, setOpen] = useState(index === 0);
  const [copied, setCopied] = useState<'snippet' | 'fix' | null>(null);

  const copyText = (text: string, type: 'snippet' | 'fix') => {
    navigator.clipboard.writeText(text);
    setCopied(type);
    setTimeout(() => setCopied(null), 2000);
  };

  const label = finding.severity_label || finding.severity;

  return (
    <motion.div
      className="finding-card animate-in"
      style={{ animationDelay: `${index * 60}ms` }}
      layout
    >
      <div className="finding-card-header" onClick={() => setOpen(!open)}>
        <span className={`severity-badge badge-${label}`}>{label}</span>
        <div className="finding-meta">
          {finding.file_path && (
            <div className="finding-line" style={{ color: 'var(--text-secondary)' }}>
              File: {finding.file_path}
            </div>
          )}
          <div className="finding-rule">
            {finding.rule_id.replace(/-/g, ' ').replace(/^\w/, c => c.toUpperCase())}
            <span className="finding-owasp">{finding.owasp_category}</span>
          </div>
          <div className="finding-line">
            Line {finding.line_start}{finding.line_end !== finding.line_start ? `–${finding.line_end}` : ''}
          </div>
        </div>
        <ChevronDown
          size={18}
          className={`finding-toggle ${open ? 'open' : ''}`}
        />
      </div>

      <AnimatePresence>
        {open && (
          <motion.div
            className="finding-body"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            {/* Plain-English Explanation */}
            <div className="finding-section-label">⚠ Why This Is Dangerous</div>
            <div className="finding-explanation">
              {finding.plain_english || finding.message}
            </div>

            {/* Code Snippet */}
            {finding.code_snippet && (
              <>
                <div className="finding-section-label">📍 Vulnerable Code</div>
                <div className="finding-code-block">
                  <button
                    className={`code-copy-btn ${copied === 'snippet' ? 'copied' : ''}`}
                    onClick={() => copyText(finding.code_snippet, 'snippet')}
                  >
                    {copied === 'snippet' ? <><Check size={11} /> Copied</> : <><Copy size={11} /> Copy</>}
                  </button>
                  <SyntaxHighlighter
                    language={finding.language === 'python' ? 'python' : 'javascript'}
                    style={oneDark}
                    customStyle={{ margin: 0, borderRadius: '6px', fontSize: '13px' }}
                  >
                    {finding.code_snippet}
                  </SyntaxHighlighter>
                </div>
              </>
            )}

            {/* Fix Suggestion */}
            {finding.fix_suggestion && (
              <>
                <div className="finding-section-label">✅ Suggested Fix</div>
                <div className="fix-block">
                  <div className="fix-label">// FIXED CODE</div>
                  <button
                    className={`code-copy-btn ${copied === 'fix' ? 'copied' : ''}`}
                    style={{ top: '6px' }}
                    onClick={() => copyText(finding.fix_suggestion, 'fix')}
                  >
                    {copied === 'fix' ? <><Check size={11} /> Copied</> : <><Copy size={11} /> Copy Fix</>}
                  </button>
                  <SyntaxHighlighter
                    language={finding.language === 'python' ? 'python' : 'javascript'}
                    style={oneDark}
                    customStyle={{ margin: 0, borderRadius: '0 0 6px 6px', fontSize: '13px', background: 'transparent' }}
                  >
                    {finding.fix_suggestion}
                  </SyntaxHighlighter>
                </div>
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// ── Score Panel ────────────────────────────────────
function ScorePanel({ score }: { score: ScanResponse['score'] }) {
  const counts = score.severity_counts;
  const pills = [
    { key: 'CRITICAL', count: counts.CRITICAL },
    { key: 'HIGH',     count: counts.HIGH },
    { key: 'MEDIUM',   count: counts.MEDIUM },
    { key: 'LOW',      count: counts.LOW },
    { key: 'INFO',     count: counts.INFO },
  ].filter(p => p.count > 0);

  return (
    <motion.div
      className="score-panel animate-in"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="score-gauge-wrapper">
        <CircularProgressbar
          value={score.score}
          text={`${score.score}`}
          styles={buildStyles({
            pathColor: score.color,
            textColor: score.color,
            trailColor: 'rgba(255,255,255,0.06)',
            textSize: '28px',
          })}
        />
      </div>
      <div className="score-details">
        <div className="score-label">Security Score</div>
        <div className="score-grade" style={{ color: score.color }}>{score.grade}</div>
        <div className="score-verdict">{score.label}</div>
        {pills.length > 0 && (
          <div className="severity-pills">
            {pills.map(p => (
              <span key={p.key} className={`severity-pill ${getPillClass(p.key)}`}>
                {p.count} {p.key}
              </span>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
}

// ── Main App ───────────────────────────────────────
export default function App() {
  const [code, setCode] = useState(SAMPLE_CODE);
  const [language, setLanguage] = useState<Language>('auto');
  const [inputMode, setInputMode] = useState<InputMode>('paste');
  const [githubUrl, setGithubUrl] = useState('');
  const [sharedReportId, setSharedReportId] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<ScanResponse | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    // Support share links like /report/<id> without adding a router dependency
    const path = window.location.pathname;
    const m = path.match(/^\/report\/(.+)$/);
    if (m && m[1]) {
      const id = decodeURIComponent(m[1]);
      setSharedReportId(id);
      setScanning(true);
      api.getReport(id)
        .then(data => {
          setResult(data);
          toast.success('Loaded shared report');
        })
        .catch(err => {
          const message = err instanceof Error ? err.message : 'Unknown error';
          toast.error(`Failed to load report: ${message}`);
        })
        .finally(() => setScanning(false));
    }
  }, []);

  const handleScan = async () => {
    if (!code.trim()) {
      toast.error('Please enter some code to scan.');
      return;
    }
    setScanning(true);
    setResult(null);
    try {
      const data = await api.scanCode(code, language);
      setResult(data);
      const count = data.total_findings;
      if (count === 0) {
        toast.success('No vulnerabilities found! 🎉');
      } else {
        toast.error(`Found ${count} vulnerability${count > 1 ? 'ies' : 'y'}`, { icon: '🔍' });
      }
      // Scroll to results
      setTimeout(() => {
        document.getElementById('results')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 200);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Unknown error';
      const status = (err as any)?.response?.status;
      if (status === 429) {
        toast.error('Rate limit exceeded. Please wait a moment and try again.', { icon: '⏳' });
      } else if (status === 413) {
        toast.error('Code is too large. Maximum 500KB allowed.', { icon: '📏' });
      } else if (message.includes('Network') || message.includes('ECONNREFUSED')) {
        toast.error('Cannot reach backend. Is the FastAPI server running on port 8000?');
      } else {
        toast.error(`Scan failed: ${message}`);
      }
    } finally {
      setScanning(false);
    }
  };

  const handleGithubScan = async () => {
    if (!githubUrl.trim()) {
      toast.error('Please paste a GitHub URL to scan.');
      return;
    }
    setScanning(true);
    setResult(null);
    try {
      const data = await api.scanGithub(githubUrl.trim(), language);
      setResult(data);
      const count = data.total_findings;
      if (count === 0) {
        toast.success('No vulnerabilities found!');
      } else {
        toast.error(`Found ${count} finding${count > 1 ? 's' : ''}`);
      }
      setTimeout(() => {
        document.getElementById('results')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 200);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Unknown error';
      const status = (err as any)?.response?.status;
      if (status === 429) {
        toast.error('Rate limit exceeded. Please wait a moment and try again.', { icon: '⏳' });
      } else {
        toast.error(`GitHub scan failed: ${message}`);
      }
    } finally {
      setScanning(false);
    }
  };

  const shareLink = result?.report_id ? `${window.location.origin}/report/${result.report_id}` : null;
  const downloadPdfUrl = result?.report_id ? `${API_BASE}/reports/${result.report_id}/pdf` : null;

  const goHome = () => {
    window.history.pushState({}, '', '/');
    setSharedReportId(null);
    setResult(null);
  };

  const handleFileUpload = async (file: File) => {
    setScanning(true);
    setResult(null);
    try {
      const data = await api.scanFile(file);
      setResult(data);
      setCode('/* File uploaded: ' + file.name + ' */');
      toast.success(`Scanned ${file.name}`);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Unknown error';
      toast.error(`File scan failed: ${message}`);
    } finally {
      setScanning(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFileUpload(file);
  };

  const sortedFindings = result?.findings
    ? [...result.findings].sort(
        (a, b) =>
          (SEVERITY_ORDER[a.severity_label] ?? 5) -
          (SEVERITY_ORDER[b.severity_label] ?? 5)
      )
    : [];

  return (
    <>
      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: '#0a1628',
            color: '#e2f0ff',
            border: '1px solid rgba(0,212,255,0.2)',
            fontFamily: 'Inter, sans-serif',
          },
        }}
      />

      {/* Navbar */}
      <nav className="navbar">
        <div className="container">
          <div className="navbar-inner">
            <a href="/" className="navbar-logo">
              <div className="logo-icon">🛡</div>
              <span className="logo-text">VibeScan</span>
            </a>
            <span className="navbar-badge">AI-Powered</span>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="hero">
        <div className="container">
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
          >
            <div className="hero-badge">
              <span className="hero-badge-dot" />
              Live · AI-Powered · Free
            </div>
            <h1>
              Scan AI-Generated Code<br />
              <span className="highlight">Before It Destroys You</span>
            </h1>
            <p className="hero-desc">
              72% of vibe-coded apps have security vulnerabilities. Paste your ChatGPT,
              Copilot, or Cursor code and get an instant security report with
              plain-English explanations and copy-paste fixes.
            </p>
          </motion.div>
          <div className="hero-stats">
            {[
              { value: '72%', label: 'AI code has flaws' },
              { value: 'OWASP', label: 'Top 10 covered' },
              { value: '< 10s', label: 'Scan time' },
              { value: 'Free', label: 'Always' },
            ].map((s, i) => (
              <motion.div
                key={s.label}
                className="stat-item"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2 + i * 0.1 }}
              >
                <div className="stat-value">{s.value}</div>
                <div className="stat-label">{s.label}</div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Scanner */}
      <section className="scanner-section">
        <div className="container">
          <div className="scanner-card">
            <div className="scanner-header">
              <span className="scanner-title">
                <ShieldAlert size={14} style={{ display: 'inline', marginRight: 6 }} />
                Code Input
              </span>
              <div className="scanner-controls">
                {/* Input mode tabs */}
                <div className="mode-tabs">
                  {(['paste', 'upload', 'github'] as InputMode[]).map(m => (
                    <button
                      key={m}
                      className={`mode-tab ${inputMode === m ? 'active' : ''}`}
                      onClick={() => setInputMode(m)}
                    >
                      {m === 'paste' ? '📋 Paste' : m === 'upload' ? '📁 Upload' : '🐙 GitHub'}
                    </button>
                  ))}
                </div>

                {/* Language selector */}
                <select
                  className="lang-select"
                  value={language}
                  onChange={e => setLanguage(e.target.value as Language)}
                >
                  {LANGUAGES.map(l => (
                    <option key={l.value} value={l.value}>{l.label}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Editor / Upload / GitHub */}
            {inputMode === 'paste' ? (
              <div className="editor-wrapper">
                <Editor
                  height="420px"
                  language={language === 'auto' ? 'python' : language}
                  value={code}
                  onChange={v => setCode(v ?? '')}
                  theme="vs-dark"
                  options={{
                    fontSize: 14,
                    fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                    minimap: { enabled: false },
                    scrollBeyondLastLine: false,
                    renderLineHighlight: 'line',
                    padding: { top: 16, bottom: 16 },
                    lineNumbers: 'on',
                    glyphMargin: false,
                    folding: true,
                    lineDecorationsWidth: 4,
                  }}
                />
              </div>
            ) : inputMode === 'upload' ? (
              <div
                className={`upload-area ${dragOver ? 'drag-over' : ''}`}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={e => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={handleDrop}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".py,.js,.ts,.java,.go,.php,.jsx,.tsx"
                  style={{ display: 'none' }}
                  onChange={e => { const f = e.target.files?.[0]; if (f) handleFileUpload(f); }}
                />
                <div className="upload-icon">
                  <Upload size={48} color="var(--text-muted)" />
                </div>
                <div className="upload-text">Drop a file here or click to browse</div>
                <div className="upload-sub">.py · .js · .ts · .java · .go · .php</div>
              </div>
            ) : (
              <div className="upload-area" style={{ cursor: 'default' }}>
                <div className="upload-text" style={{ marginBottom: 10 }}>Paste a GitHub repo or file URL</div>
                <input
                  className="lang-select"
                  style={{ width: '100%', maxWidth: 760, margin: '0 auto' }}
                  value={githubUrl}
                  onChange={e => setGithubUrl(e.target.value)}
                  placeholder="https://github.com/owner/repo  OR  https://github.com/owner/repo/blob/main/path/file.py"
                />
                <div className="upload-sub" style={{ marginTop: 10 }}>
                  Limits apply (files/size). Public repos only.
                </div>
              </div>
            )}

            <div className="scanner-footer">
              <span className="char-count">
                <FileCode size={12} style={{ display: 'inline', marginRight: 4 }} />
                {code.length.toLocaleString()} chars · {code.split('\n').length} lines
              </span>
              <button
                id="scan-btn"
                className="btn-scan"
                onClick={inputMode === 'github' ? handleGithubScan : handleScan}
                disabled={scanning}
              >
                {scanning ? (
                  <>
                    <div className="btn-scan-loading" />
                    Scanning...
                  </>
                ) : (
                  <>
                    <Zap size={16} />
                    {inputMode === 'github' ? 'Scan GitHub' : 'Scan Code'}
                  </>
                )}
              </button>
            </div>

            {/* Share actions */}
            {result?.report_id && (
              <div style={{ padding: '14px 18px', borderTop: '1px solid rgba(0,212,255,0.12)' }}>
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 260 }}>
                    <LinkIcon size={16} color="var(--accent-cyan)" />
                    <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>Shareable report link</span>
                  </div>
                  <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
                    {shareLink && (
                      <button
                        className="code-copy-btn"
                        onClick={() => { navigator.clipboard.writeText(shareLink); toast.success('Copied share link'); }}
                      >
                        <Copy size={11} /> Copy Link
                      </button>
                    )}
                    {downloadPdfUrl && (
                      <a
                        className="code-copy-btn"
                        href={downloadPdfUrl}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <FileDown size={11} /> Download PDF
                      </a>
                    )}
                    {sharedReportId && (
                      <button className="code-copy-btn" onClick={goHome}>
                        <ArrowLeft size={11} /> Back
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Results */}
      <AnimatePresence>
        {result && (
          <section id="results" className="results-section">
            <div className="container">
              <ScorePanel score={result.score} />

              {sortedFindings.length === 0 ? (
                <div className="clean-state animate-in">
                  <div className="clean-icon">
                    <ShieldCheck size={64} color="var(--accent-green)" />
                  </div>
                  <div className="clean-title">No Vulnerabilities Found</div>
                  <div className="clean-sub">
                    Your code passed all {result.language} security checks.
                    Always do a manual review before deploying to production.
                  </div>
                </div>
              ) : (
                <>
                  <div className="findings-header">
                    <h2 className="findings-title">Vulnerabilities Found</h2>
                    <span className="findings-count">
                      {sortedFindings.length} finding{sortedFindings.length !== 1 ? 's' : ''}
                      · {result.language}
                    </span>
                  </div>
                  <div className="findings-list">
                    {sortedFindings.map((f, i) => (
                      <FindingCard key={`${f.rule_id}-${f.line_start}-${i}`} finding={f} index={i} />
                    ))}
                  </div>
                </>
              )}
            </div>
          </section>
        )}
      </AnimatePresence>

      {/* How It Works */}
      <section className="how-section">
        <div className="container">
          <h2 className="section-title">How It Works</h2>
          <p className="section-sub">Four-layer detection engine — from regex to AI</p>
          <div className="steps-grid">
            {[
              { n: 1, title: 'Paste Your Code', desc: 'Copy-paste AI-generated code or upload a file. No account needed.' },
              { n: 2, title: 'Static Analysis', desc: 'Semgrep scans with OWASP-mapped rules across 6 languages.' },
              { n: 3, title: 'AI Enrichment', desc: 'RAG-powered AI explains each finding in plain English and suggests a fix.' },
              { n: 4, title: 'Security Report', desc: 'Get a scored report with severity badges and copy-paste-ready fixes.' },
            ].map(s => (
              <div className="step-card" key={s.n}>
                <div className="step-number">{s.n}</div>
                <div className="step-title">{s.title}</div>
                <div className="step-desc">{s.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="footer">
        <div className="container">
          <p>VibeScan — AI-powered security scanner for the vibe coding era · Built with FastAPI + React</p>
        </div>
      </footer>
    </>
  );
}
