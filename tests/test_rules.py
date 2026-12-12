import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rules

BASE = dict(rpo="Mumbai", tatkaal="Normal", booklet="36 pages", given_name="RAHUL SURESH", surname="PATIL", gender="Male",
            dob="01/06/1968", pob="CHIPLUN", marital="Single", mobile="9876543210", father_name="SURESH PATIL", mother_name="SUNITA PATIL",
            house="12 GANESH NAGAR", city="CHIPLUN", state="Maharashtra", district="Ratnagiri", police_station="CHIPLUN", pin="415605",
            id_proof="Aadhaar", address_proof="Aadhaar", addl_address_proof="Bank passbook (with photo)", dob_proof="PAN card", psk="Andheri (PSK)")
OLD = dict(applying="Re-issue", reason="Renewal (expired / about to expire)", address_same_old="Yes", old_passport_no="Z1234567",
           old_given="RAHUL SURESH", old_surname="PATIL", old_gender="Male", old_dob="01/06/1968", old_father="SURESH PATIL",
           old_mother="SUNITA PATIL", old_issue_date="01/01/2016", old_expiry_date="31/12/2025")
FRESH = {**BASE, "applying": "Fresh", "dob": "01/02/1990", "education": "Graduate and above", "ecnr": "Yes", "ecnr_proof": "SSC (10th) certificate"}
MINOR = {**BASE, "applying": "Fresh", "dob": "01/01/2015", "dob_proof": "Birth certificate", "addl_address_proof": "", "psk": "Andheri (PSK)", "consent_both": "Yes"}


def ids(r): return [d["id"] for d in r["docs"]]
def blocked(r, key=None): return [b for b in r["blocks"] if key is None or b["key"] == key]
def stops(r): return [b for b in r["blocks"] if b["stop"]]


def run():
    # fresh, married, ECNR with Annexure J
    r = rules.evaluate({**FRESH, "marital": "Married", "spouse_name": "ANITA PATIL", "spouse_proof": "Annexure J", "psk": "Andheri (PSK)"})
    assert r["ok"] and {"aadhaar", "bank_passbook", "pan", "ssc", "annexure_j", "spouse_aadhaar"} <= set(ids(r)) and r["attend"], (ids(r), r["missing"], r["blocks"])
    # plain renewal: nothing extra even when expired more than 3 years; DOB proof (PAN) still collected
    r = rules.evaluate({**BASE, **OLD, "old_expiry_date": "01/01/2020", "psk": "Andheri (PSK)"})
    assert r["ok"] and ids(r) == ["aadhaar", "bank_passbook", "pan", "old_passport"] and not r["changes"], (ids(r), r["missing"], r["blocks"])
    # any name change -> gazette/newspaper; spouse added -> marriage certificate
    r = rules.evaluate({**BASE, **OLD, "given_name": "ANITA SURESH", "surname": "KULKARNI", "marital": "Married", "spouse_name": "VIKAS KULKARNI",
                        "spouse_proof": "Marriage certificate", "psk": "Andheri (PSK)"})
    assert r["ok"] and {"name_change_proof", "marriage_cert"} <= set(ids(r)) and len(r["changes"]) == 2
    # father's name changes: Aadhaar mismatch / missing = STOP; match = docs
    r = rules.evaluate({**BASE, **OLD, "father_name": "SURESH RAMA PATIL", "father_aadhaar_status": "Aadhaar available but name is different", "psk": "Andheri (PSK)"})
    assert stops(r) and r["stops"] and "father_aadhaar_status" in stops(r)[0]["fix"] and not r["ok"]
    r = rules.evaluate({**BASE, **OLD, "father_name": "SURESH RAMA PATIL", "father_aadhaar_status": "Aadhaar not available", "psk": "Andheri (PSK)"})
    assert stops(r)
    r = rules.evaluate({**BASE, **OLD, "father_name": "SURESH RAMA PATIL", "father_aadhaar_status": "Aadhaar available and name matches the application", "psk": "Andheri (PSK)"})
    assert r["ok"] and {"parent_name_proof", "father_aadhaar"} <= set(ids(r))
    # spouse changed: spelling vs re-marriage
    r = rules.evaluate({**BASE, **OLD, "old_spouse": "ANITA", "marital": "Married", "spouse_name": "ANEETA", "spouse_change_reason": "Spelling correction of spouse name", "psk": "Andheri (PSK)"})
    assert {"spouse_name_proof", "spouse_aadhaar"} <= set(ids(r)) and r["warnings"]
    r = rules.evaluate({**BASE, **OLD, "old_spouse": "ANITA", "marital": "Married", "spouse_name": "SEEMA", "spouse_change_reason": "Re-marriage (new spouse)",
                        "spouse_proof": "Annexure J", "prev_spouse_end": "Divorced", "psk": "Andheri (PSK)"})
    assert {"annexure_j", "spouse_aadhaar", "divorce_decree"} <= set(ids(r)), ids(r)
    # damaged / lost: cash PSKs only
    r = rules.evaluate({**BASE, **OLD, "reason": "Damaged (readable)", "psk": ""})
    assert "annexure_f" in ids(r) and r["appointment"]["locked"] and r["appointment"]["choices"] == ["Lower Parel (PSK)", "Andheri (PSK)", "Malad (PSK)"]
    assert "VERIFIED" in r["appointment"]["line"] and r["fee"]["base"] == 5000
    assert blocked(rules.evaluate({**BASE, **OLD, "reason": "Damaged (readable)", "psk": "Thane II (PSK)"}), "psk")
    r = rules.evaluate({**BASE, **OLD, "reason": "Lost / stolen", "psk": "Malad (PSK)"})
    assert {"police_complaint", "old_passport_copy", "annexure_f"} <= set(ids(r)) and "old_passport" not in ids(r) and r["ok"]
    # Tatkaal + lost = STOP
    r = rules.evaluate({**BASE, **OLD, "reason": "Lost / stolen", "tatkaal": "Tatkaal", "tatkaal_match": "Yes", "psk": "Malad (PSK)"})
    assert stops(r) and "NOT POSSIBLE IN TATKAAL" in stops(r)[0]["msg"] and set(stops(r)[0]["fix"]) == {"tatkaal", "reason"}
    # Tatkaal + any change in particulars = STOP (name, DOB, gender, parents, spouse)
    for chg in ({"given_name": "ANITA SURESH"}, {"dob": "01/01/1967", "dob_proof": "PAN card"}, {"gender": "Female"}, {"mother_name": "SUNITA RAO"},
                {"marital": "Married", "spouse_name": "ANITA", "spouse_proof": "Marriage certificate"}):
        r = rules.evaluate({**BASE, **OLD, **chg, "tatkaal": "Tatkaal", "tatkaal_match": "Yes", "psk": "Andheri (PSK)"})
        assert any("change in particulars" in b["msg"] for b in stops(r)), (chg, r["blocks"])
    # Tatkaal address change alone is allowed (booklet); identity not matching = STOP
    r = rules.evaluate({**BASE, **OLD, "address_same_old": "No", "tatkaal": "Tatkaal", "tatkaal_match": "Yes", "psk": "Andheri (PSK)"})
    assert r["ok"], (r["blocks"], r["missing"])
    r = rules.evaluate({**BASE, **OLD, "tatkaal": "Tatkaal", "tatkaal_match": "No", "psk": "Andheri (PSK)"})
    assert stops(r) and "identical" in stops(r)[0]["msg"]
    r = rules.evaluate({**BASE, **OLD, "tatkaal": "Tatkaal", "psk": "Andheri (PSK)"})
    assert "tatkaal_match" in r["missing"]
    # minor: both consent, each reason has its own documents and explanation
    r = rules.evaluate(MINOR)
    assert r["ok"] and {"annexure_d", "parent_ids"} <= set(ids(r)) and "annexure_c" not in ids(r) and "ecnr_proof" not in ids(r) and r["info"], (ids(r), r["missing"])
    for reason, need, tk_stop in (("Abroad / cannot come", {"annexure_c", "annexure_d", "absent_passport", "absent_departure", "absent_residence_id", "absent_visa"}, False),
                                  ("Deceased", {"annexure_d", "parent_death_cert"}, True),
                                  ("Divorced (custody with applying parent)", {"annexure_c", "annexure_d", "custody_order"}, False),
                                  ("Separated (no court case)", {"annexure_c", "annexure_d"}, True),
                                  ("Deserted / whereabouts unknown", {"annexure_c", "annexure_d"}, False),
                                  ("Child born out of wedlock (single parent)", {"annexure_c", "annexure_d"}, True)):
        m = {**MINOR, "consent_both": "No", "absent_parent": "Father", "absent_reason": reason}
        r = rules.evaluate(m)
        assert need <= set(ids(r)) and "applying_parent_id" in ids(r) and len(r["info"]) >= 2 and r["attend"], (reason, ids(r))
        rt = rules.evaluate({**m, "tatkaal": "Tatkaal", "tatkaal_match": "Yes"})
        assert bool(stops(rt)) == tk_stop, (reason, rt["blocks"])
    # child below 4 years: photo; DOB mismatch with old passport: correction docs
    assert "child_photo" in ids(rules.evaluate({**MINOR, "dob": "01/01/2024"})) and "child_photo" not in ids(rules.evaluate(MINOR))
    r = rules.evaluate({**BASE, **OLD, "dob": "01/01/1967", "psk": "Andheri (PSK)"})
    assert {"dob_affidavit", "pan"} <= set(ids(r)) and "magistrate_order" not in ids(r) and r["warnings"]
    assert "magistrate_order" in ids(rules.evaluate({**BASE, **OLD, "dob": "01/01/1965", "psk": "Andheri (PSK)"}))
    # hidden stale answers ignored; format limits
    r = rules.evaluate({**BASE, **OLD, "applying": "Fresh", "education": "Graduate and above", "ecnr": "No", "psk": "Andheri (PSK)"})
    assert "old_passport" not in ids(r) and not r["changes"]
    assert blocked(rules.evaluate({**FRESH, "dob": "01/01/20003"}), "dob") and blocked(rules.evaluate({**FRESH, "mobile": "98765"}), "mobile")
    assert blocked(rules.evaluate({**BASE, **OLD, "old_passport_no": "Z123"}), "old_passport_no")
    assert rules.evaluate({**FRESH, "state": "Maharashtra"})["choices"]["district"][0] == "Ahmednagar"
    print("rules OK")


if __name__ == "__main__":
    run()
