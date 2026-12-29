#!/usr/bin/env python3
"""Baut die Konkurrenzanalyse (konkurrenz-analyse.html) aus denselben Messungen wie build_dashboard.py."""
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from build_dashboard import ROOT, load_data
from check_occupancy import CSV_PATH


def holidays(year):
    """Gesetzliche Feiertage in der Stadt Augsburg."""
    a, b, c = year % 19, year // 100, year % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    easter = date(year, f // 31, f % 31 + 1)
    fixed = {(1, 1): "Neujahr", (1, 6): "Heilige Drei Könige", (5, 1): "Tag der Arbeit",
             (8, 8): "Augsburger Friedensfest", (8, 15): "Mariä Himmelfahrt",
             (10, 3): "Tag der Deutschen Einheit", (11, 1): "Allerheiligen",
             (12, 25): "1. Weihnachtstag", (12, 26): "2. Weihnachtstag"}
    moving = {-2: "Karfreitag", 1: "Ostermontag", 39: "Christi Himmelfahrt", 50: "Pfingstmontag", 60: "Fronleichnam"}
    return {**{date(year, *key).isoformat(): name for key, name in fixed.items()},
            **{(easter + timedelta(days=n)).isoformat(): name for n, name in moving.items()}}


BROWSERS = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "google-chrome", "chromium", "chrome")
PHONE = "<style>body{width:375px}</style>"  # Das Diagramm wird in Handybreite gezeichnet.


def prerender(page):
    """Schreibt die fertigen Zahlen fest in die Seite, damit sie auch ohne JavaScript erscheinen (WhatsApp-Vorschau)."""
    browser = next(filter(None, map(shutil.which, BROWSERS)), None)
    if not browser:
        return None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source = Path(folder) / "seite.html"
        source.write_text(page.replace("</head>", PHONE + "</head>", 1), encoding="utf-8")
        try:
            result = subprocess.run(
                [browser, "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={folder}/profil",
                 "--dump-dom", source.as_uri()],
                capture_output=True, encoding="utf-8", timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
    html = result.stdout
    if 'class="clubs" id="clubs"><thead>' not in html or "<svg" not in html:
        return None
    return html.replace(PHONE, "", 1).replace(' class="js"', "", 1)


def main():
    try:
        data = load_data(CSV_PATH)
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    if not data["records"]:
        sys.exit("Keine Messungen vorhanden.")
    years = {int(record[0][:4]) for record in data["records"]}
    data["holidays"] = {day: name for year in years for day, name in holidays(year).items()}
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (ROOT / "dashboard" / "konkurrenz.html").read_text(encoding="utf-8")
    output = ROOT / "konkurrenz-analyse.html"
    page = template.replace("<!-- DATA -->", payload)
    static = prerender(page)
    if not static:
        print("Achtung: Chrome fehlt oder antwortet nicht. Ohne JavaScript, etwa in der WhatsApp-Vorschau, bleibt die Datei leer.", file=sys.stderr)
    output.write_text(static or page, encoding="utf-8")
    print(f"{output} · {len(data['records'])} Platz-Tage")


if __name__ == "__main__":
    main()
