"""Rule engine: answers in -> documents / warnings / blocks (with 'stop' = case not possible) / fee / PSK choices out.
All case logic lives here and in config/*.json. Booklet = Passport Application Instruction Booklet."""
import json
import re
from datetime import date
from pathlib import Path

from schema import FIELDS, GEO, OPT
from util import age_on, norm_name, parse_date, years_between

CFG = Path(__file__).parent / "config"
CATALOG = json.loads((CFG / "documents.json").read_text(encoding="utf-8"))
PSK = json.loads((CFG / "psk.json").read_text(encoding="utf-8"))["rpos"]
G_CORE, G_REISSUE, G_CHANGES, G_FAMILY, G_FORMS = ("Core documents", "Re-issue documents", "Proofs for changes",
                                                    "Family documents", "Forms prepared by office (Annexures)")
GROUPS = [G_CORE, G_REISSUE, G_CHANGES, G_FAMILY, G_FORMS]
SPOUSE_REASONS_CHANGED = ["Spelling correction of spouse name", "Re-marriage (new spouse)"]
SPOUSE_REASONS_REMOVED = ["Divorce", "Spouse deceased"]
TATKAAL_BLOCK_ADDRESS_CHANGE = False      # booklet allows Tatkaal with an address change; set True if your office does not
IDENTITY_KEYS = ["given_name", "surname", "gender", "dob", "father_name", "mother_name", "spouse_name", "marital",
                 "old_given", "old_surname", "old_gender", "old_dob", "old_father", "old_mother", "old_spouse"]


def _doc_for(kind, label):
    kind = "address_proof" if kind == "addl_address_proof" else kind
    for o in OPT.get(kind, []):
        if o["label"] == label:
            return o["doc"]
    return None


def _differs(old, new):
    o, n = norm_name(old), norm_name(new)
    return bool(o and n and o != n)


def derive(a):
    f = {}
    f["reissue"] = a.get("applying") == "Re-issue"
    f["fresh"] = a.get("applying") == "Fresh"
    f["tatkaal"] = a.get("tatkaal") == "Tatkaal"
    reason = a.get("reason", "") if f["reissue"] else ""
    f["damaged"] = reason.startswith("Damaged")
    f["lost"] = reason.startswith("Lost")
    f["cash_only"] = f["damaged"] or f["lost"]
    f["age"] = age_on(a.get("dob", ""))
    f["minor"] = f["age"] is not None and f["age"] < 18
    f["under4"] = f["age"] is not None and f["age"] < 4
    ro = f["reissue"]
    f["name_changed"] = bool(ro and norm_name(a.get("old_given")) and
                             (norm_name(a.get("old_given")) != norm_name(a.get("given_name")) or
                              norm_name(a.get("old_surname")) != norm_name(a.get("surname"))))
    f["father_changed"] = bool(ro and _differs(a.get("old_father"), a.get("father_name")))
    f["mother_changed"] = bool(ro and _differs(a.get("old_mother"), a.get("mother_name")))
    old_sp = norm_name(a.get("old_spouse"))
    new_sp = norm_name(a.get("spouse_name")) if a.get("marital") == "Married" else ""
    f["spouse_added"] = bool(ro and not old_sp and new_sp)
    f["spouse_removed"] = bool(ro and old_sp and not new_sp)
    f["spouse_changed"] = bool(ro and old_sp and new_sp and old_sp != new_sp)
    od, nd = parse_date(a.get("old_dob", "")), parse_date(a.get("dob", ""))
    f["dob_changed"] = bool(ro and od and nd and od != nd)
    f["dob_gap_years"] = abs(years_between(od, nd)) if (od and nd) else 0
    f["gender_changed"] = bool(ro and a.get("old_gender") and a.get("gender") and a["old_gender"] != a["gender"])
    f["address_changed"] = bool(ro and a.get("address_same_old") == "No")
    f["remarriage"] = bool(f["spouse_changed"] and a.get("spouse_change_reason") == SPOUSE_REASONS_CHANGED[1])
    f["fresh_married"] = bool(f["fresh"] and a.get("marital") == "Married" and norm_name(a.get("spouse_name")))
    f["need_spouse_proof"] = bool(f["spouse_added"] or f["fresh_married"] or f["remarriage"])
    f["particulars_changed"] = bool(f["name_changed"] or f["dob_changed"] or f["gender_changed"] or f["father_changed"] or
                                    f["mother_changed"] or f["spouse_added"] or f["spouse_changed"] or f["spouse_removed"] or
                                    (TATKAAL_BLOCK_ADDRESS_CHANGE and f["address_changed"]))
    exp = parse_date(a.get("old_expiry_date", ""))
    f["years_since_expiry"] = years_between(exp, date.today()) if exp else None
    return f


def visible_fields(answers):
    """Iterate until stable: a hidden field's stale value must not influence anything else."""
    a = dict(answers)
    for _ in range(4):
        f = derive(a)
        vis = {fd["key"] for fd in FIELDS if fd["show"] is None or fd["show"](a, f)}
        trimmed = {k: v for k, v in a.items() if k in vis}
        if trimmed == a:
            break
        a = trimmed
    return a, derive(a), vis


def psk_choices(a, f):
    info = PSK.get(a.get("rpo", ""), {"psks": [], "cash_psks": []})
    return (info["cash_psks"], True) if f["cash_only"] else (info["psks"], False)


def evaluate(answers):
    clean = {k: (v.strip() if isinstance(v, str) else v) for k, v in answers.items() if not str(k).startswith("_")}
    a, f, vis = visible_fields(clean)
    docs, seen = [], set()
    blocks, warns, attend, changes, info = [], [], [], [], []

    def add(doc_id, group, why="", title=None, carry=None):
        if doc_id and doc_id not in seen:
            seen.add(doc_id)
            c = CATALOG.get(doc_id, {"title": doc_id, "carry": ""})
            docs.append({"id": doc_id, "group": group, "title": title or c["title"], "carry": carry or c["carry"], "why": why})

    def block(key, msg, stop=False, fix=None):
        blocks.append({"key": key, "msg": msg, "stop": stop, "fix": fix or [key]})

    # ---- core proofs chosen by staff
    for key in ("id_proof", "address_proof", "addl_address_proof", "dob_proof"):
        add(_doc_for(key, a.get(key)), G_CORE)
    if "ecnr_proof" in vis:
        add(_doc_for("ecnr_proof", a.get("ecnr_proof")), G_CORE, "ECNR")
    if f["under4"]:
        add("child_photo", G_CORE, "Child below 4 years")

    # ---- re-issue
    if f["reissue"]:
        if f["lost"]:
            add("police_complaint", G_REISSUE)
            add("old_passport_copy", G_REISSUE)
            add("annexure_f", G_FORMS)
        else:
            add("old_passport", G_REISSUE)
        if f["damaged"]:
            add("annexure_f", G_FORMS)

    # ---- changes against the old passport
    chg_names = []
    if f["name_changed"]:
        chg_names.append("name")
        changes.append(f"Name: {a.get('old_given','')} {a.get('old_surname','')} -> {a.get('given_name','')} {a.get('surname','')}")
        add("name_change_proof", G_CHANGES, "Any change in the name on the passport front page")
    if f["father_changed"] or f["mother_changed"]:
        add("parent_name_proof", G_CHANGES, "Parent name changed / corrected")
    for who, key, status_key, aadhaar, death in (("Father", "father_changed", "father_aadhaar_status", "father_aadhaar", "father_death_cert"),
                                                 ("Mother", "mother_changed", "mother_aadhaar_status", "mother_aadhaar", "mother_death_cert")):
        if not f[key]:
            continue
        chg_names.append(f"{who.lower()}'s name")
        low = who.lower()
        changes.append(f"{who}'s name: {a.get('old_' + low, '')} -> {a.get(low + '_name', '')}")
        st = a.get(status_key, "")
        fix = [status_key, low + "_name", "old_" + low]
        if st == OPT["aadhaar_status"][0]:
            add(aadhaar, G_FAMILY, f"{who}'s name is changing")
        elif st == OPT["aadhaar_status"][1]:
            block(status_key, f"{who}'s Aadhaar shows a different name from the application. Get the Aadhaar corrected first, then continue.", True, fix)
        elif st == OPT["aadhaar_status"][2]:
            block(status_key, f"{who}'s Aadhaar is mandatory when the {low}'s name changes. Application cannot proceed without it.", True, fix)
        elif st == OPT["aadhaar_status"][3]:
            add(death, G_FAMILY, f"{who} is deceased")
            warns.append({"key": status_key, "msg": f"{who} is deceased: confirm with the passport office what replaces the Aadhaar."})
    if f["dob_changed"]:
        chg_names.append("date of birth")
        changes.append(f"Date of birth: {a.get('old_dob')} -> {a.get('dob')}")
        add("dob_affidavit", G_CHANGES, "Date of birth correction")
        if f["dob_gap_years"] > 2:
            add("magistrate_order", G_CHANGES, "DOB change of more than 2 years")
        warns.append({"key": "dob", "msg": "DOB differs from the old passport. A DOB correction is hard to get approved: re-check the passport first."})
    if f["gender_changed"]:
        chg_names.append("gender")
        changes.append(f"Gender: {a.get('old_gender')} -> {a.get('gender')}")
        add("sex_affidavit", G_CHANGES)
        add("sex_hospital_cert", G_CHANGES)
    if f["address_changed"]:
        changes.append("Address changed from the old passport")

    # ---- spouse
    if f["need_spouse_proof"]:
        if f["spouse_added"]:
            chg_names.append("spouse name")
            changes.append(f"Spouse name added: {a.get('spouse_name')}")
        proof = a.get("spouse_proof", "")
        if proof == "Marriage certificate":
            add("marriage_cert", G_FAMILY, "Spouse name proof")
        elif proof == "Annexure J":
            add("annexure_j", G_FORMS, "Spouse name proof")
            add("spouse_aadhaar", G_FAMILY, "Needed with Annexure J")
            attend.append("Spouse must be present at the appointment (Annexure J) with Aadhaar and joint photos.")
        if f["remarriage"]:
            add({"First spouse deceased": "spouse_death_cert", "Divorced": "divorce_decree"}.get(a.get("prev_spouse_end")), G_FAMILY, "Re-marriage")
    if f["spouse_changed"]:
        chg_names.append("spouse name")
        changes.append(f"Spouse name: {a.get('old_spouse')} -> {a.get('spouse_name')}")
        if a.get("spouse_change_reason") == SPOUSE_REASONS_CHANGED[0]:
            add("spouse_name_proof", G_CHANGES, "Spouse name correction")
            add("spouse_aadhaar", G_FAMILY, "Spouse name correction")
            warns.append({"key": "spouse_change_reason", "msg": "The booklet does not list a spouse-name spelling correction. Gazette/newspaper proof plus spouse Aadhaar is office practice: confirm on the portal's Document Advisor."})
    if f["spouse_removed"]:
        chg_names.append("spouse name")
        changes.append(f"Spouse name removed: {a.get('old_spouse')}")
        add({"Divorce": "divorce_decree", "Spouse deceased": "spouse_death_cert"}.get(a.get("spouse_change_reason")), G_FAMILY, "Spouse name removed")

    # ---- minor: parent consent
    tk_block = []
    if f["minor"]:
        absent = a.get("absent_parent", "")
        present = {"Father": "Mother", "Mother": "Father"}.get(absent, "")
        if a.get("consent_both") == "Yes":
            add("parent_ids", G_FAMILY, "Both parents")
            add("parent_passports", G_FAMILY, "If the parents hold passports")
            add("annexure_d", G_FORMS, "Both parents consent")
            info.append("Both parents' consent is mandatory. Both sign Annexure D (with Aadhaar / passport number). No Annexure C is needed.")
        elif a.get("consent_both") == "No":
            reason = a.get("absent_reason", "")
            who = present or "applying parent"
            if reason:
                add("applying_parent_id", G_FAMILY, "Parent giving consent", title=f"{present + chr(39) + 's' if present else 'Applying parent' + chr(39) + 's'} Aadhaar (applying parent)")
                add("parent_passports", G_FAMILY, "If the parents hold passports")
                attend.append(f"{who.capitalize() if not present else present} (applying parent) must attend the appointment with the child.")
                info.append("Both parents' consent is mandatory. When one parent cannot give it, the applying parent signs Annexure C (the reason) together with Annexure D.")
            if reason.startswith("Abroad"):
                for d in ("annexure_c", "annexure_d", "absent_passport", "absent_departure", "absent_residence_id", "absent_visa"):
                    add(d, G_FORMS if d.startswith("annexure") else G_FAMILY, "Parent abroad")
                info.append("Parent abroad: colour copies of that parent's passport, the departure stamp page, residence ID of that country and a visa. Make sure every one is valid and not expired.")
                warns.append({"key": "absent_reason", "msg": "Check every document of the parent abroad is valid and not expired."})
            elif reason.startswith("Deceased"):
                add("annexure_d", G_FORMS, "Deceased parent")
                add("parent_death_cert", G_FAMILY, "Deceased parent")
                info.append("Deceased parent: death certificate and Annexure D signed by the surviving parent. Annexure C is not needed.")
                tk_block.append(("Minor case with a deceased parent cannot apply under Tatkaal", ["tatkaal", "consent_both", "absent_reason"]))
            elif reason.startswith("Divorced"):
                for d in ("annexure_c", "annexure_d"):
                    add(d, G_FORMS, "Divorced parents")
                add("custody_order", G_FAMILY, "Divorced parents")
                info.append("Divorced parents: court order for custody of the child (with the applying parent), Annexure C and D signed by the applying parent.")
            elif reason.startswith("Separated"):
                for d in ("annexure_c", "annexure_d"):
                    add(d, G_FORMS, "Separated, no court case")
                info.append("Separated, no court case: Annexure C (reason: separated, no court case pending) and Annexure D signed by the applying parent, with that parent's Aadhaar. Child's birth certificate must show both parents' names.")
                tk_block.append(("Minor case with separated parents cannot apply under Tatkaal", ["tatkaal", "consent_both", "absent_reason"]))
            elif reason.startswith("Deserted"):
                for d in ("annexure_c", "annexure_d"):
                    add(d, G_FORMS, "Parent deserted / not traceable")
                info.append("Deserted / whereabouts unknown: Annexure C stating the other parent has deserted and is not traceable, and Annexure D, signed by the applying parent.")
            elif reason.startswith("Child born"):
                for d in ("annexure_c", "annexure_d"):
                    add(d, G_FORMS, "Single parent")
                info.append("Child born out of wedlock: single parent signs Annexure C and D; the child's birth certificate is the key proof.")
                tk_block.append(("Single-parent minor case cannot apply under Tatkaal", ["tatkaal", "consent_both", "absent_reason"]))
        if f["age"] is not None and 15 <= f["age"] < 18:
            warns.append({"key": "dob", "msg": "Age 15-17: the customer chooses between a passport valid till 18 and a 10-year passport (adult fee)."})
        if f["under4"]:
            info.append("Child below 4 years: bring a recent passport-size photograph (4.5 x 3.5 cm, white background).")

    # ---- Tatkaal
    if f["lost"]:
        tk_block.append(("Lost passport cannot apply under Tatkaal", ["tatkaal", "reason"]))
    if f["tatkaal"]:
        for msg, fix in tk_block:
            block("tatkaal", "NOT POSSIBLE IN TATKAAL: " + msg + ". Choose Normal.", True, fix)
        if f["particulars_changed"]:
            block("tatkaal", "NOT POSSIBLE IN TATKAAL: change in particulars is not allowed (" + ", ".join(sorted(set(chg_names))) +
                  "). Choose Normal, or correct the entry if it was a typing mistake.", True, ["tatkaal"] + IDENTITY_KEYS)
        if a.get("tatkaal_match") == "No":
            block("tatkaal_match", "NOT POSSIBLE IN TATKAAL: name, date of birth and gender must be identical on the ID proof, DOB proof and passport. Choose Normal.",
                  True, ["tatkaal", "tatkaal_match"])
        if f["fresh"]:
            add("tatkaal_ids", G_CORE, "Tatkaal")
        if f["reissue"] and (f["years_since_expiry"] or 0) > 3:
            warns.append({"key": "tatkaal", "msg": "Booklet asks for out-of-turn ID documents (doc 41) with Tatkaal when the passport expired more than 3 years ago. Office practice differs: confirm."})
    if f["lost"]:
        warns.append({"key": "reason", "msg": "Lost passport: police verification is usually required, so processing takes longer."})

    # ---- PSK / RPO
    choices, locked = psk_choices(a, f)
    if f["cash_only"] and a.get("rpo") and not choices:
        block("rpo", f"Damaged/lost passports need a cash-counter PSK, but none is configured for RPO {a['rpo']} (config/psk.json).", True, ["rpo", "reason"])
    psk = a.get("psk", "")
    if psk and choices and psk.upper() not in [c.upper() for c in choices]:
        block("psk", "Selected centre is not allowed for this case.")
    if f["cash_only"] and choices:
        loc = f"VERIFIED: book only at {', '.join(choices)}. Damaged/lost passport fee is paid in cash and only these centres have a cash counter."
    else:
        loc = "Customer may choose any PSK/POPSK under this RPO that suits them."
    appt = {"locked": locked, "choices": choices, "line": loc, "selected": psk}

    # ---- format checks
    for k in ("dob", "old_dob", "old_issue_date", "old_expiry_date"):
        if a.get(k):
            d = parse_date(a[k])
            if not d or not (1900 <= d.year <= 2100):
                block(k, "Use a real date as DD/MM/YYYY")
            elif k == "dob" and d > date.today():
                block(k, "Date of birth is in the future")
    if a.get("mobile") and not re.fullmatch(r"[6-9]\d{9}", a["mobile"]):
        block("mobile", "Mobile must be 10 digits starting with 6-9")
    if a.get("pin") and not re.fullmatch(r"\d{6}", a["pin"]):
        block("pin", "PIN must be 6 digits")
    if a.get("old_passport_no") and not re.fullmatch(r"[A-Z0-9]{8}", a["old_passport_no"]):
        block("old_passport_no", "Passport number is 8 characters")

    # ---- missing required
    missing = [fd["key"] for fd in FIELDS if fd["key"] in vis and fd["req"] and not a.get(fd["key"])]
    if a.get("marital") == "Married" and not a.get("spouse_name") and f["fresh"]:
        missing.append("spouse_name")

    state = a.get("state", "")
    sel_choices = {"rpo": list(PSK.keys()), "psk": choices, "district": GEO.get(state, []),
                   "spouse_change_reason": SPOUSE_REASONS_REMOVED if f["spouse_removed"] else SPOUSE_REASONS_CHANGED}
    order = {g: i for i, g in enumerate(GROUPS)}
    docs.sort(key=lambda d: order[d["group"]])
    stops = [b for b in blocks if b.get("stop")]
    return {
        "visible": sorted(vis), "choices": sel_choices, "docs": docs, "attend": attend, "info": info,
        "warnings": warns, "blocks": blocks, "stops": bool(stops), "missing": missing, "changes": changes, "appointment": appt,
        "fee": fee(a, f), "case": case_label(a, f),
        "facts": {k: v for k, v in f.items() if isinstance(v, (bool, int, float, type(None)))},
        "ok": not blocks and not missing, "answers": a,
    }


def case_label(a, f):
    if f["fresh"]:
        base = "Fresh" + (" (minor)" if f["minor"] else "")
    elif f["reissue"]:
        base = "Re-issue: " + (a.get("reason", "").split(" (")[0] or "?") + (" (minor)" if f["minor"] else "")
    else:
        return ""
    tags = [t for t, on in (("name change", f["name_changed"]), ("parent name", f["father_changed"] or f["mother_changed"]),
                            ("spouse name", f["spouse_added"] or f["spouse_changed"] or f["spouse_removed"]),
                            ("DOB change", f["dob_changed"]), ("address change", f["address_changed"])) if on]
    return base + (" + " + ", ".join(tags) if tags else "")


def fee(a, f):
    if not (f["fresh"] or f["reissue"]):
        return {"base": 0, "rebate": 0, "tatkaal": 0, "total": 0}
    idx = 1 if str(a.get("booklet", "")).startswith("60") else 0
    if f["cash_only"]:
        base = (4250, 4250) if f["minor"] else (5000, 6000)
    else:
        base = (1750, 1750) if f["minor"] else (2500, 3500)
    base = base[idx]
    age = f["age"]
    rebate = round(base * 0.10) if f["fresh"] and age is not None and (age <= 8 or age > 60) else 0
    tk = 2500 if f["tatkaal"] else 0
    return {"base": base, "rebate": rebate, "tatkaal": tk, "total": base - rebate + tk}
