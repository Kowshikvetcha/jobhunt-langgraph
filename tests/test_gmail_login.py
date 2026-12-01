"""`jobhunt gmail-login`: jobhunt's own read-only Gmail token.

Google's consent flow is faked (no browser, no network): the tests check what
is asked for (gmail.readonly only, a refresh token), what is refused, where the
token goes and how data/preferences.toml learns about it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from jobhunt.cli import app
from jobhunt.core.gmail import READONLY_SCOPE, GmailReader, GmailUnavailable, login
from jobhunt.core.services import gmail_token
from jobhunt.core.settings import load_settings


class FakeCreds:
    def __init__(self, scopes: list[str], refresh: str | None = "refresh-1") -> None:
        self.scopes = scopes
        self.refresh_token = refresh

    def to_json(self) -> str:
        return json.dumps({"refresh_token": self.refresh_token, "client_id": "id",
                           "client_secret": "secret", "scopes": self.scopes})  # fmt: skip


@pytest.fixture
def flow(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Replace Google's InstalledAppFlow; returns what it was asked."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    seen: dict = {"creds": FakeCreds([READONLY_SCOPE]), "runs": []}

    class Flow:
        def run_local_server(self, **kwargs):
            seen["runs"].append(kwargs)
            return seen["creds"]

    def from_file(path: str, scopes: list[str]) -> Flow:
        seen["client"], seen["scopes"] = path, scopes
        return Flow()

    monkeypatch.setattr(InstalledAppFlow, "from_client_secrets_file", staticmethod(from_file))
    return seen


def client_file(folder: Path, kind: str = "installed") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "gmail_client.json"
    path.write_text(json.dumps({kind: {"client_id": "id"}}), encoding="utf-8")
    return path


def test_login_asks_for_read_only_and_saves_a_refreshable_token(tmp_path, flow):
    token = tmp_path / "out" / "token.json"
    result = login(client_file(tmp_path), token, open_browser=False)

    assert flow["scopes"] == [READONLY_SCOPE]  # nothing but reading
    run = flow["runs"][0]
    assert run["prompt"] == "consent" and run["port"] == 0 and run["open_browser"] is False
    assert result == {"scopes": [READONLY_SCOPE], "refresh": True}
    assert json.loads(token.read_text(encoding="utf-8"))["refresh_token"] == "refresh-1"


def test_login_refuses_a_missing_file_and_a_web_client(tmp_path, flow):
    token = tmp_path / "token.json"
    with pytest.raises(GmailUnavailable, match="no OAuth client file"):
        login(tmp_path / "nope.json", token)
    with pytest.raises(GmailUnavailable, match="Desktop app"):
        login(client_file(tmp_path, kind="web"), token)
    assert not flow["runs"] and not token.exists()


def test_login_saves_nothing_when_read_access_was_not_granted(tmp_path, flow):
    flow["creds"] = FakeCreds(["openid"])  # the Gmail box left unticked
    token = tmp_path / "token.json"
    with pytest.raises(GmailUnavailable, match="not granted"):
        login(client_file(tmp_path), token)
    assert not token.exists()


def test_a_relative_token_path_is_read_from_the_project_root(home):
    (home / "data" / "preferences.toml").write_text(
        '[gmail]\ntoken_path = "data/gmail_token.json"\n', encoding="utf-8"
    )
    assert gmail_token(load_settings()) == home / "data" / "gmail_token.json"

    absolute = (home / "elsewhere" / "t.json").as_posix()
    (home / "data" / "preferences.toml").write_text(
        f'[gmail]\ntoken_path = "{absolute}"\n', encoding="utf-8"
    )
    assert gmail_token(load_settings()) == Path(absolute)


def test_the_command_saves_the_token_and_sets_token_path_once(home, flow, monkeypatch):
    monkeypatch.setattr(GmailReader, "health", lambda self: (True, "Gmail readable"))
    client_file(home / "data")
    prefs = home / "data" / "preferences.toml"
    prefs.write_text("# my settings\n[caps]\nportal = 10", encoding="utf-8")  # no final newline

    first = CliRunner().invoke(app, ["gmail-login", "--no-browser"])
    assert first.exit_code == 0, first.output
    assert (home / "data" / "gmail_token.json").exists()
    assert "set [gmail] token_path" in first.output
    text = prefs.read_text(encoding="utf-8")
    assert text.startswith("# my settings\n[caps]\nportal = 10\n")  # comments kept
    assert load_settings().gmail.token_path == "data/gmail_token.json"

    again = CliRunner().invoke(app, ["gmail-login", "--no-browser"])
    assert again.exit_code == 0, again.output
    assert prefs.read_text(encoding="utf-8") == text  # no second [gmail] table


def test_the_command_leaves_your_own_gmail_section_alone(home, flow, monkeypatch):
    monkeypatch.setattr(GmailReader, "health", lambda self: (True, "Gmail readable"))
    client_file(home / "data")
    prefs = home / "data" / "preferences.toml"
    prefs.write_text('[gmail]\ntoken_path = "C:/other/token.json"\n', encoding="utf-8")

    result = CliRunner().invoke(app, ["gmail-login", "--no-browser"])
    assert result.exit_code == 0, result.output
    assert "set elsewhere" in result.output
    assert prefs.read_text(encoding="utf-8") == '[gmail]\ntoken_path = "C:/other/token.json"\n'


def test_the_command_fails_clearly_without_a_client_file(home, flow):
    result = CliRunner().invoke(app, ["gmail-login", "--no-browser"])
    assert result.exit_code == 1
    assert "no OAuth client file" in result.output
    assert not flow["runs"]


def test_an_expired_token_says_how_to_fix_it(tmp_path, monkeypatch):
    from google.auth.exceptions import RefreshError

    reader = GmailReader(tmp_path / "token.json")

    def expired():
        raise RefreshError("invalid_grant: Token has been expired or revoked.")

    monkeypatch.setattr(reader, "_service", expired)
    ok, detail = reader.health()
    assert not ok and "jobhunt gmail-login" in detail
