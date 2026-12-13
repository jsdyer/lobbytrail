"""Render a portable US quarterly report view and registry navigation."""
import csv
from html import escape
import json

import lda
import fara


def period(row):
    return f"{row['year']} Q{row['quarter']}"


def publish(dist):
    fara.publish(dist)
    snapshot = json.loads(lda.OUTPUT.read_text())
    lda.validate(snapshot)
    rows = snapshot["quarters"]
    last = rows[-1]
    us = dist / "us"
    (us / "quarterly.json").write_bytes(lda.OUTPUT.read_bytes())
    with (us / "quarterly.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["year", "quarter", "reports_Qn", "no_activity_QnY", "amendments_nA",
                         "source", "accessed_utc", "notice"])
        for row in rows:
            writer.writerow([row[name] for name in ("year", "quarter", *lda.CODES)] +
                            [snapshot["source"], snapshot["checked"], snapshot["notice"]])

    page = us / "index.html"
    tags = {
        "RANGE": f'{period(rows[0])} to {period(last)}',
        "CHECKED": snapshot["checked"][:10],
        "NOTICE": escape(snapshot["notice"]),
        "RECENT": (f'For {period(last)}, LDA.gov recorded {last["reports"]:,} standard reports, '
                   f'{last["noActivity"]:,} reports declaring no activity and '
                   f'{last["amendments"]:,} standard amendments.'),
        "ROWS": "".join(f'<tr><th scope="row">{period(row)}</th>' +
                        ''.join(f'<td>{row[n]:,}</td>' for n in lda.CODES) + '</tr>' for row in reversed(rows)),
        "DATA": json.dumps(rows, separators=(",", ":")),
    }
    html = page.read_text()
    for key, value in tags.items():
        html = html.replace("{{" + key + "}}", value)
    page.write_text(html)

    # Give each directory the same local navigation, even on a static preview.
    for page in dist.rglob("index.html"):
        rel = page.parent.relative_to(dist)
        current = rel.parts[0] if rel.parts else ""
        target = "toronto" if current == "results" else current
        base = "../" * len(rel.parts) or "./"
        nav = '<nav class="wrap scopes" aria-label="Lobbying registries">'
        for key, text in [("", "Canada · Federal"), ("toronto", "Toronto"), ("us", "U.S. filings"), ("fara", "U.S. foreign representation")]:
            link = base + (key + "/" if key else "")
            active = ' aria-current="page"' if key == target else ''
            nav += f'<a href="{link}"{active}>{text}</a>'
        if 'class="wrap scopes"' in page.read_text():
            continue
        html = page.read_text().replace('<div class="hero">', nav + '</nav><div class="hero">', 1)
        page.write_text(html)
