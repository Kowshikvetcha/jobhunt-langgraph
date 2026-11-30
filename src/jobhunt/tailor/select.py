"""The deterministic half of tailoring, ported from the old pipeline (jh/tailor.py).

Everything here is a rule: free, repeatable, testable, and unable to invent
anything, because it only ranks or reorders what your master résumé and
data/projects.json already say.

* top_keywords  — the job's most prominent terms (known tech terms by frequency,
                  topped up with its most frequent plain words)
* coverage      — how many of those terms a résumé text contains
* stack_line    — "Core stack for this role: A, B, C." from skills you LIST that
                  the job mentions
* select_projects — at most N projects whose SPECIFIC tags the job mentions
* baseline      — your bullets reordered by keyword hits (the old pipeline's
                  whole tailoring, and the fallback when no LLM is used)
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

STOP = {
    "with", "that", "this", "from", "have", "will", "your", "their", "about", "into",
    "over", "been", "they", "them", "than", "then", "also", "such", "using", "used",
    "work", "role", "team", "teams", "years", "year", "experience", "strong", "good",
    "ability", "including", "across", "within", "while", "must", "should", "would",
    "candidate", "candidates", "applicants", "apply", "company", "position", "job",
    "data", "build", "building", "develop", "development", "design", "designing",
}  # fmt: skip

# Generic technology vocabulary used only to RANK a job's keywords and to spot
# terms a rewrite added. Being listed here claims nothing about you.
TECH_TERMS = [
    "python", "sql", "java", "scala", "aws", "azure", "gcp", "kafka", "snowflake", "redshift",
    "bigquery", "terraform", "kubernetes", "docker", "airflow", "dbt", "spark", "pyspark",
    "databricks", "delta lake", "mlflow", "tensorflow", "pytorch", "scikit-learn", "llm", "llms",
    "rag", "genai", "langchain", "langgraph", "mlops", "ci/cd", "etl", "elt", "data lake",
    "lakehouse", "streaming", "tableau", "power bi", "feature store", "nlp", "computer vision",
    "forecasting", "xgboost", "pandas", "numpy", "unity catalog", "medallion", "agentic",
    "transformers", "deep learning", "machine learning", "data pipelines", "model monitoring",
    "git", "linux", "hadoop", "hive", "mongodb", "postgresql", "mysql", "fastapi", "flask",
    "sagemaker", "golang", "rust", "typescript", "javascript", "react", "node.js", "c++", "c#",
    "graphql", "redis", "elasticsearch", "flink", "beam", "dagster", "prefect", "looker",
    "vertex ai", "bedrock", "openai", "hugging face", "vector database", "fine-tuning",
]  # fmt: skip

GENERIC = STOP | {
    "looking", "join", "help", "make", "need", "able", "well", "more", "most", "other", "like",
    "open", "learn", "high", "large", "based", "ensure", "provide", "support", "business",
    "customers", "solutions", "knowledge", "skills", "requirements", "responsibilities",
    "preferred", "required", "benefits", "opportunity", "environment", "projects", "closely",
    "partner", "partners", "key", "sign", "email", "password", "policy", "show", "phone",
    "linkedin", "cookie", "cookies", "privacy", "agreement", "report", "strategy", "scale",
    "tools", "technologies", "systems", "processes", "stakeholders", "software", "what",
    "where", "when", "which", "who", "please", "equal", "employer", "salary", "location",
}  # fmt: skip


def term_re(term: str) -> str:
    return rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])"


def has_term(text: str, term: str) -> bool:
    """Whole-word, case-insensitive: "rag" does not hit "leverage", nor "spark" "pyspark"."""
    return re.search(term_re(term), text or "", re.I) is not None


def term_freq(text: str, term: str) -> tuple[int, int]:
    """(occurrences, first position) of a whole-word term; (0, 0) when absent."""
    ms = list(re.finditer(term_re(term), text or "", re.I))
    return (len(ms), ms[0].start()) if ms else (0, 0)


def top_keywords(jd: str, vocabulary: Iterable[str], n: int = 25) -> list[str]:
    """The job's n most prominent keywords. Deterministic (ties: earliest in the JD)."""
    vocab = {t.lower() for t in TECH_TERMS} | {t.lower() for t in vocabulary if len(t) >= 2}
    scored = []
    for t in vocab:
        count, pos = term_freq(jd, t)
        if count:
            scored.append((-count, pos, t))
    ranked = [t for _, _, t in sorted(scored)]
    if len(ranked) < n:
        covered = {w for r in ranked for w in r.split()} | set(ranked)
        freq: dict[str, int] = {}
        first: dict[str, int] = {}
        for i, w in enumerate(re.findall(r"[a-z][a-z0-9+#.\-]{3,}", (jd or "").lower())):
            w = w.strip(".-")
            if len(w) < 4 or w in GENERIC or w in covered:
                continue
            freq[w] = freq.get(w, 0) + 1
            first.setdefault(w, i)
        ranked += sorted(freq, key=lambda w: (-freq[w], first[w]))[: n - len(ranked)]
    return ranked[:n]


def coverage(text: str, keywords: list[str]) -> dict[str, Any]:
    matched = [k for k in keywords if has_term(text, k)]
    return {"matched": len(matched), "total": len(keywords),
            "missing": [k for k in keywords if k not in matched]}  # fmt: skip


def stack_line(jd: str, skills: list[str], max_terms: int = 6, min_terms: int = 3) -> str | None:
    """'**Core stack for this role:** A, B, C.' — skills you list AND the job
    mentions, by JD frequency. None when fewer than min_terms match."""
    hits = []
    for t in skills:
        if len(t) < 2:
            continue
        count, pos = term_freq(jd, t)
        if count:
            hits.append((-count, pos, t))
    terms = [t for _, _, t in sorted(hits)][:max_terms]
    if len(terms) < min_terms:
        return None
    return f"**Core stack for this role:** {', '.join(terms)}."


def keyword_hits(text: str, keywords: Iterable[str]) -> int:
    return sum(1 for k in keywords if has_term(text, k))


def baseline_order(bullets: list[dict[str, Any]], keywords: list[str]) -> list[dict[str, Any]]:
    """Bullets with the most keyword hits first; your order kept on ties (stable sort)."""
    return sorted(bullets, key=lambda b: -keyword_hits(b["text"], keywords))


# --------------------------------------------------------------------------
# Projects (data/projects.json)
# --------------------------------------------------------------------------
# Tags nearly every job mentions: they can rank a project but never put it on a
# résumé by themselves. data/projects.json "generic_tags" replaces this list.
DEFAULT_GENERIC_TAGS = ("python", "docker", "pandas", "numpy", "sql", "git", "linux", "api", "apis")
DEFAULT_MAX_PROJECTS = 2
GENERIC_TAG_WEIGHT = 0.1  # tie-break only
REPEAT_BONUS, REPEAT_CAP = 0.25, 4  # a specific tag the JD repeats counts a little more


def load_projects(path: Path) -> dict[str, Any]:
    """{"projects": [...], "generic_tags": set, "max_projects": int}; empty on any error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    generic = data.get("generic_tags")
    try:
        cap = max(0, int(data.get("max_projects", DEFAULT_MAX_PROJECTS)))
    except (TypeError, ValueError):
        cap = DEFAULT_MAX_PROJECTS
    return {
        "projects": [p for p in data.get("projects") or [] if isinstance(p, dict)],
        "generic_tags": {str(t).lower() for t in generic}
        if isinstance(generic, list) else set(DEFAULT_GENERIC_TAGS),
        "max_projects": cap,
    }  # fmt: skip


def project_score(jd: str, project: dict[str, Any], generic: set[str]) -> tuple[float, int, list]:
    """(score, first mention, matched specific tags). No specific tag matched: score 0."""
    score, first, specific = 0.0, 10**9, []
    for tag in project.get("tags", []):
        count, pos = term_freq(jd, tag)
        if not count:
            continue
        first = min(first, pos)
        if tag.lower() in generic:
            score += GENERIC_TAG_WEIGHT
        else:
            specific.append(tag)
            score += 1.0 + REPEAT_BONUS * min(count - 1, REPEAT_CAP)
    return (score if specific else 0.0), first, specific


def select_projects(jd: str, catalogue: dict[str, Any]) -> list[dict[str, Any]]:
    """Projects worth a résumé slot for this job, most relevant first."""
    scored = []
    for i, project in enumerate(catalogue["projects"]):
        score, first, specific = project_score(jd, project, catalogue["generic_tags"])
        if score > 0:
            scored.append((-score, first, i, project, specific))
    scored.sort(key=lambda x: x[:3])
    return [
        {"title": p.get("title", ""), "desc": p.get("desc", ""), "url": p.get("url", ""),
         "matched": specific}
        for *_, p, specific in scored[: catalogue["max_projects"]]
    ]  # fmt: skip


def project_bullet(project: dict[str, Any]) -> str:
    bullet = f"**{project['title']}** — {project['desc']}"
    url = project.get("url") or ""
    if url.startswith(("https://", "http://")):
        label = url.split("://", 1)[1].rstrip("/")
        bullet += f" [{label}]({url})"
    return bullet
