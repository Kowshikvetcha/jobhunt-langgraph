"""Reading Gmail: a health check before live submits, and Greenhouse's emailed
security code after the click (ported from jh/apply.py and jh/safety.py).

Some Greenhouse boards answer a submit with "enter the 8-character security
code we emailed you". The code is read from your mailbox, never guessed:

* only mail received at or after the click (5 s slack);
* only a code within 80 characters AFTER the words "security code";
* only 8 characters of A-Z/0-9 containing at least one digit;
* when the company is known, only from a mail that names it;
* never a code already used (state: the otp_codes table).

Gmail errors PROPAGATE: an expired token must not look like "no mail yet".
The API is synchronous; callers wrap these calls in asyncio.to_thread.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

from jobhunt.core.attempts import normalize_company
from jobhunt.discover.sources.text import html_to_text

OTP_ARRIVAL_SLACK_S = 5
OTP_ANCHOR = re.compile(r"security\s+code", re.I)
OTP_ANCHOR_WINDOW = 80
_OTP_CANDIDATE = re.compile(r"(?<![A-Za-z0-9])([A-Z0-9]{8})(?![A-Za-z0-9])")


class GmailUnavailable(RuntimeError):
    """No token configured, or the token cannot be read."""


def mentions_company(text: str, company: str) -> bool:
    """The mail names the company (normalised, whole words)."""
    want = normalize_company(company)
    words = " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))
    return bool(want) and f" {want} " in f" {words} "


def otp_candidates(text: str) -> list[str]:
    return [c for c in _OTP_CANDIDATE.findall(text or "") if any(ch.isdigit() for ch in c)]


def otp_from_message(text: str, company: str = "") -> list[str]:
    """Codes from one security-code mail, anchored after "security code"."""
    text = text or ""
    if company and not mentions_company(text, company):
        return []
    out: list[str] = []
    for m in OTP_ANCHOR.finditer(text):
        for c in otp_candidates(text[m.end() : m.end() + OTP_ANCHOR_WINDOW]):
            if c not in out:
                out.append(c)
    return out


def _parts(payload: dict[str, Any]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    data = (payload.get("body") or {}).get("data", "")
    if data:
        try:
            text = base64.urlsafe_b64decode(data + "==").decode("utf-8", "ignore")
            out.append(((payload.get("mimeType") or "text/plain").lower(), text))
        except ValueError:
            pass
    for p in payload.get("parts") or []:
        out.extend(_parts(p))
    return out


def message_text(payload: dict[str, Any]) -> str:
    """The text/plain part(s) if any, else the HTML reduced to visible text
    (<style>/<script> dropped first: colour codes must never look like a code)."""
    parts = _parts(payload)
    plain = [t for m, t in parts if m.startswith("text/plain")]
    if plain:
        return "\n".join(plain)
    return "\n".join(
        html_to_text(re.sub(r"(?is)<(style|script|head)\b.*?</\1>", " ", t))
        for m, t in parts if "html" in m
    )  # fmt: skip


class GmailReader:
    """Gmail API access with an authorized-user token file (read-only use)."""

    def __init__(self, token_path: str | Path) -> None:
        self.token_path = Path(token_path) if token_path else None

    def _service(self) -> Any:
        if self.token_path is None or not self.token_path.exists():
            raise GmailUnavailable(
                "no Gmail token: set [gmail] token_path in data/preferences.toml"
            )
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(self.token_path))
        return build("gmail", "v1", credentials=creds, cache_discovery=False)

    def health(self) -> tuple[bool, str]:
        """(ok, detail). Any error is a failed check."""
        try:
            profile = self._service().users().getProfile(userId="me").execute()
        except Exception as exc:
            return False, f"Gmail check failed: {type(exc).__name__}: {str(exc)[:160]}"
        if not (profile or {}).get("emailAddress"):
            return False, "Gmail returned no address"
        return True, "Gmail readable"

    def security_code(self, since_epoch: float, company: str, used: set[str]) -> str | None:
        """Newest unused code mailed since the click; None if none has arrived yet."""
        gmail = self._service()
        q = 'subject:("security code") newer_than:1d'
        found = gmail.users().messages().list(userId="me", q=q, maxResults=10).execute()
        for m in found.get("messages", []):
            full = gmail.users().messages().get(userId="me", id=m["id"], format="full").execute()
            if int(full.get("internalDate", "0")) // 1000 < since_epoch - OTP_ARRIVAL_SLACK_S:
                continue
            text = message_text(full.get("payload", {})) or full.get("snippet", "")
            for code in otp_from_message(text, company):
                if code not in used:
                    return code
        return None
