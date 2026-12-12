"""Checklist PDF: HTML -> PDF with the Chromium that Playwright installs (no other PDF library needed)."""
from flask import render_template

import config
from rules import GROUPS


def make_pdf(res, entry_id, today):
    a = res["answers"]
    groups = [(g, [d for d in res["docs"] if d["group"] == g]) for g in GROUPS]
    html = render_template("pdf.html", a=a, res=res, groups=[g for g in groups if g[1]], entry_id=entry_id,
                           today=today, office=config.OFFICE_NAME)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.set_content(html, wait_until="load")
        pdf = pg.pdf(format="A4", print_background=True, margin={"top": "14mm", "bottom": "14mm", "left": "13mm", "right": "13mm"})
        b.close()
    return pdf
