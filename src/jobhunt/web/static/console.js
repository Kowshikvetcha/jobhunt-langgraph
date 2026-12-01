// jobhunt console: the little behaviour the pages have (ADR-044).
// Loaded from /static (the Content-Security-Policy forbids inline script).
// Every page works without it: forms post, links link; this only adds
// filters, relative times, the tracker's live log and a few guards.
"use strict";

(function () {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // ---------------------------------------------------- relative times
  // <time class="rel" datetime="2026-12-01T07:07:48Z">Dec 1, 07:07</time>
  function ago(iso) {
    const t = Date.parse(iso);
    if (Number.isNaN(t)) return null;
    const s = Math.round((Date.now() - t) / 1000);
    if (s < 45) return "just now";
    const m = Math.round(s / 60);
    if (m < 60) return `${m} min ago`;
    const h = Math.round(m / 60);
    if (h < 36) return `${h} h ago`;
    const d = Math.round(h / 24);
    return d < 45 ? `${d} d ago` : null;
  }
  function relTimes() {
    $$("time.rel[datetime]").forEach((el) => {
      const iso = el.getAttribute("datetime");
      const text = ago(iso);
      el.title = new Date(iso).toLocaleString();
      if (text) el.textContent = text;
    });
  }

  // ---------------------------------------------- filter chips + search
  // <div data-filterable> .filter[data-filter=key] input[data-search]
  //   rows: [data-bucket][data-text]
  function filters(box) {
    const chips = $$(".filter[data-filter]", box);
    const search = $("input[data-search]", box);
    const rows = $$("[data-bucket]", box);
    const none = $(".no-match", box);
    let active = "all";
    function apply() {
      const q = (search && search.value.trim().toLowerCase()) || "";
      let shown = 0;
      rows.forEach((r) => {
        const okBucket = active === "all" || r.dataset.bucket === active;
        const okText = !q || (r.dataset.text || r.textContent).toLowerCase().includes(q);
        r.hidden = !(okBucket && okText);
        if (!r.hidden) shown += 1;
      });
      if (none) none.classList.toggle("show", rows.length > 0 && shown === 0);
    }
    chips.forEach((c) =>
      c.addEventListener("click", () => {
        active = c.dataset.filter;
        chips.forEach((x) => x.setAttribute("aria-pressed", String(x === c)));
        apply();
      })
    );
    if (search) search.addEventListener("input", apply);
    const params = new URLSearchParams(location.search);
    const first = params.get("show");
    const start = first && chips.find((c) => c.dataset.filter === first);
    if (start) start.click();
    if (search && params.get("q")) {  // a link to one job: /jobs?q=<job id>
      search.value = params.get("q");
      apply();
    }
  }

  // ------------------------------------------- the tracker, live (SSE)
  // Server-Sent Events: each message is one item from the tracker graph's astream().
  function tracker(btn) {
    const log = $("#log");
    btn.addEventListener("click", () => {
      btn.disabled = true;
      log.textContent = "";
      const say = (line) => {
        log.textContent += line + "\n";
        log.scrollTop = log.scrollHeight;
      };
      say("> connecting to the tracker graph...");
      const es = new EventSource(btn.dataset.stream);
      es.onmessage = (e) => {
        const d = JSON.parse(e.data);
        let line = d.step;
        if (d.step === "fetched") line = `> read ${d.new} new message(s)`;
        else if (d.step === "screened") line = `> ${d.ignored} not about an application, ${d.to_sort} to sort`;
        else if (d.step === "sorted_one")
          line = `  ${(d.category || d.status || "").padEnd(13)} ${d.id}` + (d.why ? `  (${d.why})` : "");
        else if (d.step === "done") line = `> done: ${d.matched} matched, ${d.unmatched.length} not matched`;
        else if (d.step === "error") line = `! stopped: ${d.error}`;
        say(line);
      };
      es.addEventListener("end", () => {
        es.close();
        say("> reloading...");
        setTimeout(() => location.reload(), 700);
      });
      es.onerror = () => {
        es.close();
        btn.disabled = false;
      };
    });
  }

  // ------------------------------- live approval: both acts before Send
  // The server checks the same two things; this only keeps the button
  // disabled until the box is ticked and the company is typed.
  function liveGate(form) {
    const box = $("input[name=send]", form);
    const typed = $("input[name=company]", form);
    const send = $("[data-live-submit]", form);
    const want = (form.dataset.company || "").trim().toLowerCase();
    const check = () => {
      send.disabled = !(box.checked && typed.value.trim().toLowerCase() === want);
    };
    box.addEventListener("change", check);
    typed.addEventListener("input", check);
    check();
  }

  // ------------------------------------------------------- small helpers
  // A form that starts something: after its first submit, its buttons lock
  // (the clicked button's value is sent first), so a double click starts one.
  function submitOnce() {
    $$("form[data-once]").forEach((f) =>
      f.addEventListener("submit", () => {
        setTimeout(() => $$("button", f).forEach((b) => (b.disabled = true)), 0);
      })
    );
  }

  function confirmations() {
    $$("[data-confirm]").forEach((b) =>
      b.addEventListener("click", (e) => {
        if (!window.confirm(b.dataset.confirm)) e.preventDefault();
      })
    );
  }
  function copies() {
    $$("[data-copy]").forEach((b) =>
      b.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(b.dataset.copy);
          b.classList.add("copied");
          const was = b.textContent;
          b.textContent = "copied";
          setTimeout(() => {
            b.classList.remove("copied");
            b.textContent = was;
          }, 1200);
        } catch (_) {
          /* clipboard blocked: the command is visible anyway */
        }
      })
    );
  }
  // ------------------------------- explanations on/off (remembered per browser)
  function hintToggle() {
    const btn = $("[data-hint-toggle]");
    const KEY = "jobhunt.hints";
    let off = false;
    try {
      off = localStorage.getItem(KEY) === "off";
    } catch (_) {
      /* storage blocked: explanations stay on */
    }
    const show = () => {
      document.body.classList.toggle("hints-off", off);
      if (btn) {
        btn.setAttribute("aria-pressed", String(!off));
        $(".state", btn).textContent = off ? "OFF" : "ON";
      }
    };
    show();
    if (!btn) return;
    btn.addEventListener("click", () => {
      off = !off;
      try {
        localStorage.setItem(KEY, off ? "off" : "on");
      } catch (_) {
        /* not remembered: still toggles on this page */
      }
      show();
    });
  }

  function slashFocusesSearch() {
    document.addEventListener("keydown", (e) => {
      const s = $("input[data-search]");
      if (e.key === "/" && s && document.activeElement.tagName !== "INPUT" &&
          document.activeElement.tagName !== "TEXTAREA") {
        e.preventDefault();
        s.focus();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    relTimes();
    $$("[data-filterable]").forEach(filters);
    const t = $("#track[data-stream]");
    if (t) tracker(t);
    $$("form[data-live]").forEach(liveGate);
    confirmations();
    submitOnce();
    copies();
    hintToggle();
    slashFocusesSearch();
  });
})();
