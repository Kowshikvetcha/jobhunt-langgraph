"""Reading Gmail: a health check before live submits, Greenhouse's emailed
security code after the click (ported from jh/apply.py and jh/safety.py), and
the tracker's reads (M8: new message ids, their headers, a body on request),
and `login()`, which creates the read-only token they all use.

Some Greenhouse boards answer a submit with "enter the 8-character security
code we emailed you". The code is read from your mailbox, never guessed:

* only mail received at or after the click (5 s slack);
* only a code within 80 characters AFTER the words "security code" (or
  "verification code") in the mail's body;
* only 8 characters of A-Z/0-9 containing at least one digit;
* when the company is known, only from a mail that names it, in its subject
  or its body (Greenhouse names it in the subject only, seen live);
* never a code already used (state: the otp_codes table).

Gmail errors PROPAGATE: an expired token must not look like "no mail yet".
The API is synchronous; callers wrap these calls in asyncio.to_thread.
"""

from __future__ import annotations

import base64
import html
import json
import re
import threading
from pathlib import Path
from typing import Any

from jobhunt.core.attempts import normalize_company
from jobhunt.discover.sources.text import html_to_text

OTP_ARRIVAL_SLACK_S = 5
OTP_ANCHOR = re.compile(r"(?:security|verification)\s+code", re.I)
OTP_QUERY = 'subject:("security code" OR "verification code") newer_than:1d'
OTP_ANCHOR_WINDOW = 80
# An ATS's receipt for an application ("Thank you for applying to Capco").
RECEIPT_QUERY = (
    'subject:("thank you for applying" OR "thanks for applying" OR "application received" '
    'OR "received your application" OR "application was submitted" OR '
    '"application submitted") newer_than:1d'
)
_RECEIPT = re.compile(
    r"thank(?:s| you) for (?:applying|your application)|application (?:received|was submitted|"
    r"submitted)|received your application",
    re.I,
)
_OTP_CANDIDATE = re.compile(r"(?<![A-Za-z0-9])([A-Z0-9]{8})(?![A-Za-z0-9])")


READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
LOGIN_TIMEOUT_S = 300


class GmailUnavailable(RuntimeError):
    """No token configured, or the token cannot be read."""


def login(client_file: Path, token_file: Path, *, open_browser: bool = True) -> dict[str, Any]:
    """One consent in your browser -> a gmail.readonly token file.

    `client_file` is the OAuth client you created in Google Cloud (type
    "Desktop app"). Returns {"scopes": [...], "refresh": bool}.
    """
    if not client_file.exists():
        raise GmailUnavailable(
            f"no OAuth client file at {client_file}: create a 'Desktop app' OAuth client "
            "in Google Cloud and save its JSON there (see docs/gmail-setup.md)"
        )
    try:
        kind = next(iter(json.loads(client_file.read_text(encoding="utf-8"))), "")
    except (ValueError, OSError) as exc:
        raise GmailUnavailable(f"cannot read {client_file}: {exc}") from exc
    if kind != "installed":
        raise GmailUnavailable(
            f"{client_file.name} is a '{kind or 'unknown'}' client; create one of type "
            "'Desktop app' (a web client needs a registered redirect address)"
        )
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(client_file), scopes=[READONLY_SCOPE])
    # LEARN: the "installed app" flow. A one-off web server on 127.0.0.1 (a
    # free port) waits for Google to redirect your browser back with a code;
    # the code is swapped for tokens, with PKCE so an intercepted code is
    # useless. access_type=offline (the default) asks for a REFRESH token,
    # the long-lived part; prompt=consent asks for one again even if you
    # consented before. Only gmail.readonly is requested: this token can read
    # mail and nothing else (no send, no delete, no labels).
    creds = flow.run_local_server(
        port=0,
        open_browser=open_browser,
        prompt="consent",
        timeout_seconds=LOGIN_TIMEOUT_S,
        authorization_prompt_message="If no browser opened, open this link: {url}",
        success_message="jobhunt can now read your Gmail (read-only). You can close this tab.",
    )
    scopes = sorted(creds.scopes or [])
    if READONLY_SCOPE not in scopes:
        raise GmailUnavailable(f"Gmail read access was not granted (scopes: {scopes})")
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(creds.to_json(), encoding="utf-8")
    return {"scopes": scopes, "refresh": bool(creds.refresh_token)}


def mentions_company(text: str, company: str) -> bool:
    """The mail names the company (normalised, whole words)."""
    want = normalize_company(company)
    words = " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))
    return bool(want) and f" {want} " in f" {words} "


def otp_candidates(text: str) -> list[str]:
    return [c for c in _OTP_CANDIDATE.findall(text or "") if any(ch.isdigit() for ch in c)]


def otp_from_message(text: str, company: str = "", subject: str = "") -> list[str]:
    """Codes from one security-code mail's body, anchored after "security code".
    The company may be named in the subject or the body."""
    text = text or ""
    # LEARN: the first live code ("Security code for your application to
    # Capco") named the company only in its SUBJECT; checking the body alone
    # turned a real code away, and the submit waited until it gave up.
    if company and not mentions_company(f"{subject}\n{text}", company):
        return []
    out: list[str] = []
    for m in OTP_ANCHOR.finditer(text):
        for c in otp_candidates(text[m.end() : m.end() + OTP_ANCHOR_WINDOW]):
            if c not in out:
                out.append(c)
    return out


def is_receipt(subject: str, body: str, company: str) -> bool:
    """A "thank you for applying" mail from this company (named in subject or body)."""
    return bool(_RECEIPT.search(subject or "")) and mentions_company(f"{subject}\n{body}", company)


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


def _header(payload: dict[str, Any], name: str) -> str:
    for h in payload.get("headers") or []:
        if (h.get("name") or "").lower() == name.lower():
            return h.get("value") or ""
    return ""


# Never your own mail, drafts, chats, spam or trash (M8 tracker).
INBOX_QUERY = "-in:sent -in:drafts -in:chats -in:spam -in:trash -from:me"


class GmailReader:
    """Gmail API access with an authorized-user token file (read-only use)."""

    def __init__(self, token_path: str | Path) -> None:
        self.token_path = Path(token_path) if token_path else None
        # LEARN: Google's API client is not thread-safe, and the tracker reads
        # bodies from several worker threads at once (asyncio.to_thread): one
        # client per thread.
        self._local = threading.local()

    def _service(self) -> Any:
        if self.token_path is None or not self.token_path.exists():
            raise GmailUnavailable(
                "no Gmail token: set [gmail] token_path in data/preferences.toml"
            )
        if getattr(self._local, "service", None) is None:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            creds = Credentials.from_authorized_user_file(str(self.token_path))
            self._local.service = build("gmail", "v1", credentials=creds,
                                        cache_discovery=False)  # fmt: skip
        return self._local.service

    # ---------------------------------------------------------- the tracker (M8)
    def list_since(self, after_epoch: float, limit: int) -> list[str]:
        """Ids of messages received after `after_epoch`, newest first (Gmail's order)."""
        users = self._service().users()
        q = f"after:{int(after_epoch)} {INBOX_QUERY}"
        ids: list[str] = []
        page = None
        while len(ids) < limit:
            size = min(500, limit - len(ids))
            res = users.messages().list(userId="me", q=q, pageToken=page,
                                        maxResults=size).execute()  # fmt: skip
            ids += [m["id"] for m in res.get("messages", [])]
            page = res.get("nextPageToken")
            if not page:
                break
        return ids

    def meta(self, msg_id: str) -> dict[str, Any]:
        """Sender, subject, date and Gmail's snippet: the body is not downloaded."""
        m = (
            self._service()
            .users()
            .messages()
            .get(userId="me", id=msg_id, format="metadata", metadataHeaders=["From", "Subject"])
            .execute()
        )
        payload = m.get("payload", {})
        return {"id": m["id"], "thread_id": m.get("threadId"),
                "received_epoch": int(m.get("internalDate", "0")) // 1000,
                "sender": _header(payload, "From"), "subject": _header(payload, "Subject"),
                "snippet": html.unescape(m.get("snippet", ""))}  # fmt: skip

    def body(self, msg_id: str) -> str:
        """The message's text (plain part, else visible HTML text)."""
        m = self._service().users().messages().get(userId="me", id=msg_id,
                                                   format="full").execute()  # fmt: skip
        return message_text(m.get("payload", {})) or html.unescape(m.get("snippet", ""))

    def health(self) -> tuple[bool, str]:
        """(ok, detail). Any error is a failed check."""
        try:
            profile = self._service().users().getProfile(userId="me").execute()
        except Exception as exc:
            if type(exc).__name__ == "RefreshError":
                # google.auth.exceptions.RefreshError: revoked, or a 7-day
                # token from a client still in "Testing" (docs/gmail-setup.md)
                return False, "Gmail token expired or revoked: run `jobhunt gmail-login`"
            return False, f"Gmail check failed: {type(exc).__name__}: {str(exc)[:160]}"
        if not (profile or {}).get("emailAddress"):
            return False, "Gmail returned no address"
        return True, "Gmail readable"

    def receipt(self, since_epoch: float, company: str) -> str | None:
        """The subject of a "thank you for applying" mail from `company` received
        since the click; None if none has arrived yet."""
        gmail = self._service()
        found = gmail.users().messages().list(userId="me", q=RECEIPT_QUERY,
                                              maxResults=10).execute()  # fmt: skip
        for m in found.get("messages", []):
            full = gmail.users().messages().get(userId="me", id=m["id"], format="full").execute()
            if int(full.get("internalDate", "0")) // 1000 < since_epoch - OTP_ARRIVAL_SLACK_S:
                continue
            payload = full.get("payload", {})
            subject = _header(payload, "Subject")
            if is_receipt(subject, message_text(payload) or full.get("snippet", ""), company):
                return subject
        return None

    def security_code(self, since_epoch: float, company: str, used: set[str]) -> str | None:
        """Newest unused code mailed since the click; None if none has arrived yet."""
        gmail = self._service()
        found = gmail.users().messages().list(userId="me", q=OTP_QUERY, maxResults=10).execute()
        for m in found.get("messages", []):
            full = gmail.users().messages().get(userId="me", id=m["id"], format="full").execute()
            if int(full.get("internalDate", "0")) // 1000 < since_epoch - OTP_ARRIVAL_SLACK_S:
                continue
            payload = full.get("payload", {})
            text = message_text(payload) or full.get("snippet", "")
            for code in otp_from_message(text, company, _header(payload, "Subject")):
                if code not in used:
                    return code
        return None
