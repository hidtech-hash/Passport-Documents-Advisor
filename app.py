"""PSK intake desk: staff-only, runs on this PC at http://127.0.0.1:2910. Nothing about a customer is kept
after Submit except the Google Sheet row and the PDF that downloads to this PC (plus an optional local draft)."""
import json
import re
import socket
import threading
import time
import webbrowser
from datetime import datetime

from flask import Flask, Response, jsonify, render_template, request

import config
import pdfgen
import rules
import sheets
from schema import client_schema

app = Flask(__name__)
DRAFT = config.DATA / "draft.json"


def _draft_load():
    try:
        d = json.loads(DRAFT.read_text(encoding="utf-8"))
        if time.time() - d["saved_ts"] > config.DRAFT_MAX_AGE_DAYS * 86400:
            DRAFT.unlink(missing_ok=True)
            return None
        return d
    except Exception:
        return None


@app.get("/")
def index():
    return render_template("index.html", schema=client_schema(), office=config.OFFICE_NAME)


@app.post("/api/evaluate")
def evaluate():
    res = rules.evaluate(request.get_json(force=True) or {})
    res.pop("answers", None)
    return jsonify(res)


@app.get("/api/draft")
def draft_get():
    d = _draft_load()
    return jsonify(d or {})


@app.post("/api/draft")
def draft_save():
    a = request.get_json(force=True) or {}
    if any(str(v).strip() for v in a.values()):
        DRAFT.write_text(json.dumps({"answers": a, "saved_ts": time.time(), "saved_at": datetime.now().strftime("%d/%m %H:%M")}), encoding="utf-8")
    return jsonify(ok=True)


@app.delete("/api/draft")
def draft_delete():
    DRAFT.unlink(missing_ok=True)
    return jsonify(ok=True)


@app.post("/api/submit")
def submit():
    res = rules.evaluate(request.get_json(force=True) or {})
    if not res["ok"]:
        return jsonify(error="Fix the highlighted items first.", missing=res["missing"], blocks=res["blocks"]), 400
    a = res["answers"]
    entry_id = sheets.next_entry_id()
    pdf = pdfgen.make_pdf(res, entry_id, datetime.now().strftime("%d/%m/%Y"))
    sheet_status = sheets.add_row(sheets.make_row(entry_id, a, res))
    DRAFT.unlink(missing_ok=True)
    name = re.sub(r"[^A-Za-z0-9]+", "_", f"{a.get('given_name', '')} {a.get('surname', '')}").strip("_") or "Applicant"
    fname = f"{name}_{datetime.now().strftime('%d%m%Y')}.pdf"
    return Response(pdf, mimetype="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{fname}"', "X-Filename": fname,
        "X-Entry-Id": entry_id, "X-Sheet-Status": sheet_status})


def _already_running():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((config.HOST, config.PORT)) == 0


if __name__ == "__main__":
    url = f"http://{config.HOST}:{config.PORT}"
    if _already_running():                      # shortcut clicked twice: just open the browser
        webbrowser.open(url)
    else:
        sheets.flush_pending()
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
        app.run(host=config.HOST, port=config.PORT, debug=False)
