from fastapi import FastAPI, UploadFile, File,  HTTPException
from pydantic import BaseModel, Field
from typing import Optional, Dict
from io import BytesIO
import os
import pandas as pd
import numpy as np
from .matcher import Matcher, DEFAULT_WEIGHTS
import sqlite3, json, datetime as dt, os
from fastapi.middleware.cors import CORSMiddleware
from pypdf import PdfReader
from docx import Document
from .utils import normalize_text

MAX_CHARS = 50_000
MAX_CSV_ROWS = 2000


# --- Tiny SQLite logger ---
DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "..", "matcher.db"))
_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_cur = _conn.cursor()
_cur.execute("""
CREATE TABLE IF NOT EXISTS analyses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT,
  score INTEGER,
  label TEXT,
  cv_len INTEGER,
  job_len INTEGER,
  result_json TEXT
)
""")
_conn.commit()

def log_analysis(cv_text: str, job_text: str, res: dict):
    try:
        _cur.execute(
            "INSERT INTO analyses (ts, score, label, cv_len, job_len, result_json) VALUES (?,?,?,?,?,?)",
            (
                dt.datetime.utcnow().isoformat(timespec="seconds"),
                int(res.get("score", 0)),
                str(res.get("label", "")),
                len(cv_text or ""),
                len(job_text or ""),
                json.dumps(res, ensure_ascii=False),
            )
        )
        _conn.commit()
    except Exception as e:
        # on ne casse pas l'API si la DB râle
        print("log_error:", e)


app = FastAPI(title="AI CV ↔ Job Matcher (MVP)", version="0.1.0")
SKILLS_PATH = os.path.join(os.path.dirname(__file__), "skills_bank.json")
matcher = Matcher(SKILLS_PATH)

origins = os.getenv("ALLOW_ORIGINS", "http://localhost:5173,http://localhost:8080")
allow_origins = [o.strip() for o in origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MatchRequest(BaseModel):
    cv_text: str = Field(..., description="Raw CV text")
    job_text: str = Field(..., description="Raw Job Description text")
    weights: Optional[Dict[str, float]] = Field(None, description="Optional custom weights")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/match")
def match(req: MatchRequest):
    if len(req.cv_text or "") > MAX_CHARS or len(req.job_text or "") > MAX_CHARS:
        raise HTTPException(status_code=413, detail="Payload too large (text > 50k chars)")
    result = matcher.analyze(req.cv_text, req.job_text, req.weights or DEFAULT_WEIGHTS)
    log_analysis(req.cv_text, req.job_text, result)
    return result


@app.post("/bulk_evaluate")
async def bulk_evaluate(file: UploadFile = File(...), threshold: int = 75):
    """
    Upload a CSV with columns: cv_text, job_text[, label]
    Returns preview of scores and accuracy if 'label' is present.
    threshold: score >= threshold => predicted 1
    """
    content = await file.read()
    df = pd.read_csv(BytesIO(content))

    if len(df) > MAX_CSV_ROWS:
        raise HTTPException(status_code=413, detail=f"Too many rows (>{MAX_CSV_ROWS})")

    needed = {"cv_text", "job_text"}
    if not needed.issubset(df.columns):
        return {"error": "Missing required columns", "needed": list(needed), "got": list(df.columns)}

    scores = []
    for _, row in df.iterrows():
        res = matcher.analyze(str(row["cv_text"]), str(row["job_text"]))
        scores.append(res["score"]) 

    out = {"n": len(scores), "preview": scores[:10]}
    if "label" in df.columns:
        y_true = df["label"].fillna(0).astype(int).to_numpy()
        y_pred = (np.array(scores) >= threshold).astype(int)
        out["metrics"] = {"accuracy@"+str(threshold): float((y_true == y_pred).mean())}
    return out


@app.get("/logs/recent")
def recent_logs(limit: int = 20):
    try:
        _cur.execute("SELECT id, ts, score, label, cv_len, job_len FROM analyses ORDER BY id DESC LIMIT ?", (limit,))
        rows = _cur.fetchall()
        return {"n": len(rows), "items": [
            {"id": r[0], "ts": r[1], "score": r[2], "label": r[3], "cv_len": r[4], "job_len": r[5]}
            for r in rows
        ]}
    except Exception as e:
        return {"error": str(e)}
    


@app.post("/parse_cv")
async def parse_cv(file: UploadFile = File(...)):
    name = (file.filename or "").lower()
    data = await file.read()

    try:
        if name.endswith(".pdf"):
            reader = PdfReader(BytesIO(data))
            pages = [p.extract_text() or "" for p in reader.pages]
            text = "\n".join(pages)
        elif name.endswith(".docx"):
            doc = Document(BytesIO(data))
            text = "\n".join(p.text for p in doc.paragraphs)
        else:
            raise HTTPException(status_code=415, detail="Unsupported file type (use .pdf or .docx)")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Parse error: {e}")

    # normalise + coupe si très long
    text = normalize_text(text)[:MAX_CHARS]
    return {"text": text, "chars": len(text)}


