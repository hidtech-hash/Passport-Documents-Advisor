"""Run: venv\\Scripts\\python check_sheet.py   (or double-click check_sheet.bat). Tells you exactly why the sheet is not updating."""
import config, sheets

url = config.SHEET_WEBHOOK_URL
print("URL set        :", bool(url), "|", (url[:48] + "...") if url else "(empty: fix .env)")
print("URL ends /exec :", url.endswith("/exec"))
print("Token length   :", len(config.SHEET_TOKEN))
if not url:
    raise SystemExit("SHEET_WEBHOOK_URL is empty in .env")
try:
    ok, msg = sheets.ping()
except Exception as e:
    ok, msg = False, f"{type(e).__name__}: {e} (no internet, or wrong URL)"
print("RESULT         :", "OK" if ok else "PROBLEM", "-", msg)

if ok and len(__import__("sys").argv) > 1 and __import__("sys").argv[1] == "add":
    row = ["TEST-ROW", "", "TEST ENTRY - DELETE ME", "", "", "", "", "", "", "", "", "", "test"]
    print("ADD TEST ROW   :", sheets.add_row(row))
elif ok:
    print("Tip: run  check_sheet.bat add  to write one clearly marked test row and see exactly where it lands.")
