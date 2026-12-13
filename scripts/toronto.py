"""Prepare Toronto subject registrations and dated communication entries."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from public_download import download_bytes
from office_mix import office_mix

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://coolcode.ca/lobbytrail/'
SOURCE = 'https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/6a87b8bf-f4df-4762-b5dc-bf393336687b/resource/94c1fe59-7247-4b92-b213-950f71e04aff/download/lobbyactivity.zip'
CATALOG = 'https://open.toronto.ca/dataset/lobbyist-registry/'
PAGES = [('toronto-zoning-lobbying', 'Toronto zoning by-law lobbying', 'Planning and Development Application, Zoning By-law'),
         ('toronto-transit-lobbying', 'Toronto transit lobbying', 'Transit / TTC')]


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n')


def parse(payload):
    cases, details = {}, defaultdict(dict)
    codes = {}
    def code(label):
        if label not in codes:
            codes[label] = len(codes)
        return codes[label]

    empty_dates = dated = 0
    with ZipFile(BytesIO(payload)) as archive:
        names = ['lobbyactivity-active.xml', 'lobbyactivity-closed.xml']
        if set(archive.namelist()) != set(names) or sum(f.file_size for f in archive.infolist()) > 500_000_000:
            raise ValueError('Unexpected Toronto archive members or size')
        source_date = min(date(*archive.getinfo(n).date_time[:3]) for n in names)
        if source_date > datetime.now(timezone.utc).date():
            raise ValueError('Future Toronto archive date')
        for name in names:
            parsed = 0
            with archive.open(name) as data:
                for _, item in ET.iterparse(data):
                    if item.tag != 'SM':
                        continue
                    identifier = item.findtext('SMNumber', '').strip()
                    if not re.fullmatch(r'SM\d+', identifier) or identifier in cases:
                        raise ValueError('Missing or duplicate subject registration')
                    subjects = sorted(set(s.strip() for s in (item.findtext('SubjectMatter') or '').split(';') if s.strip()))
                    firms = sorted(set(f.text.strip() for f in item.findall('Firms/Firm/Name') if f.text and f.text.strip()))
                    contacts = []
                    year_counts = Counter()
                    for contact in item.findall('Communications/Communication'):
                        day = (contact.findtext('CommunicationDate') or '').strip()
                        if not day:
                            empty_dates += 1
                            continue
                        day = date.fromisoformat(day).isoformat()
                        values = [code((contact.findtext(field) or '').strip()) for field in
                                  ('CommunicationMethod', 'POH_Office', 'POH_Type', 'POH_Position')]
                        contacts.append([day, *values])
                        year_counts[day[:4]] += 1
                    contacts.sort(reverse=True)
                    dated += len(contacts)
                    details[int(identifier[2:]) % 64][identifier] = contacts
                    cases[identifier] = [identifier, item.findtext('Status'), item.findtext('Type'),
                                         [code(firm) for firm in firms], [code(s) for s in subjects],
                                         item.findtext('InitialApprovalDate') or '', dict(sorted(year_counts.items())),
                                         contacts[0][0] if contacts else '']
                    parsed += 1
                    item.clear()
            if not parsed:
                raise ValueError('Empty subject registration file')
    if len(cases) < 10000 or dated < 50000:
        raise ValueError('Incomplete Toronto registration export')
    return dict(sourceDate=source_date.isoformat(), sourceSha256=sha256(payload).hexdigest(),
                labels=list(codes), cases=sorted(cases.values(), key=lambda r:(r[7],r[0]), reverse=True),
                undated=empty_dates, count=dated), details


def refresh(file=None):
    data = file.read_bytes() if file else download_bytes(SOURCE, limit=65_000_000, timeout=180)
    capture, details = parse(data)
    capture['checked_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    dest = ROOT/'data/toronto'
    if dest.exists():
        previous = json.loads((dest/'index.json').read_text())
        if capture['sourceDate'] < previous['sourceDate']:
            raise ValueError('Toronto export predates published capture')
    with TemporaryDirectory(dir=ROOT/'data') as work:
        stage = Path(work)/'new'
        stage.mkdir()
        for bucket, rows in details.items():
            write(stage/f'{bucket}.json', rows)
        write(stage/'index.json', capture)
        old = Path(work)/'old'
        if dest.exists():
            dest.rename(old)
        try:
            stage.rename(dest)
        except OSError:
            if old.exists():
                old.rename(dest)
            raise
    print(f"{len(capture['cases']):,} subjects; {capture['count']:,} dated entries; edition {capture['sourceDate']}")


def page(path, title, description, content):
    return f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Lobby Trail</title><meta name="description" content="{escape(description)}"><link rel="canonical" href="{BASE+path}"><link rel="icon" type="image/svg+xml" href="{'../'*path.count('/')}contacts.svg"><link rel="stylesheet" href="{'../'*path.count('/')}style.css">
<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body><header><nav class="wrap mast"><a href="{BASE}">Lobby Trail</a><a href="{BASE}results/">Saved results</a></nav><div class="hero"><div class="wrap"><h1>{escape(title)}</h1><p>{escape(description)}</p></div></div></header><main class="wrap">{content}</main><footer><div class="wrap">Source: <a href="{CATALOG}">City of Toronto Lobbyist Registry</a> · <a href="https://open.toronto.ca/open-data-license/">Open Government Licence – Toronto</a> · <a href="https://coolcode.ca/field-notes/provincial-records-without-false-equivalence/">Comparing public records across jurisdictions</a></div></footer></body></html>'''


def publish(dist=None):
    from shutil import copytree
    dist = dist or ROOT/'dist'
    data = ROOT/'data/toronto'
    index = json.loads((data/'index.json').read_text())
    cases, labels = index['cases'], index['labels']
    copytree(data, dist/'toronto/data', dirs_exist_ok=True)
    year = int(index['sourceDate'][:4]) - 1
    years = [str(year-1),str(year)]
    result_links = []
    for slug, title, subject in PAGES:
        selected = [r for r in cases if labels.index(subject) in r[4]]
        annual = Counter()
        named = {yr: set() for yr in years}
        for row in selected:
            annual.update(row[6])
            for yr in years:
                if row[6].get(yr):
                    named[yr].update(labels[k].casefold() for k in row[3])
        a,b = (named[yr] for yr in years)
        report = (f'<p>{len(selected):,} registrations name {escape(subject)}. Together they contain '
                  f'{sum(annual.values()):,} dated communication entries in the export issued {index["sourceDate"]}.</p>')
        compare = (f'<p>Across {years[0]} and {years[1]}, {len(a.intersection(b)):,} named firms appear in both years, '
                   f'{len(b-a):,} only in {years[1]} and {len(a-b):,} only in {years[0]}. Firm names are matched without case distinctions. '
                   'A first appearance in the later period can include a firm active before the earlier period.</p>')
        rows = ''.join(f'<tr><th scope="row">{escape(y)}</th><td>{annual[y]:,}</td></tr>' for y in sorted(annual,reverse=True))
        query = urlencode({'subject':subject})
        path = 'results/'+slug+'/'
        chart = office_mix(data, selected, labels, index['sourceDate'], title, subject)
        html = chart+report+f'<p><a href="../../toronto/?{query}">Search these registrations and communication timelines</a></p>'+compare+f'<table><thead><tr><th>Communication year</th><th>Dated entries</th></tr></thead><tbody>{rows}</tbody></table><p>One interaction can produce more than one row for offices or participants. Each subject can appear on multiple registrations. Counts describe filed entries and do not establish policy outcomes.</p>'
        target = dist/path;target.mkdir(parents=True,exist_ok=True)
        (target/'index.html').write_text(page(path,title,f'Explore office roles in {title.lower()} filings, compare annual counts and shares, and open dated subject registrations.',html))
        result_links.append(f'<li><a href="{BASE+path}">{title}</a></li>')
    links = '<ul>'+''.join(result_links)+'</ul>'
    (dist/'results/index.html').write_text(page('results/','Toronto lobbying results','Explore dated city filings by subject.',links))
    path = 'toronto/'
    body = (ROOT/'web/toronto/search.html').read_text().replace('<!-- results -->',links)
    body = body.replace('<!-- coverage -->',f"{len(cases):,} registrations · {index['count']:,} dated entries · Export {index['sourceDate']} · Source checked {index['checked_at'][:10]}")
    (dist/'toronto/index.html').write_text(page(path,'Toronto lobbying activity','Look up a registered firm or subject and read the dates, offices and methods recorded for each communication.',body))
    (dist/'toronto/search.html').unlink(missing_ok=True)
    paths = ['',path,'us/','fara/','results/']+['results/'+slug+'/' for slug,*_ in PAGES]
    xml = ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in paths:
        ET.SubElement(ET.SubElement(xml,'url'),'loc').text=BASE+path
    ET.ElementTree(xml).write(dist/'sitemap.xml',encoding='utf-8',xml_declaration=True)
    # Assemble the other registry and shared tabs in the same static build as the sitemap.
    from us_view import publish as publish_us
    publish_us(dist)
    write(dist/'toronto/status.json', {k:index[k] for k in ('sourceDate','count','checked_at')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',type=Path)
    parser.add_argument('--publish',action='store_true')
    args = parser.parse_args()
    if args.publish:
        publish()
    else:
        refresh(args.input)
