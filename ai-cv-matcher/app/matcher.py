import json
import re
from typing import Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .utils import normalize_text, has_sections, find_must_and_nice

# Poids du scoring (ajuste si tu veux)
DEFAULT_WEIGHTS = {
    "must": 0.5,
    "skills": 0.25,
    "exp": 0.10,
    "lang_loc": 0.10,
    "edu": 0.05,
}

# Synonymes/variantes → terme canonique
SYNONYMS = {
    "typescript": ["ts", "type script", "type-script"],
    "next.js": ["nextjs", "next js"],
    "ci/cd": ["ci cd", "cicd", "continuous integration", "continuous delivery"],
    "kubernetes": ["k8s"],
    "postgres": ["postgresql", "postgre"],
    "github actions": ["githubactions", "actions github"],
    "gitlab ci": ["gitlab-ci", "gitlab pipelines", "gitlab pipelines"],
    "c#": ["c sharp", "csharp"],
    "c++": ["cpp", "c plus plus"],
}

LANG_MARKERS = {
    "en": ["english", "anglais"],
    "fr": ["french", "français", "francais"],
    "bi": ["bilingual", "bilingue"]
}

CITY_MARKERS = [
    "montreal", "montréal", "lavall", "quebec", "québec",
    "ottawa", "gatineau", "toronto", "vancouver", "calgary",
    "remote", "hybrid", "on-site", "onsite"
]


def detect_job_language(job_text: str):
    t = job_text.lower()
    has_en = any(w in t for w in LANG_MARKERS["en"])
    has_fr = any(w in t for w in LANG_MARKERS["fr"])
    has_bi = any(w in t for w in LANG_MARKERS["bi"])
    if has_bi or (has_en and has_fr):
        return "both"
    if has_en:
        return "en"
    if has_fr:
        return "fr"
    return None

def detect_cv_languages(cv_text: str):
    t = cv_text.lower()
    langs = set()
    if any(w in t for w in LANG_MARKERS["en"]): langs.add("en")
    if any(w in t for w in LANG_MARKERS["fr"]): langs.add("fr")
    return langs

def language_score(job_lang, cv_langs: set) -> float:
    if job_lang is None:
        return 1.0  # pas d’exigence
    if job_lang == "both":
        return 1.0 if {"en","fr"}.issubset(cv_langs) else (0.5 if cv_langs else 0.0)
    # une seule langue demandée
    need = {"en"} if job_lang == "en" else {"fr"}
    return 1.0 if need.issubset(cv_langs) else (0.0 if cv_langs == set() else 0.5)

def detect_job_location(job_text: str):
    t = job_text.lower()
    hits = [c for c in CITY_MARKERS if c in t]
    # priorité aux modalités
    if "remote" in t: return "remote"
    if "hybrid" in t: return "hybrid"
    if "on-site" in t or "onsite" in t: return "onsite"
    return hits[0] if hits else None

def detect_cv_location(cv_text: str):
    t = cv_text.lower()
    hits = [c for c in CITY_MARKERS if c in t]
    return hits[0] if hits else None

def location_score(job_loc, cv_loc) -> float:
    if job_loc is None:
        return 1.0
    if job_loc == "remote":
        return 1.0  # tout le monde est ok
    if job_loc == "hybrid":
        # si CV mentionne une ville (n’importe laquelle) => 1.0, sinon 0.5
        return 1.0 if cv_loc else 0.5
    if job_loc == "onsite":
        return 1.0 if cv_loc else 0.0
    # ville explicite demandée
    if isinstance(job_loc, str):
        return 1.0 if (cv_loc and job_loc in cv_loc) else 0.5 if cv_loc else 0.0
    return 0.5


# --------- Expérience (années) helpers ---------
def extract_required_years(job_text: str) -> int:
    """
    Capte '2+ years', '3 years of experience', '2 ans d'expérience', '3 ans', etc.
    Retourne le max trouvé, sinon 0.
    """
    jt = job_text.lower()
    pats = [
        r"(\d+)\s*\+?\s*(?:years?|ans)\s+(?:of\s+)?(?:experience|exp)",
        r"(\d+)\s*\+?\s*(?:years?|ans)\b",
    ]
    years = 0
    for p in pats:
        for m in re.finditer(p, jt):
            years = max(years, int(m.group(1)))
    return years


def extract_cv_years(cv_text: str) -> int:
    """
    Heuristique simple: lit les nombres suivis de 'year(s)/ans' dans le CV et prend le max.
    (On pourra remplacer par un vrai parsing de dates d'emplois plus tard.)
    """
    ct = cv_text.lower()
    pats = [r"(\d+)\s*\+?\s*(?:years?|ans)\b"]
    years = 0
    for p in pats:
        for m in re.finditer(p, ct):
            years = max(years, int(m.group(1)))
    return years


def exp_coverage(required: int, have: int) -> float:
    """
    1.0 si le CV couvre ou dépasse l'exigence; décroît linéairement sinon.
    """
    if required <= 0:
        return 1.0  # pas d'exigence → full credit
    gap = max(0, required - have)
    return max(0.0, 1.0 - gap / required)


class Matcher:
    def __init__(self, skills_path: str):
        with open(skills_path, "r", encoding="utf-8") as f:
            self.skill_bank = [s.lower() for s in json.load(f)]

    # --------- Extraction de skills robuste (évite faux positifs) ---------
    def extract_skills(self, text: str) -> List[str]:
        txt = text.lower()
        found = set()

        # motifs spéciaux (plus robustes que "if s in txt")
        special_patterns = {
            "node": r"\bnode(?:\.js)?\b",
            "ci/cd": r"\bci\s*/\s*cd\b",
            "next.js": r"\bnext\.?js\b",
            "github actions": r"\bgithub\s+actions\b",
            "gitlab ci": r"\bgitlab\s+ci\b",
            "c#": r"\bc\#\b",
            "c++": r"\bc\+\+\b",
            # "c" pur, sans ++ ni # (évite react/ci/cd)
            "c": r"\bc(?!\+\+|\s*#)\b",
        }

        # 1) patterns spéciaux
        for s, pat in special_patterns.items():
            if re.search(pat, txt):
                found.add(s)

        # 2) skill_bank avec bornes de mot (évite "c" dans "react")
        for s in self.skill_bank:
            if s in special_patterns:
                continue  # déjà géré
            esc = re.escape(s)
            if re.search(rf"(?<!\w){esc}(?!\w)", txt):
                found.add(s)

        # 3) synonymes → canonical
        for canon, aliases in SYNONYMS.items():
            for a in aliases:
                esc = re.escape(a)
                if re.search(rf"(?<!\w){esc}(?!\w)", txt):
                    found.add(canon)

        return sorted(found)

    # --------- Similarité sémantique baseline (TF-IDF) ---------
    def tfidf_cosine(self, cv_text: str, job_text: str) -> float:
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
        X = vec.fit_transform([cv_text, job_text])
        sim = cosine_similarity(X[0], X[1])[0][0]
        return float(sim)

    # --------- Analyse principale ---------
    def analyze(self, cv_text: str, job_text: str, weights: Dict[str, float] = None) -> Dict:
        if weights is None:
            weights = DEFAULT_WEIGHTS

        cv_text_n = normalize_text(cv_text)
        job_text_n = normalize_text(job_text)
        
        job_lang = detect_job_language(job_text)
        cv_langs = detect_cv_languages(cv_text)
        lang_score = language_score(job_lang, cv_langs)

# Localisation
        job_loc = detect_job_location(job_text)
        cv_loc  = detect_cv_location(cv_text)
        loc_score = location_score(job_loc, cv_loc)

# Combine (50/50)
        lang_loc_part = 0.5 * lang_score + 0.5 * loc_score        

        # Skills et exigences must/nice
        cv_skills = self.extract_skills(cv_text_n)
        job_skills = self.extract_skills(job_text_n)
        must_sk, nice_sk, neutral_sk = find_must_and_nice(job_text_n, job_skills)

        # Must-have coverage
        missing_must = [s for s in must_sk if s not in cv_skills]
        must_cov = 1.0 if len(must_sk) == 0 else (1 - len(missing_must) / len(must_sk))

        # Skills overlap + sémantique
        total_needed = len(set(job_skills))
        exact_overlap = 0.0 if total_needed == 0 else len(set(cv_skills) & set(job_skills)) / total_needed
        sem = self.tfidf_cosine(cv_text_n, job_text_n)
        skills_part = 0.7 * exact_overlap + 0.3 * sem

        # Expérience (années)
        req_years = extract_required_years(job_text)
        cv_years = extract_cv_years(cv_text)
        exp_part = exp_coverage(req_years, cv_years)

        # Placeholders (à remplir plus tard)
        
        edu_part = 0.0

        # Score global
        raw = (
            weights["must"] * must_cov
            + weights["skills"] * skills_part
            + weights["exp"] * exp_part
            + weights["lang_loc"] * lang_loc_part
            + weights["edu"] * edu_part
        )

        score100 = round(100 * raw)
        label = "RED" if score100 < 50 else ("ORANGE" if score100 < 75 else "GREEN")

        # Missing skills (priorité aux must, puis autres)
        missing_other = [s for s in job_skills if s not in cv_skills and s not in missing_must]
        missing_ordered = missing_must + missing_other

        # ATS flags
        ats_flags = []
        missing_sections = has_sections(cv_text_n)
        if missing_sections:
            ats_flags.append(f"Missing sections: {', '.join(missing_sections)}")

        # Suggestions
        suggestions = [
            f"Add a bullet showing real use of **{s}** (e.g., 'Implemented {s} in a project with tests and CI')."
            for s in missing_ordered[:5]
        ]

        # Breakdown détaillé
        breakdown = {
            "must": round(100 * must_cov * weights["must"]) if weights["must"] else 0,
            "skills": round(100 * skills_part * weights["skills"]) if weights["skills"] else 0,
            "exp": round(100 * exp_part * weights["exp"]) if weights["exp"] else 0,
            "lang_loc": round(100 * lang_loc_part * weights["lang_loc"]) if weights["lang_loc"] else 0,
            "edu": 0,
        }

        return {
            "score": score100,
            "label": label,
            "breakdown": breakdown,
            "must_haves": must_sk,
            "must_haves_missing": missing_must,
            "skills_found_in_cv": cv_skills,
            "skills_in_job": job_skills,
            "missing_skills": missing_ordered[:10],
            "semantic_similarity": round(sem, 4),
            "exp_required_years": req_years,
            "exp_in_cv_years": cv_years,
            "ats_flags": ats_flags,
            "suggestions": suggestions,
            "job_language": job_lang,
            "cv_languages": sorted(list(cv_langs)),
            "job_location": job_loc,
            "cv_location": cv_loc,
        }
    
