// Google Sheet > Extensions > Apps Script > paste > set TOKEN > Deploy > New deployment > Web app
// Execute as: Me | Who has access: Anyone -> put the web app URL in .env as SHEET_WEBHOOK_URL and TOKEN as SHEET_TOKEN.
// Columns (row 1 is created automatically): Entry ID | Date | Name | DOB | Mobile | Fresh/Re-issue | Case |
// Normal/Tatkaal | PSK location | Appointment date | ARN | File No | Status
const TOKEN = "CHANGE_THIS_SECRET";
const SHEET_NAME = "Applications";
// Paste the ID from the Sheet URL: docs.google.com/spreadsheets/d/<THIS PART>/edit
// Needed when the script is NOT opened from the sheet's Extensions > Apps Script menu (a standalone project has no active sheet).
const SHEET_ID = "";
const HEAD = ["Entry ID","Date","Name","DOB","Mobile","Fresh/Re-issue","Case","Normal/Tatkaal","PSK location","Appointment date","ARN","File No","Status"];
const COL = {}; HEAD.forEach((h, i) => COL[h] = i + 1);

function doGet() { return out({ ok: true, info: "PSK sheet web app is live (POST only)" }); }   // open the /exec URL in a browser to test

function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents);
    if (d.token !== TOKEN) return out({ ok: false, error: "bad token" });
    if (d.action === "ping") return out({ ok: true, info: "spreadsheet \"" + spreadsheet_().getName() + "\", rows go to tab \"" + SHEET_NAME + "\"" });
    const sh = sheet_();
    if (d.action === "add") {
      const r = sh.getLastRow() + 1;
      const rng = sh.getRange(r, 1, 1, d.row.length);
      rng.setNumberFormat("@");            // text, so dates/ARN stay exactly as typed
      rng.setValues([d.row]);
      return out({ ok: true, tab: sh.getName(), row: r, book: sh.getParent().getName() });
    }
    if (d.action === "update") {           // used later by the mail watcher / status tracker
      const row = find_(sh, d.by || "Entry ID", d.key);
      if (!row) return out({ ok: false, error: "not found" });
      Object.keys(d.set || {}).forEach(h => sh.getRange(row, COL[h]).setNumberFormat("@").setValue(d.set[h]));
      return out({ ok: true });
    }
    return out({ ok: false, error: "unknown action" });
  } catch (err) {
    return out({ ok: false, error: "script error: " + err.message });   // visible in the app instead of a blank error page
  }
}

function spreadsheet_() {
  const ss = SHEET_ID ? SpreadsheetApp.openById(SHEET_ID) : SpreadsheetApp.getActive();
  if (!ss) throw new Error("No spreadsheet found: paste the Sheet ID into SHEET_ID at the top of the script");
  return ss;
}
function sheet_() {
  const ss = spreadsheet_();
  const sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
  if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); }
  return sh;
}
function find_(sh, header, key) {
  const n = sh.getLastRow() - 1; if (n < 1) return 0;
  const vals = sh.getRange(2, COL[header], n, 1).getValues().flat().map(String);
  const i = vals.indexOf(String(key));
  return i < 0 ? 0 : i + 2;
}
function out(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
