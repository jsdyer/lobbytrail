"""Build a dated, minimal index of Foreign Agents Registration Act disclosures."""
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import argparse
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'data/us/fara.json'
FILES = {
    'ForeignPrincipals': 'https://efile.fara.gov/bulk/zip/FARA_All_ForeignPrincipals.xml.zip',
    'RegistrantDocs': 'https://efile.fara.gov/bulk/zip/FARA_All_RegistrantDocs.xml.zip',
}
DOCS = 'https://efile.fara.gov/docs/'


def archive(name, folder):
    source = FILES[name]
    filename = source.rsplit('/', 1)[1]
    if folder:
        raw = (folder / filename).read_bytes()
    else:
        req = Request(source, headers={'User-Agent': 'CoolCode Lobby Trail (+https://coolcode.ca/lobbytrail/fara/)'})
        with urlopen(req, timeout=90) as response:
            if response.geturl() != source:
                raise ValueError('Unexpected FARA redirect')
            raw = response.read(10_000_001)
    if len(raw) > 10_000_000:
        raise ValueError('Oversized download')
    with ZipFile(BytesIO(raw)) as z:
        if z.namelist() != [filename[:-4]]:
            raise ValueError('Unexpected FARA archive')
        entry = z.infolist()[0]
        if entry.file_size > 100_000_000:
            raise ValueError('Oversized XML')
        xml = z.read(entry)
        if b'<!' in xml:
            raise ValueError('Unexpected declaration')
    return dict(source=source, edition=date(*entry.date_time[:3]).isoformat(), sha256=sha256(raw).hexdigest()), xml


def stream(xml):
    # The publisher uses Windows ANSI. Its XML preserves field boundaries even
    # where a party label contains an unescaped quotation mark in the CSV.
    with TextIOWrapper(BytesIO(xml), encoding='cp1252') as file:
        for _, row in ET.iterparse(file):
            if row.tag == 'ROW':
                yield {field.tag: ' '.join((field.text or '').split()) for field in row}
                row.clear()


def iso(value):
    return datetime.strptime(value, '%m/%d/%Y').date().isoformat() if value else ''


def matching(records, documents):
    # Preserve source rows. Ambiguous or missing document joins remain unlinked.
    index = defaultdict(set)
    for doc in documents:
        if doc.get('DOCUMENT_TYPE') != 'Exhibit AB':
            continue
        key = tuple(doc.get(k, '') for k in ('REGISTRATION_NUMBER', 'FOREIGN_PRINCIPAL_COUNTRY',
                                             'FOREIGN_PRINCIPAL_NAME', 'CDATE_STAMPED'))
        index[key].add(doc.get('URL', ''))
    rows = []
    for r in records:
        code, place, principal, start, filer = (r[k] for k in ('Registration_number',
            'Country_location_represented', 'Foreign_principal', 'FP_registration_date', 'Registrant_name'))
        rows.append([place, iso(start), iso(r.get('FP_termination_date')), code, principal, filer, ''])
    counts = Counter((a[3], a[0], a[4], a[1]) for a in rows)
    for row in rows:
        place, start, _, code, principal, _, _ = row
        key = (code, place, principal, start)
        urls = index.get((*key[:3], date.fromisoformat(start).strftime('%m/%d/%Y')), set())
        if counts[key] == 1 and len(urls) == 1:
            url = next(iter(urls))
            if url.startswith(DOCS) and valid_file(url[len(DOCS):], code, start):
                row[6] = url[len(DOCS):]
    return sorted(rows)


def valid_file(name, code, day):
    return bool(re.fullmatch(re.escape(code + '-Exhibit-AB-' + day.replace('-', '')) + r'-[A-Za-z0-9]+\.pdf', name))


def validate(data, previous=None):
    rows = data['rows']
    files = data['files']
    today = datetime.now(timezone.utc).date().isoformat()
    if len(files) != 2 or [f['source'] for f in files] != list(FILES.values()):
        raise ValueError('Missing source receipt')
    for f in files:
        if not re.fullmatch('[0-9a-f]{64}', f['sha256']) or date.fromisoformat(f['edition']).isoformat() > today:
            raise ValueError('Invalid source receipt')
    if files[0]['edition'] != files[1]['edition']:
        raise ValueError('The two DOJ releases are from different days. Retry after publication.')
    if data['count'] != len(rows) or len(rows) < 17000 or len({a[0] for a in rows}) < 250:
        raise ValueError('Incomplete principal history')
    if sum(a[0]=='CANADA' for a in rows) < 800 or sum(bool(a[6]) for a in rows) < 4000:
        raise ValueError('Incomplete Canada or exhibit coverage')
    if min(a[1] for a in rows)[:4] != '1942' or max(a[1] for a in rows) > files[0]['edition']:
        raise ValueError('Unexpected registration dates')
    for place, start, end, code, principal, filer, doc in rows:
        if not re.fullmatch('[0-9]{1,7}', code) or not all(0 < len(s) <= 350 for s in (place, principal, filer)):
            raise ValueError('Unexpected identity field')
        if any(re.search(r'@|https?://|\d{9}', s, re.I) for s in (principal, filer)):
            raise ValueError('Review possible contact information')
        date.fromisoformat(start)
        if end:
            date.fromisoformat(end)
        if doc and not valid_file(doc, code, start):
            raise ValueError('Unexpected document reference')
    if previous and (files[0]['edition'] < previous['files'][0]['edition']
                     or len(rows) < previous['count'] * .99
                     or max(a[1] for a in rows) < max(a[1] for a in previous['rows'])):
        raise ValueError('Regressive FARA snapshot requires review')


def refresh(folder=None):
    principals, records = archive('ForeignPrincipals', folder)
    exhibits, documents = archive('RegistrantDocs', folder)
    rows = matching(stream(records), stream(documents))
    data = dict(files=[principals, exhibits], count=len(rows), rows=rows)
    validate(data, json.loads(OUTPUT.read_text()) if OUTPUT.exists() else None)
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    # One stable line per record keeps release diffs inspectable.
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text(dump(dict(files=data['files'], count=len(rows)))[:-1] +
                    ',"rows":[\n' + ',\n'.join(map(dump, rows)) + '\n]}\n', encoding='utf-8')
    temp.replace(OUTPUT)
    print(principals['edition'], len(rows), 'principal records,', sum(bool(r[6]) for r in rows), 'matched exhibits')


def publish(dist):
    data = json.loads(OUTPUT.read_text(encoding='utf-8'))
    validate(data)
    target = dist / 'fara'
    (target / 'records.json').write_bytes(OUTPUT.read_bytes())
    page = target / 'index.html'
    scope = (f"{data['count']:,} records since 1942 · {len({r[0] for r in data['rows']})} country and location labels"
             f" · DOJ files dated {data['files'][0]['edition']}")
    page.write_text(page.read_text().replace('{{FARA_SCOPE}}', scope))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--folder', type=Path, help='Replay the two original XML ZIPs')
    refresh(parser.parse_args().folder)
