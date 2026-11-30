"""A fake www.naukri.com for FixtureBrowser (M7).

    site = NaukriSite()
    site.add("111111111111", flow=[{"q": "Notice period?", "type": "text"}])
    browser = FixtureBrowser({"www.naukri.com": site})

Search pages ("-jobs-in-") answer with tests/fixtures/naukri_search.html; job
pages ("job-listings-...-<id>") with tests/fixtures/naukri_job.html configured
for that job. A job's last answer POSTs to /__applied, and from then on its
page shows "Applied" — as on the real site, where a drawer closed before its
last Save leaves the job offering "Apply" again.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from tests.browser_fakes import FIXTURES

JOB_ID = re.compile(r"-(\d{6,})(?:[/?#]|$)")
LOGIN = """<!doctype html><html><body><h1>Login</h1><a>Login</a> <a>Register</a>
<form><input name="email"><input type="password" name="pw"></form><a>Forgot Password?</a>
</body></html>"""


def job_url(job_id: str, slug: str = "data-engineer-acme-analytics-pune-3-to-6-years") -> str:
    return f"https://www.naukri.com/job-listings-{slug}-{job_id}"


class NaukriSite:
    def __init__(self) -> None:
        self.jobs: dict[str, dict[str, Any]] = {}
        self.applied: dict[str, list[dict[str, Any]]] = {}  # job id -> the answers it got
        self.hits: list[str] = []  # every URL asked for
        self.search_body: str | None = None  # e.g. LOGIN, to put up a login wall
        self.hang_search = False  # search pages never answer (an idle timeout)

    def add(self, job_id: str, *, state: str = "apply", title: str = "Data Engineer",
            flow: list[dict[str, Any]] | None = None) -> str:  # fmt: skip
        self.jobs[job_id] = {"id": job_id, "title": title, "state": state, "flow": flow or []}
        return job_url(job_id)

    def job_hits(self, job_id: str) -> int:
        return sum(1 for u in self.hits if "job-listings-" in u and job_id in u)

    def job_html(self, job_id: str) -> str:
        job = dict(self.jobs.get(job_id) or {"id": job_id, "title": "Data Engineer",
                                              "state": "apply", "flow": []})  # fmt: skip
        if job_id in self.applied:
            job["state"] = "applied"
        html = (FIXTURES / "naukri_job.html").read_text(encoding="utf-8")
        return html.replace("<!-- EXTRA -->", f"<script>window.JOB = {json.dumps(job)};</script>")

    async def __call__(self, request: Any) -> str | dict | None:
        url = request.url
        self.hits.append(url)
        if "/__applied" in url:
            job_id = url.split("job=")[-1]
            self.applied[job_id] = json.loads(request.post_data or "[]")
            return "ok"
        if "job-listings-" in url and (m := JOB_ID.search(url)):
            if (self.jobs.get(m.group(1)) or {}).get("state") == "expired":
                # like the real site: an expired posting redirects to a search page
                search = "https://www.naukri.com/data-engineer-jobs-in-pune"
                return {"status": 302, "headers": {"location": search}, "body": ""}
            return self.job_html(m.group(1))
        if "-jobs-in-" in url:
            if self.hang_search:
                await asyncio.sleep(3600)
            return self.search_body or (FIXTURES / "naukri_search.html").read_text(encoding="utf-8")
        return None
