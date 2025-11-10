import re
from typing import List

def normalize_text(txt: str) -> str:
    if not isinstance(txt, str):
        return ""
    txt = txt.replace("\x00", " ")
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip().lower()

def has_sections(cv_text: str) -> List[str]:
    txt = cv_text.lower()
    missing = []
    if not any(k in txt for k in ["summary","profile","profil","about me","objectif","objective"]):
        missing.append("summary")
    if not any(k in txt for k in ["experience","expérience","work history","professional experience"]):
        missing.append("experience")
    if "projects" not in txt and "projets" not in txt:
        missing.append("projects")
    if "skills" not in txt and "compétences" not in txt:
        missing.append("skills")
    if not any(k in txt for k in ["education","éducation","formation"]):
        missing.append("education")
    return missing

def find_must_and_nice(job_text: str, job_skills: List[str]):
    # + support 'require' (pas que 'required'), Français: 'requis', 'requise', 'obligatoire', 'exigé'
    must_keys = r"(must|require|required|obligatoire|exig[eé]?|requis|requise|need(?:ed)?)"
    nice_keys = r"(nice to have|asset|souhait|souhait[eé]?|plus|good to have|bonus)"

    must, nice = set(), set()
    chunks = re.split(r"(?<=[.!?])\s+|[\n\r]+", job_text.lower())
    for ch in chunks:
        in_chunk = [s for s in job_skills if s in ch]
        if not in_chunk:
            continue
        if re.search(must_keys, ch):
            must.update(in_chunk)
        elif re.search(nice_keys, ch):
            nice.update(in_chunk)

    neutral = set(job_skills) - must - nice
    return list(must), list(nice), list(neutral)
