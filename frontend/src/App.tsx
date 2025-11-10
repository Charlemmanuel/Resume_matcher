// App.tsx
import { useEffect, useState } from "react";
import type { MatchResult, Label } from "./api";
import { match as apiMatch, parseCv, loadDraft, saveDraft, clearDraft } from "./api";
import './App.css';

function ColorDot({ label }: { label: Label }) {
  const color =
    label === "GREEN" ? "#22c55e" : label === "ORANGE" ? "#f59e0b" : "#ef4444";
  return (
    <span
      aria-label={label}
      title={label}
      style={{
        width: 14,
        height: 14,
        borderRadius: 999,
        display: "inline-block",
        background: color,
        boxShadow: '0 0 8px currentColor'
      }}
    />
  );
}

function Bar({ value = 0, name = "" }: { value?: number; name?: string }) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className="bar-item">
      <div className="bar-header">
        <span className="bar-name">{name}</span>
        <span className="bar-value">{clamped}%</span>
      </div>
      <div className="bar-track">
        <div 
          className="bar-fill" 
          style={{ width: `${clamped}%` }} 
        />
      </div>
    </div>
  );
}

export default function App() {
  const [cv, setCv] = useState<string>("");
  const [job, setJob] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [res, setRes] = useState<MatchResult | null>(null);
  const [err, setErr] = useState<string>("");

  const [threshold, setThreshold] = useState<number>(75);
  const passes = (score?: number) =>
    typeof score === "number" ? score >= threshold : false;

  useEffect(() => {
    const { cv, job } = loadDraft();
    setCv(cv);
    setJob(job);
  }, []);
  useEffect(() => saveDraft(cv, job), [cv, job]);

  const onUploadCv: React.ChangeEventHandler<HTMLInputElement> = async (e) => {
    setErr("");
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const data = await parseCv(file);
      setCv(data.text || "");
      setRes(null);
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : String(ex));
    } finally {
      e.currentTarget.value = "";
    }
  };

  const onAnalyze = async () => {
    setErr("");
    setRes(null);
    setLoading(true);
    try {
      const data = await apiMatch(cv, job);
      setRes(data);
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : String(ex));
    } finally {
      setLoading(false);
    }
  };

  const onReset = () => {
    setCv("");
    setJob("");
    setRes(null);
    setErr("");
    clearDraft();
  };

  const disabled = loading || !cv.trim() || !job.trim();

  return (
    <div className="app-container">
      <header className="app-header">
        <h1 className="app-title">CV ↔ Job Matcher</h1>
        <p className="app-subtitle">
          Upload ton CV (PDF/DOCX) et colle l'offre, ou modifie le texte
        </p>
      </header>

      <div className="inputs-grid">
        <div className="input-section">
          <div className="section-header">
            <h3 className="section-title">CV</h3>
            <label className="file-upload-btn">
              📄 Upload PDF/DOCX
              <input
                type="file"
                accept=".pdf,.docx"
                onChange={onUploadCv}
                style={{ display: 'none' }}
              />
            </label>
          </div>
          <textarea
            value={cv}
            onChange={(e) => setCv(e.target.value)}
            rows={16}
            placeholder="Le texte du CV (automatique après upload, éditable)…"
            className="textarea"
          />
        </div>

        <div className="input-section">
          <div className="section-header">
            <h3 className="section-title">Offre d'emploi</h3>
          </div>
          <textarea
            value={job}
            onChange={(e) => setJob(e.target.value)}
            rows={16}
            placeholder="Colle ici le texte de l'offre…"
            className="textarea"
          />
        </div>
      </div>

      <div className="controls-row">
        <button
          onClick={onAnalyze}
          disabled={disabled}
          className="btn btn-primary"
        >
          {loading ? (
            <>⏳ Analyse en cours...</>
          ) : (
            <>🔍 Analyser la compatibilité</>
          )}
        </button>

        <div className="threshold-control">
          <span className="threshold-label">Seuil ATS:</span>
          <input
            type="number"
            min={0}
            max={100}
            value={threshold}
            onChange={(e) =>
              setThreshold(Math.max(0, Math.min(100, Number(e.target.value) || 0)))
            }
            className="threshold-input"
            title="Score minimum pour passer l'ATS"
          />
        </div>

        <button
          onClick={onReset}
          className="btn btn-secondary"
        >
          🗑️ Reset
        </button>
      </div>

      {err && (
        <div className="error-message">
          <strong>Erreur:</strong> {err}
        </div>
      )}

      {res && (
        <div className="result-card">
          <div className="result-header">
            <ColorDot label={res.label} />
            <div className="score-display">{res.score}%</div>
            
            <div className={`ats-badge ${passes(res.score) ? 'ats-pass' : 'ats-fail'}`}>
              {passes(res.score) ? (
                <>✅ ATS PASS</>
              ) : (
                <>❌ ATS FAIL</>
              )}
              <span style={{ fontSize: '0.8rem', opacity: 0.9 }}>
                (seuil {threshold}%)
              </span>
            </div>

            <div className="meta-info">
              <span>semSim: {res.semantic_similarity ?? 0}%</span>
              <span>exp: req {res.exp_required_years ?? 0}y / cv {res.exp_in_cv_years ?? 0}y</span>
              <span>lang/loc: {res.job_language || 'n/a'} / {res.job_location || 'n/a'}</span>
            </div>
          </div>

          <div className="bars-container">
            <Bar name="Must-have" value={res.breakdown?.must ?? 0} />
            <Bar name="Compétences" value={res.breakdown?.skills ?? 0} />
            <Bar name="Expérience" value={res.breakdown?.exp ?? 0} />
            <Bar name="Langue/Localisation" value={res.breakdown?.lang_loc ?? 0} />
          </div>

          {res.must_haves_missing?.length ? (
            <div className="info-section error">
              <div className="info-title">Must-haves manquants</div>
              <div className="info-content">{res.must_haves_missing.join(", ")}</div>
            </div>
          ) : null}

          {res.must_haves?.length ? (
            <div className="info-section success">
              <div className="info-title">Must-haves détectés</div>
              <div className="info-content">{res.must_haves.join(", ")}</div>
            </div>
          ) : null}

          {res.missing_skills?.length ? (
            <div className="info-section warning">
              <div className="info-title">Compétences à améliorer</div>
              <div className="info-content">{res.missing_skills.join(", ")}</div>
            </div>
          ) : null}

          {res.ats_flags?.length ? (
            <div className="info-section">
              <div className="info-title">🚩 Flags ATS détectés</div>
              <div className="info-content">{res.ats_flags.join(" • ")}</div>
            </div>
          ) : null}

          {res.suggestions?.length ? (
            <div className="info-section">
              <div className="info-title">💡 Suggestions d'amélioration</div>
              <ul className="suggestions-list">
                {res.suggestions.slice(0, 3).map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}