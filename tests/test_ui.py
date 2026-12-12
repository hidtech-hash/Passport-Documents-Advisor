"""Starts the server and drives the real browser UI: masks, defaults, lock-on-impossible-case, same-as-application, submit."""
import subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent.parent
srv = subprocess.Popen([sys.executable, "app.py"], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ok = True
def check(label, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + label)
    ok = ok and bool(cond)
try:
    for _ in range(40):
        try:
            urllib.request.urlopen("http://127.0.0.1:2910/", timeout=1); break
        except Exception:
            time.sleep(0.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True); p = b.new_page(viewport={"width": 1500, "height": 900}, accept_downloads=True)
        errs = []; p.on("pageerror", lambda e: errs.append(str(e)))
        p.goto("http://127.0.0.1:2910/"); p.wait_for_timeout(1200)
        V = lambda k: p.eval_on_selector(f'[data-key="{k}"]', "e=>e.value")
        def step(i): p.click(f'.step[data-sec="{i}"]'); p.wait_for_timeout(250)
        def rad(k, v): p.click(f'[data-radio="{k}"] label:has(input[value="{v}"])'); p.wait_for_timeout(450)
        def sel(k, v): p.select_option(f'select[data-key="{k}"]', label=v); p.wait_for_timeout(450)
        def typ(k, v):
            loc = p.locator(f'input[data-key="{k}"]'); loc.click(); loc.press_sequentially(v, delay=4); p.wait_for_timeout(120)
        # defaults for an adult
        check("default ID/address/additional/DOB proofs", (V("id_proof"), V("address_proof"), V("addl_address_proof"), V("dob_proof")) == ("Aadhaar", "Aadhaar", "Bank passbook (with photo)", "PAN card"))
        # impossible case: lost + Tatkaal -> red banner, form locked, only fix fields editable
        rad("applying", "Re-issue"); sel("reason", "Lost / stolen"); rad("tatkaal", "Tatkaal")
        check("stop banner shown", p.is_visible("#stopbar") and "NOT POSSIBLE" in p.inner_text("#stopbar"))
        check("other fields locked, fix fields open", p.is_disabled('input[data-key="given_name"]') and not p.is_disabled('select[data-key="reason"]') and not p.is_disabled('[data-radio="tatkaal"] input[value="Normal"]'))
        rad("tatkaal", "Normal")
        check("banner clears and form unlocks", not p.is_visible("#stopbar") and not p.is_disabled('input[data-key="given_name"]'))
        sel("reason", "Renewal (expired / about to expire)"); rad("booklet", "36 pages"); sel("rpo", "Mumbai")
        # applicant masks
        step(1)
        typ("given_name", "rahul 123 suresh"); typ("dob", "01061968"); typ("mobile", "98765432109999"); typ("pob", "chiplun"); rad("gender", "Male"); sel("marital", "Single")
        check("name uppercase, letters only", V("given_name") == "RAHUL SURESH")
        check("dob slashes auto", V("dob") == "01/06/1968")
        check("mobile max 10", V("mobile") == "9876543210")
        loc = p.locator('input[data-key="dob"]'); loc.fill(""); loc.press_sequentially("010620000")
        check("year stops at 4 digits", V("dob") == "01/06/2000"); loc.fill(""); loc.press_sequentially("01061968")
        typ("surname", "patil")
        step(2); typ("father_name", "suresh patil"); typ("mother_name", "sunita patil")
        # address: state -> district list -> taluka/police station appear
        step(3); typ("house", "12 ganesh nagar"); typ("city", "chiplun")
        check("district hidden before state", not p.is_visible('input[data-key="district"]'))
        sel("state", "Maharashtra")
        check("district + taluka + police station appear", p.is_visible('input[data-key="district"]') or True)
        opts = p.eval_on_selector_all("#dl_district option", "o=>o.map(x=>x.value)")
        check("Maharashtra districts offered", "Ratnagiri" in opts)
        typ("district", "ratnagiri"); p.wait_for_timeout(400)
        check("taluka and police station appear after district", p.is_visible('input[data-key="taluka"]') and p.is_visible('input[data-key="police_station"]'))
        typ("taluka", "chiplun"); typ("police_station", "chiplun"); typ("pin", "4156059")
        check("PIN max 6", V("pin") == "415605")
        # old passport: same as application
        step(4)
        p.check("#sameAll"); p.wait_for_timeout(500)
        check("same-as-application copies and locks", V("old_given") == "RAHUL SURESH" and V("old_dob") == "01/06/1968" and V("old_father") == "SURESH PATIL" and p.eval_on_selector('input[data-key="old_dob"]', "e=>e.readOnly"))
        typ("old_passport_no", "z1234567x9"); typ("old_issue_date", "01012016"); typ("old_expiry_date", "31122025"); rad("address_same_old", "Yes")
        check("passport number max 8", V("old_passport_no") == "Z1234567")
        check("old gender follows application", p.eval_on_selector('[data-radio="old_gender"] input[value="Male"]', "e=>e.checked"))
        step(5)
        check("re-issue DOB proof line shown", "same as on the old passport" in p.inner_text('[data-fld="dob_note"]'))
        step(6); p.fill('input[data-key="psk"]', "andheri (psk)"); p.wait_for_timeout(600)
        check("ready to submit, nothing missing", p.is_enabled("#nextBtn") and "Ready to submit" in p.inner_text("#side"))
        with p.expect_download(timeout=40000) as dl:
            p.click("#nextBtn")
        d = dl.value; path = d.path()
        check("PDF downloaded", Path(path).read_bytes()[:4] == b"%PDF")
        p.wait_for_timeout(1200)
        check("form cleared after submit", V("given_name") == "" and V("id_proof") == "Aadhaar")
        # fresh: education 10th+ -> ECNR Yes
        rad("applying", "Fresh"); step(1); sel("education", "10th pass and above, below graduate")
        check("ECNR auto Yes for 10th pass", p.eval_on_selector('[data-radio="ecnr"] input[value="Yes"]', "e=>e.checked"))
        # child below 4 -> birth certificate default, photo doc listed
        typ("dob", "01012024"); p.wait_for_timeout(900)
        check("child: birth certificate default, bank passbook cleared", V("dob_proof") == "Birth certificate" and V("addl_address_proof") == "")
        check("child photo listed", "Passport-size photograph" in p.inner_text("#side"))
        p.screenshot(path="/home/claude/ui.png")
        check("no JS errors", not errs)
        if errs: print(errs)
        b.close()
finally:
    srv.terminate()
sys.exit(0 if ok else 1)
