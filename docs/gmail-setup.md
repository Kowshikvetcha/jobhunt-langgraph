# Gmail setup: jobhunt's own read-only token

jobhunt reads Gmail for two things: the security code some application forms
email you after Submit (M6b), and the replies the tracker sorts (M8). It only
ever **reads**, so its token is created with one permission,
`gmail.readonly`: it cannot send, delete, label or change anything.

You do this once (about 10 minutes). Two parts: an OAuth client in Google
Cloud (part 1, in your browser), then `jobhunt gmail-login` (part 2, one
consent click). Why its own token and not another app's:
[ADR-042](decisions/ADR-042-gmail-login.md).

## Part 1: an OAuth client in Google Cloud

Use any Google account you like to own the project; the mailbox jobhunt reads
is the one you pick in part 2.

1. **Project.** Open <https://console.cloud.google.com/>, open the project
   picker at the top, **New project**, name it `jobhunt`, **Create**, and
   select it.
2. **Gmail API.** Open <https://console.cloud.google.com/apis/library/gmail.googleapis.com>
   (check the `jobhunt` project is selected) and click **Enable**.
3. **Consent screen.** Open **Google Auth Platform** (older consoles: *APIs &
   Services → OAuth consent screen*) and click **Get started**:
   - App name `jobhunt`, user support email: yours;
   - Audience: **External** (a personal Gmail account can only use External);
   - contact email: yours; agree to the policy; **Create**.
4. **Who may sign in.** Under **Audience → Test users**, **Add users**, and add
   the Gmail address that receives your job mail.
5. **Scope** (optional, the login asks for it anyway). Under **Data Access →
   Add or remove scopes**, tick `.../auth/gmail.readonly`, **Update**, **Save**.
6. **The client.** Under **Clients → Create client** (older: *Credentials →
   Create credentials → OAuth client ID*): Application type **Desktop app**,
   name `jobhunt`, **Create**, then **Download JSON**.
7. Save that file as **`data/gmail_client.json`** in this repository
   (`E:\kowshik\projects\jobhunt\data\gmail_client.json`). `data/` is never
   committed.

### Testing or production? (the 7-day catch)

While the app's publishing status is **Testing**, Google lets its tokens
expire after **7 days**: `jobhunt doctor` then says "token expired or revoked",
and `jobhunt gmail-login` again fixes it. To stop that, under **Audience**
click **Publish app**: the app stays private (only you know its client), but
the consent page will warn that Google hasn't verified it. For your own tool
that is expected: **Advanced → Go to jobhunt**. Verification is only needed
for apps used by many people.

## Part 2: the token

```powershell
uv run jobhunt gmail-login
```

1. Your browser opens Google's consent page. Pick the account with your job
   mail (if you published the app: **Advanced → Go to jobhunt**).
2. Google lists one permission, to read your email. Tick it and **Continue**.
3. The page says you can close the tab. The terminal shows
   `saved data\gmail_token.json`, `ok Gmail readable`, and that it set
   `[gmail] token_path` in `data/preferences.toml`.

If no browser opens, `uv run jobhunt gmail-login --no-browser` prints the link.
The command waits 5 minutes for the consent.

## Check it

```powershell
uv run jobhunt doctor
```

The `gmail` row should be `ok Gmail readable`.

## Keep it safe; take it back

- `data/gmail_token.json` can read all your mail. It stays in `data/`
  (gitignored; the pii-guard hook blocks it too). Don't copy it elsewhere.
- To revoke it: <https://myaccount.google.com/permissions>, find `jobhunt`,
  **Remove access**. Delete `data/gmail_token.json` too.
- A token for a different mailbox: `jobhunt gmail-login --token data/other.json`,
  then point `[gmail] token_path` at it.

## What jobhunt does with the access

- **Security codes:** after a live Submit, the newest code in mail received
  after the click, naming the company (ADR-031).
- **Tracker:** sender, subject and Gmail's snippet of new mail; the body only of
  mail the rules keep; masked excerpts of those go to the model (ADR-037/038).
  Running it on your inbox is your call: `jobhunt track`.
