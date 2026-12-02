"""Render the dated office-holder types attached to Toronto subject registrations."""
from collections import Counter, defaultdict
from html import escape
import json
from math import ceil
from urllib.parse import urlencode


# Keep a role's colour and place in the stack stable between subjects and exports.
ROLE_STYLES = {
    'Member of Council': ('Council member', '#78caba'),
    'Staff of Member of Council': ('Council staff', '#368886'),
    'Employee of the City': ('City employee', '#d5b473'),
    'Employee of Local Board': ('Local board employee', '#e18864'),
    'Member of Local Board': ('Local board member', '#af8cc0'),
    'Staff of Member of Local Board': ('Local board member’s staff', '#7c83bd'),
    'Member of Advisory Body': ('Advisory body member', '#e9e6d4'),
}


def read_office_years(folder, cases, labels):
    years = defaultdict(Counter)
    examples = {}
    by_shard = defaultdict(list)
    for case in cases:
        by_shard[int(case[0][2:]) % 64].append(case[0])
    for shard, identifiers in by_shard.items():
        records = json.loads((folder / f'{shard}.json').read_bytes())
        for identifier in identifiers:
            for day, _method, _office, role_id, _position in records[identifier]:
                year = int(day[:4])
                role = labels[role_id] or 'Unspecified role'
                years[year][role] += 1
                key = (year, role)
                # One reproducible example per role, using the latest reported date.
                example = (day, identifier)
                if key not in examples or example > examples[key]:
                    examples[key] = example
    return years, examples


def office_mix(folder, cases, labels, edition, title, subject):
    years, examples = read_office_years(folder, cases, labels)
    if not years:
        return '<p>No dated communication entries are available for an office-role comparison.</p>'
    all_roles = set().union(*(rows.keys() for rows in years.values()))
    roles = [r for r in ROLE_STYLES if r in all_roles] + sorted(all_roles - ROLE_STYLES.keys())
    last_year = max(max(years), int(edition[:4]))
    year_range = range(min(years), last_year + 1)
    complete_years = [y for y in years if y < int(edition[:4])]
    chosen = max(complete_years, default=max(years))
    peak = max(sum(rows.values()) for rows in years.values())
    step = 10 ** max(0, len(str(peak)) - 2)
    ceiling = ceil(peak / step) * step

    def style(role):
        return ROLE_STYLES.get(role, (role, '#c4c5bc'))

    key = ''.join(f'<li><i style="--role:{style(r)[1]}"></i>{escape(style(r)[0])}</li>' for r in roles)
    columns, panels, options = [], [], []
    for year in year_range:
        counts = years[year]
        total = sum(counts.values())
        segments = ''.join(
            f'<i style="--role:{style(r)[1]};--count:{counts[r]/ceiling:.8%};--share:{counts[r]/total:.8%}"></i>'
            for r in roles if counts[r]
        )
        label = f'{year}, {total:,} dated entries'
        columns.append(
            f'<a class="office-year" href="#office-{year}" data-year="{year}" aria-label="{label}" title="{label}">'
            f'<span class="office-stack" aria-hidden="true">{segments}</span>'
            f'<span class="year-tick">{year}</span></a>'
        )
        options.append(f'<option{" selected" if year == chosen else ""}>{year}</option>')
        rows = []
        for role in roles:
            n = counts[role]
            if not n:
                continue
            day, registration = examples[(year, role)]
            query = urlencode({'q': registration, 'subject': subject, 'year': year, 'day': day, 'role': role})
            rows.append(
                f'<tr><th scope="row"><i style="--role:{style(role)[1]}"></i>{escape(role)}</th>'
                f'<td>{n:,}</td><td>{100*n/total:.1f}%</td>'
                f'<td><a href="../../toronto/?{escape(query)}">{escape(registration)}</a>'
                f'<small>{day}</small></td></tr>'
            )
        if rows:
            content = (
                '<table><thead><tr><th scope="col">Filed office role</th><th scope="col">Entries</th>'
                '<th scope="col">Share</th><th scope="col">Example filing</th></tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table>'
            )
        else:
            content = '<p>No dated entries in this subject’s registrations for this year.</p>'
        year_query = urlencode({'subject': subject, 'year': year})
        panels.append(
            f'<details id="office-{year}" class="office-detail"{" open" if year == chosen else ""}>'
            f'<summary>{year} · {total:,} dated entries</summary>{content}'
            f'<p><a href="../../toronto/?{escape(year_query)}">Browse registrations with entries in {year}</a></p></details>'
        )

    return f'''<section id="office-mix" class="office-mix" data-default="{chosen}" aria-labelledby="mix-name">
<div class="office-plot" data-scale="count">
<div class="office-head"><div><p class="office-context">{escape(title)}</p><h2 id="mix-name">Office roles by year</h2></div>
<div class="office-scales" role="group" aria-label="Chart scale" hidden>
<button type="button" data-scale="count" aria-pressed="true">Entries</button>
<button type="button" data-scale="share" aria-pressed="false">Share</button></div></div>
<p class="office-intro">Each column counts dated communication entries. Its colours show the office roles recorded for those entries.</p>
<ul class="office-key" aria-label="Office roles"> {key}</ul>
<div class="office-axes"><div class="office-axis" aria-hidden="true"><span data-units="count">{ceiling:,}</span><span data-units="share" hidden>100%</span><span data-units="count">{ceiling / 2:g}</span><span data-units="share" hidden>50%</span><span>0</span></div>
<div class="office-bars">{"".join(columns)}</div></div>
<p class="office-edition">Select a year to inspect the filings. City of Toronto export · {edition}</p></div>
<div class="office-receipts">
<label class="office-select" hidden>Communication year<select id="office-picker">{"".join(options)}</select></label>
<div class="office-panels">{"".join(panels)}</div></div>
<p class="office-caption">The subject belongs to the registration. Each dated row on a matching registration contributes once. One interaction can generate several rows for different participants. The latest year runs through the {edition} export.</p>
</section><script type="module" src="../../toronto/office-mix.mjs"></script>'''
