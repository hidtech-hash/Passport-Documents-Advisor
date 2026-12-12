import sys, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as A, config, pdfgen
from test_rules import BASE, OLD

c = A.app.test_client()
assert c.get("/").status_code == 200
ans = {**BASE, **OLD, "reason": "Damaged (readable)", "psk": "Andheri (PSK)", "given_name": "ANITA SURESH", "surname": "KULKARNI",
       "marital": "Married", "spouse_name": "VIKAS KULKARNI", "spouse_proof": "Annexure J", "tatkaal": "Normal"}
r = c.post("/api/evaluate", json=ans); j = r.get_json()
assert r.status_code == 200 and j["ok"], (j["missing"], j["blocks"])
r = c.post("/api/submit", json={**ans, "psk": ""}); assert r.status_code == 400
r = c.post("/api/draft", json=ans); assert c.get("/api/draft").get_json()["answers"]["given_name"] == "ANITA SURESH"
r = c.post("/api/submit", json=ans)
assert r.status_code == 200 and r.data[:4] == b"%PDF", r.status_code
print("PDF bytes:", len(r.data), "| file:", r.headers["X-Filename"], "| entry:", r.headers["X-Entry-Id"], "| sheet:", r.headers["X-Sheet-Status"])
assert not c.get("/api/draft").get_json()          # draft removed on submit
Path("/home/claude/sample.pdf").write_bytes(r.data)
print("app OK")
