"""The deterministic half of tailoring: parsing, masking, ranking, checks, repair.

No graph and no model here: these are the rules the evaluator applies before
any judge sees a draft (docs/learn/11-workflow-patterns.md), so each kind of
violation gets its own test.
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest

from jobhunt.core.pii import Masker, literal_patterns
from jobhunt.tailor import checks
from jobhunt.tailor.render import md_to_html, page_count
from jobhunt.tailor.resume import master_view, parse_md, render_md
from jobhunt.tailor.select import (
    TECH_TERMS,
    baseline_order,
    coverage,
    has_term,
    select_projects,
    stack_line,
    top_keywords,
)

REPO = Path(__file__).resolve().parents[1]
RESUME = (REPO / "samples" / "resume.example.md").read_text(encoding="utf-8")
JD = (
    "Senior Data Engineer. Build streaming pipelines with Kafka and PySpark. "
    "Requirements: Python, PySpark, Airflow, AWS, Delta Lake, data quality. Kafka a plus."
)


@pytest.fixture
def master() -> dict:
    return master_view(RESUME, Masker(literal_patterns(["Example Retail Co"])))


def vocabulary(master: dict) -> list[str]:
    kws = top_keywords(JD, master["skills"])
    return sorted({*TECH_TERMS, *kws, *(s.lower() for s in master["skills"])})


def good_draft() -> dict:
    return {
        "summary": {"id": "summary", "sources": ["r1.b1"], "text":
                    "Data engineer with 4 years of experience building streaming pipelines "
                    "with PySpark and Airflow on AWS."},
        "roles": [
            {"role_id": "r1", "bullets": [
                {"id": "r1.d1", "sources": ["r1.b1"], "text":
                 "Built batch and streaming pipelines in Python, PySpark and Airflow on AWS "
                 "(S3, Glue, EMR)."},
                {"id": "r1.d2", "sources": ["r1.b2"], "text":
                 "Designed a Delta Lake lakehouse that cut nightly processing time by 40%."},
                {"id": "r1.d3", "sources": ["r1.b4"], "text":
                 "Wrote data-quality checks that run before every load."},
            ]},
            {"role_id": "r2", "bullets": [
                {"id": "r2.d1", "sources": ["r2.b1"], "text":
                 "Automated weekly SQL and Python reporting, saving 6 hours of manual work "
                 "per week."},
                {"id": "r2.d2", "sources": ["r2.b2"], "text":
                 "Built Tableau dashboards for the credit-risk team."},
            ]},
        ],
        "notes": "",
    }  # fmt: skip


def run_checks(draft: dict, master: dict) -> list[dict]:
    return checks.check_draft(draft, master, vocabulary=vocabulary(master), min_bullets=2,
                              max_words=45)  # fmt: skip


def bullet(draft: dict, bid: str) -> dict:
    return next(b for r in draft["roles"] for b in r["bullets"] if b["id"] == bid)


# --------------------------------------------------------------------------
# parsing and masking
# --------------------------------------------------------------------------
def test_master_view_ids_masking_and_no_header(master):
    assert [r["id"] for r in master["roles"]] == ["r1", "r2"]
    assert [b["id"] for b in master["roles"][0]["bullets"]] == ["r1.b1", "r1.b2", "r1.b3", "r1.b4"]
    assert master["roles"][0]["heading"].startswith("Data Engineer — [private-1]")
    assert "Example Retail Co" not in str(master)
    # the header (name, contact line) is not part of what an LLM may read
    assert "Jane" not in master["text"] and "example.com" not in master["text"]
    assert "Kafka" in master["skills"] and "PySpark" in master["skills"]


def test_masker_is_consistent_and_reversible():
    m = Masker(literal_patterns(["Example Retail Co", "Acme Holdings"]))
    a = m.mask("At Example Retail Co, then acme holdings, then EXAMPLE RETAIL CO.")
    assert a == "At [private-1], then [private-2], then [private-1]."
    assert m.unmask("[private-2] and [private-1]") == "acme holdings and Example Retail Co"
    assert m.mask("mail me: a.b@example.com") == "mail me: [private-3]"


def test_parse_and_render_round_trip():
    doc = parse_md(RESUME)
    again = parse_md(render_md(doc))
    assert again == doc and "<!--" not in render_md(doc)


# --------------------------------------------------------------------------
# ranking and selection (ported rules)
# --------------------------------------------------------------------------
def test_whole_word_terms_and_keyword_ranking(master):
    assert has_term("PySpark and Spark", "spark") and not has_term("PySpark only", "spark")
    assert not has_term("we leverage storage", "rag")
    kws = top_keywords(JD, master["skills"])
    assert kws[:2] == ["kafka", "pyspark"]  # most frequent first, ties by first mention
    assert kws == top_keywords(JD, master["skills"])  # deterministic
    cov = coverage(master["text"], kws)
    assert cov["matched"] <= cov["total"] and "senior" in cov["missing"]


def test_stack_line_uses_only_listed_skills(master):
    line = stack_line(JD, master["skills"])
    assert line is not None and line.startswith("**Core stack for this role:** Kafka, PySpark")
    assert "Tableau" not in line  # listed, but the job does not mention it
    assert stack_line("A role about cooking.", master["skills"]) is None


def test_projects_need_a_specific_tag():
    catalogue = {
        "projects": [
            {"title": "Generic", "tags": ["python", "docker"], "desc": "d"},
            {"title": "Stream", "tags": ["kafka", "python"], "desc": "d"},
            {"title": "Lake", "tags": ["delta lake"], "desc": "d"},
            {"title": "Other", "tags": ["airflow"], "desc": "d"},
        ],
        "generic_tags": {"python", "docker"},
        "max_projects": 2,
    }
    chosen = [p["title"] for p in select_projects(JD, catalogue)]
    # Kafka is repeated in the JD; Airflow and Delta Lake tie (one mention each)
    # and Airflow is mentioned first; Generic has no specific tag and never qualifies.
    assert chosen == ["Stream", "Other"]
    catalogue["max_projects"] = 3
    assert [p["title"] for p in select_projects(JD, catalogue)] == ["Stream", "Other", "Lake"]


def test_baseline_puts_matching_bullets_first(master):
    order = [b["id"] for b in baseline_order(master["roles"][1]["bullets"], ["tableau"])]
    assert order == ["r2.b2", "r2.b1", "r2.b3"]


# --------------------------------------------------------------------------
# check_draft: one test per kind of violation
# --------------------------------------------------------------------------
def test_a_faithful_draft_passes(master):
    assert run_checks(good_draft(), master) == []


@pytest.mark.parametrize(
    ("bid", "text", "kind"),
    [
        ("r1.d2", "Designed a Delta Lake lakehouse that cut processing time by 60%.", "number"),
        # a tech term the cited bullet lacks — even one listed under Skills
        ("r1.d1", "Built streaming pipelines with Kafka and PySpark on AWS.", "term"),
        ("r1.d1", "Built pipelines in PySpark on AWS, deployed on Kubernetes.", "term"),
        # a job keyword that is nowhere in the résumé
        ("r1.d3", "Wrote senior-level data-quality checks before every load.", "term"),
        ("r2.d2", "Built Tableau dashboards for the credit-risk team at [private-1].", "private"),
        ("r2.d2", " ".join(["Built Tableau dashboards for the credit-risk team."] * 7), "length"),
    ],
)
def test_each_violation_is_found(master, bid, text, kind):
    draft = good_draft()
    bullet(draft, bid)["text"] = text
    found = run_checks(draft, master)
    assert [(p["item"], p["kind"]) for p in found] == [(bid, kind)], found


def test_citations_must_be_real_bullets_of_the_same_role(master):
    draft = good_draft()
    bullet(draft, "r2.d1")["sources"] = ["r1.b3"]  # borrowing from another employer
    bullet(draft, "r2.d2")["sources"] = []
    kinds = {(p["item"], p["kind"]) for p in run_checks(draft, master)}
    assert ("r2.d1", "citation") in kinds and ("r2.d2", "citation") in kinds


def test_structure_roles_and_bullet_counts(master):
    draft = good_draft()
    draft["roles"][1]["bullets"] = draft["roles"][1]["bullets"][:1]
    assert [(p["item"], p["kind"]) for p in run_checks(draft, master)] == [("r2", "structure")]
    draft["roles"] = draft["roles"][:1] + [{"role_id": "r9", "bullets": []}]
    items = {p["item"] for p in run_checks(draft, master)}
    assert items == {"r2", "r9"}


def test_summary_numbers_must_come_from_what_it_cites(master):
    draft = good_draft()
    draft["summary"]["text"] = "Data engineer with 7 years of experience on AWS."
    assert [(p["item"], p["kind"]) for p in run_checks(draft, master)] == [("summary", "number")]


# --------------------------------------------------------------------------
# repair: what still fails goes back to your wording
# --------------------------------------------------------------------------
def test_repair_reverts_failing_items_only(master):
    draft = good_draft()
    bullet(draft, "r1.d2")["text"] = "Led a company-wide lakehouse programme."
    problems = [checks.problem("r1.d2", "judge", "inflated"),
                checks.problem("summary", "judge", "unsupported")]  # fmt: skip
    final, reverted = checks.repair(draft, master, problems, keywords=[], min_bullets=2)
    assert reverted == ["summary", "r1.d2"]
    assert final["summary"]["text"] == master["summary"]["text"]
    r1 = [b["text"] for b in final["roles"][0]["bullets"]]
    assert master["roles"][0]["bullets"][1]["text"] in r1  # the cited source, verbatim
    assert all("Led a company-wide" not in t for t in r1)
    statuses = [b["status"] for b in final["roles"][0]["bullets"]]
    assert statuses == ["kept", "reverted", "rewritten"]


def test_repair_reverts_a_broken_role_and_tops_up(master):
    draft = good_draft()
    draft["roles"] = draft["roles"][:1]  # r2 missing
    bullet(draft, "r1.d1")["sources"] = ["r2.b1"]  # invalid citation: nothing to put back
    problems = [checks.problem("r1.d1", "citation", "x"), checks.problem("r2", "structure", "y")]
    final, reverted = checks.repair(draft, master, problems, keywords=["tableau"], min_bullets=3)
    assert set(reverted) == {"r1.d1", "r2"}
    assert [b["sources"] for b in final["roles"][1]["bullets"]] == [["r2.b2"], ["r2.b1"], ["r2.b3"]]
    r1_sources = [s for b in final["roles"][0]["bullets"] for s in b["sources"]]
    assert len(r1_sources) == 3 and "r2.b1" not in r1_sources  # topped up from r1 only


def test_baseline_final_is_verbatim(master):
    final = checks.baseline_final(master, ["tableau"])
    texts = {b["text"] for r in final["roles"] for b in r["bullets"]}
    assert texts == {b["text"] for r in master["roles"] for b in r["bullets"]}
    assert final["summary"]["status"] == "kept"


def test_checks_do_not_mutate_the_draft(master):
    draft = good_draft()
    before = copy.deepcopy(draft)
    run_checks(draft, master)
    checks.repair(draft, master, [checks.problem("r1.d1", "judge", "x")], keywords=[],
                  min_bullets=2)  # fmt: skip
    assert draft == before


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------
def test_html_is_escaped_and_links_are_http_only():
    html = md_to_html("# A <b>name</b>\n- **Bold** <script>x</script> [site](https://ex.io) "
                      "[bad](javascript:alert(1))")  # fmt: skip
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert '<a href="https://ex.io">site</a>' in html and "javascript:" not in re.sub(
        r"\[bad\]\(javascript:alert\(1\)\)", "", html
    )
    assert "<strong>Bold</strong>" in html and html.startswith("<h1>A &lt;b&gt;")


def test_page_count_reads_pdf_page_objects():
    assert page_count(b"%PDF /Type /Pages /Type /Page /Type /Page") == 2


def test_file_stem_reads_well_to_a_recruiter():
    from jobhunt.tailor.nodes import file_stem

    assert file_stem("Jane", "Example", {"company": "capco"}) == "Jane_Example_Capco"
    assert file_stem("Jane", "Example", {"company": "YipitData"}) == "Jane_Example_YipitData"
    assert file_stem("Jane", "", {"company": "sago group"}) == "Jane_Sago_Group"
    assert file_stem("", "", {}) == "Resume_Company"
