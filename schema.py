"""The intake form, grouped in steps. Each field: show(a, f) = visibility rule (a = answers, f = derived facts, see rules.derive).
kind = how typing is cleaned in the browser: name (A-Z + space) | digits | alnum | date (auto slashes) | text (uppercase).
same = key of the application field this old-passport field can copy from ('same as application')."""
import json
from pathlib import Path

CFG = Path(__file__).parent / "config"
OPT = json.loads((CFG / "options.json").read_text(encoding="utf-8"))
GEO = json.loads((CFG / "geo.json").read_text(encoding="utf-8"))["states"]
YN = ["Yes", "No"]


def F(key, label, type="text", options=None, show=None, req=False, hint="", kind="text", maxlen=0, same="", wide=False):
    return dict(key=key, label=label, type=type, options=options or [], show=show, req=req, hint=hint,
                kind=kind, maxlen=maxlen, same=same, wide=wide)


def labels(name):
    return [o["label"] for o in OPT[name]]


RE = lambda a, f: f["reissue"]
SECTIONS = [
    ("Application", [
        F("applying", "Applying for", "radio", ["Fresh", "Re-issue"], req=True),
        F("reason", "Reason for re-issue", "select", OPT["reason"], RE, True, wide=True),
        F("tatkaal", "Type of application", "radio", ["Normal", "Tatkaal"], req=True),
        F("booklet", "Booklet", "radio", ["36 pages", "60 pages"], req=True),
        F("rpo", "RPO (Regional Passport Office)", "select", [], req=True, hint="Printed at the top of the PDF"),
        F("tatkaal_match", "Name, date of birth and gender are identical on the ID proof, DOB proof and old passport?", "radio", YN,
          lambda a, f: f["tatkaal"], True, "Tatkaal needs all three to match exactly (fresh: on ID proof and DOB proof).", wide=True),
    ]),
    ("Applicant", [
        F("given_name", "Given name (first + middle)", req=True, kind="name", hint="No initials or titles"),
        F("surname", "Surname", kind="name", hint="Blank if no surname"),
        F("gender", "Gender", "radio", ["Male", "Female", "Transgender"], req=True),
        F("dob", "Date of birth", req=True, kind="date", maxlen=10, hint="Type digits only: DDMMYYYY"),
        F("pob", "Place of birth", req=True, kind="name"),
        F("marital", "Marital status", "select", OPT["marital"], req=True),
        F("mobile", "Mobile number", req=True, kind="digits", maxlen=10),
        F("email", "E-mail", kind="text"),
        F("education", "Education", "select", OPT["education"], lambda a, f: f["fresh"] and not f["minor"], True),
        F("ecnr", "ECNR (Non-ECR) eligible?", "radio", YN, lambda a, f: f["fresh"] and not f["minor"], True,
          "Auto-set to Yes for 10th pass or higher"),
    ]),
    ("Family", [
        F("father_name", "Father's full name", req=True, kind="name"),
        F("mother_name", "Mother's full name", req=True, kind="name"),
        F("spouse_name", "Spouse's full name", kind="name", show=lambda a, f: a.get("marital") == "Married" or f["reissue"],
          hint="Required if married"),
        F("consent_both", "Both parents consent? (mandatory for a minor)", "radio", YN, lambda a, f: f["minor"], True, wide=True),
        F("absent_parent", "Which parent is not consenting?", "select", OPT["absent_parent"],
          lambda a, f: f["minor"] and a.get("consent_both") == "No", True),
        F("absent_reason", "Why is that parent not available?", "select", OPT["absent_reason"],
          lambda a, f: f["minor"] and a.get("consent_both") == "No", True, wide=True),
        F("father_aadhaar_status", "Father's name is changing: father's Aadhaar?", "select", OPT["aadhaar_status"],
          lambda a, f: f["father_changed"], True, wide=True),
        F("mother_aadhaar_status", "Mother's name is changing: mother's Aadhaar?", "select", OPT["aadhaar_status"],
          lambda a, f: f["mother_changed"], True, wide=True),
        F("spouse_change_reason", "Why is the spouse name changing?", "select", [],
          lambda a, f: f["spouse_changed"] or f["spouse_removed"], True, wide=True),
        F("prev_spouse_end", "First spouse", "select", ["First spouse deceased", "Divorced"], lambda a, f: f["remarriage"], True),
        F("spouse_proof", "Spouse name proof", "select", ["Marriage certificate", "Annexure J"],
          lambda a, f: f["need_spouse_proof"], True, "Annexure J: spouse must be present with Aadhaar"),
    ]),
    ("Address", [
        F("house", "House no. and street", req=True, wide=True),
        F("city", "Village / town / city (VTC)", req=True),
        F("state", "State / UT", "select", list(GEO.keys()), req=True),
        F("district", "District", "combo", [], lambda a, f: bool(a.get("state")), True, "Pick, or type if not listed"),
        F("taluka", "Taluka", show=lambda a, f: bool(a.get("district"))),
        F("police_station", "Police station", show=lambda a, f: bool(a.get("district")), req=True),
        F("pin", "PIN code", req=True, kind="digits", maxlen=6),
    ]),
    ("Old passport", [
        F("same_all", "Nothing has changed: copy every detail from the application", "master", show=RE),
        F("address_same_old", "Same address as on the old passport?", "radio", YN, RE, True),
        F("old_passport_no", "Passport number", show=RE, req=True, kind="alnum", maxlen=8, hint="8 characters"),
        F("old_given", "Given name on passport", show=RE, req=True, kind="name", same="given_name"),
        F("old_surname", "Surname on passport", show=RE, kind="name", same="surname"),
        F("old_gender", "Gender on passport", "radio", ["Male", "Female", "Transgender"], RE, True, same="gender"),
        F("old_dob", "Date of birth on passport", show=RE, req=True, kind="date", maxlen=10, same="dob"),
        F("old_father", "Father's name on passport", show=RE, req=True, kind="name", same="father_name"),
        F("old_mother", "Mother's name on passport", show=RE, req=True, kind="name", same="mother_name"),
        F("old_spouse", "Spouse's name on passport", show=RE, kind="name", same="spouse_name", hint="Blank if none printed"),
        F("old_issue_date", "Date of issue", show=RE, req=True, kind="date", maxlen=10),
        F("old_expiry_date", "Date of expiry", show=RE, req=True, kind="date", maxlen=10),
    ]),
    ("Documents", [
        F("id_proof", "ID proof", "select", labels("id_proof"), req=True),
        F("address_proof", "Address proof", "select", labels("address_proof"), req=True, hint="For minors: a parent's address proof"),
        F("addl_address_proof", "Additional address proof", "select", labels("address_proof")),
        F("dob_proof", "Date of birth proof", "select", labels("dob_proof"), req=True),
        F("dob_note", "Re-issue: the date of birth on this proof must be the same as on the old passport. A proof showing a different date of birth will not be accepted.",
          "note", show=RE),
        F("ecnr_proof", "ECNR proof", "select", labels("ecnr_proof"),
          lambda a, f: f["fresh"] and not f["minor"] and a.get("ecnr") == "Yes", True),
    ]),
    ("Appointment", [
        F("psk", "PSK / POPSK for the appointment", "combo", [], req=True, wide=True, hint="Pick from the list, or type the centre name if the list is empty"),
    ]),
]
FIELDS = [fd for _, fl in SECTIONS for fd in fl]


def client_schema():
    return [{"title": t, "fields": [{k: v for k, v in fd.items() if k != "show"} for fd in fl]} for t, fl in SECTIONS]
