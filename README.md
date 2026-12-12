# PSK Intake desk (staff only, runs on this PC)

Staff fill the passport intake form. The page works out the document list live, and on Submit:
a checklist PDF downloads to this PC, and one row is added to your Google Sheet. Nothing else about the customer is kept.

## Setup (once)
1. Install Python 3.11+ (tick "Add to PATH").
2. Double-click `install.bat`. It installs everything and puts a **PSK Intake** shortcut on the Desktop.
3. Google Sheet: Extensions > Apps Script > paste `apps_script.gs` > set TOKEN > Deploy > New deployment > type **Web app** > Execute as **Me** > Who has access **Anyone** > Deploy > Authorize (Advanced > Go to project) > copy the `/exec` URL.
   If check_sheet.bat says "getSheetByName of null", the script is not attached to the sheet: paste the Sheet ID (from its URL) into SHEET_ID at the top of the script.
   After editing the script later: Deploy > Manage deployments > pencil > Version: New version > Deploy (the URL stays the same).
   Put the URL and token in `.env` (`SHEET_WEBHOOK_URL`, `SHEET_TOKEN`). Without this the PDF still works and the sheet is skipped.
4. Optional: `selftest.bat` checks the rules and PDF.

## If the shortcut does nothing
Double-click `start.bat` in this folder. If it shows a message, that is the reason (usually: run `install.bat` first). If you move the folder, run `install.bat` again so the shortcut points to the new place.

## Daily use
Click the **PSK Intake** shortcut. It opens http://127.0.0.1:2910 (only this PC can open it). Keep the black window open while working.
A draft autosaves on this PC (deleted on Submit, or after 3 days). Refresh is safe.

## What you can edit without code (config/ folder)
- `documents.json`: every document's title and the "how to carry" wording shown in the PDF.
- `psk.json`: RPO list, PSK/POPSK per RPO, and `cash_psks` (the only centres allowed for damaged/lost passports).
  Mumbai/Pune/Nagpur PSKs are from the official PSK list; Mumbai POPSKs are from older MEA documents, so confirm them on the portal
  and edit. An RPO with an empty list lets staff type the centre name.
- `options.json`: the dropdown lists for ID / address / DOB / ECNR proofs.

## Form behaviour
- 7 steps with a live checklist on the right; the Old passport step appears only for re-issue. Everything types in capitals; DOB gets its slashes by itself;
  mobile is limited to 10 digits, PIN to 6, passport number to 8 characters, dates to a 4-digit year.
- If the case becomes impossible (for example Tatkaal for a lost passport, or any change of name/DOB/gender/parents/spouse under Tatkaal, or Tatkaal
  when name/DOB/gender are not identical on every document) a red banner appears and the rest of the form is locked until the cause is changed.
- Default proofs: Aadhaar (ID and address), bank passbook (additional address, 18+), PAN (DOB); a child gets birth certificate.
- Old passport step: "Same as application" next to each field, or one tick to copy everything when nothing changed.
- District suggestions exist for Maharashtra, Goa, Gujarat, Karnataka, Kerala and Delhi (config/geo.json); for other states staff types the district.

## Rules built in (code: rules.py)
Any change in applicant name vs old passport -> Gazette or newspaper cutting. Spouse added -> marriage certificate or Annexure J
(J = spouse Aadhaar, spouse present, joint photos). Parent name change -> Gazette/newspaper + that parent's Aadhaar (name must match,
otherwise blocked). DOB difference -> affidavit (+ magistrate order if over 2 years). Damaged -> Annexure F, lost -> police complaint +
passport copy + Annexure F; both limited to cash-counter PSKs. Minor -> Annexure D, or C + D when one parent is absent (abroad
parent: passport, departure stamp page, residence ID, visa colour copies; deceased: death certificate). Tatkaal is switched off
where the booklet does not allow it. Expiry over 3 years with no change adds nothing.

## Sheet columns
Entry ID | Date | Name | DOB | Mobile | Fresh/Re-issue | Case | Normal/Tatkaal | PSK location | Appointment date | ARN | File No | Status.
If the internet is down, rows wait in `data/pending_sheet.jsonl` and are sent later.
Next phases (not built yet): mail watcher fills File No, status tracker fills Status. Both update rows by Entry ID or ARN.
