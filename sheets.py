"""Google Sheet row writer (Apps Script web app, see apps_script.gs). If the net is down the row waits in
data/pending_sheet.jsonl and is retried on the next submit or at start-up."""
import json
import re
from datetime import date, datetime

import urllib.error
import urllib.request

import config

COLUMNS = ["Entry ID", "Date", "Name", "DOB", "Mobile", "Fresh/Re-issue", "Case", "Normal/Tatkaal", "PSK location",
           "Appointment date", "ARN", "File No", "Status"]
PENDING = config.DATA / "pending_sheet.jsonl"
COUNTER = config.DATA / "counter.json"


def next_entry_id():
    today = date.today().strftime("%y%m%d")
    c = {"day": today, "n": 0}
    try:
        c = json.loads(COUNTER.read_text())
    except Exception:
        pass
    c = {"day": today, "n": (c["n"] + 1) if c.get("day") == today else 1}
    COUNTER.write_text(json.dumps(c))
    return f"UKS-{today}-{c['n']:03d}"


def make_row(entry_id, a, res):
    name = f"{a.get('given_name', '')} {a.get('surname', '')}".strip()
    return [entry_id, datetime.now().strftime("%d/%m/%Y"), name, a.get("dob", ""), a.get("mobile", ""), a.get("applying", ""),
            res["case"], a.get("tatkaal", ""), f"{a.get('rpo', '')} RPO: {a.get('psk', '')}", "", "", "", "Intake done"]


def _interpret(body):
    """Turn whatever the Apps Script web app answered into (ok, reason)."""
    b = (body or "").strip()
    if b.startswith("{"):
        try:
            j = json.loads(b)
            if j.get("ok"):
                if j.get("tab"):
                    return True, f"logged in spreadsheet \"{j.get('book', '?')}\", tab \"{j['tab']}\", row {j.get('row', '?')}"
                return True, j.get("info") or "logged"
            return False, f"script said: {j.get('error', 'not ok')}"
        except ValueError:
            pass
    low = b.lower()
    if "accounts.google.com" in low or "servicelogin" in low or "sign in" in low:
        return False, "Google asked for a login: set 'Who has access' to Anyone, then deploy a new version"
    if b.startswith("<") or "<html" in low:
        text = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", b)).split())[:150]
        return False, f"got a web page, not JSON (script error or wrong deployment): {text}"
    return False, "unexpected reply: " + b[:100]


def _call(payload):
    req = urllib.request.Request(config.SHEET_WEBHOOK_URL, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:           # Apps Script answers with a 302 that urllib follows
            return r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}: " + e.read().decode("utf-8", "ignore")[:300]


def _post(row):
    return _interpret(_call({"token": config.SHEET_TOKEN, "action": "add", "row": row}))


def ping():
    """Non-destructive connection test used by check_sheet.py (adds no row)."""
    body = _call({"token": config.SHEET_TOKEN, "action": "ping"})
    ok, why = _interpret(body)
    if ok:
        return True, "connection and token OK: " + why
    if "unknown action" in why:
        return True, "connection and token OK (paste the newest apps_script.gs to enable ping)"
    if "bad token" in why:
        return False, f"TOKEN MISMATCH: .env token has {len(config.SHEET_TOKEN)} characters; it must equal TOKEN in the script exactly"
    if body.startswith("HTTP"):
        return False, body[:120] + " (check the /exec URL and that access is Anyone)"
    return False, why


def flush_pending():
    if not (config.SHEET_WEBHOOK_URL and PENDING.exists()):
        return 0
    left, sent = [], 0
    for line in PENDING.read_text().splitlines():
        try:
            if _post(json.loads(line))[0]:
                sent += 1
                continue
        except Exception:
            pass
        left.append(line)
    PENDING.write_text("\n".join(left) + ("\n" if left else ""))
    return sent


def add_row(row):
    """Returns 'logged', 'queued (reason)' or 'not configured'."""
    if not config.SHEET_WEBHOOK_URL:
        return "not configured"
    try:
        ok, why = _post(row)
        if ok:
            flush_pending()
            return why
    except Exception as e:
        why = f"{type(e).__name__}: {e}"[:140]
    with PENDING.open("a") as f:
        f.write(json.dumps(row) + "\n")
    return f"queued ({why}); will retry"
