"""Read only the totals for selected U.S. Lobbying Disclosure Act filing types."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
from threading import Lock
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/us/quarterly.json"
ENDPOINT = "https://lda.gov/api/v1/filings/"
NOTICE = ("Senate Office of Public Records cannot vouch for the data or analyses "
          "derived from these data after the data have been retrieved from LDA.gov.")
CODES = {"reports": "Q{}", "noActivity": "Q{}Y", "amendments": "{}A"}
PERIODS = ("first_quarter", "second_quarter", "third_quarter", "fourth_quarter")
START = 2020


def periods(as_of):
    """Hold back the entire filing month following a quarter."""
    for year in range(START, as_of.year + 1):
        for quarter in range(1, 5):
            if as_of >= date(year + (quarter == 4), quarter * 3 % 12 + 2, 1):
                yield year, quarter


def url(year, code):
    return ENDPOINT + "?" + urlencode({"filing_year": year, "filing_type": code, "page_size": 1})


def count_of(data, year, quarter, code):
    """Use the one result only to reject ignored filters. Discard all its fields."""
    if (not isinstance(data, dict) or type(data.get("count")) is not int or data["count"] < 1
            or not isinstance(data.get("results"), list) or len(data["results"]) != 1):
        raise ValueError("Missing count or unexpected LDA response")
    item = data["results"][0]
    if (not isinstance(item, dict) or item.get("filing_type") != code
            or item.get("filing_year") != year or item.get("filing_period") != PERIODS[quarter - 1]):
        raise ValueError("LDA returned a different filing type, year or quarter")
    return data["count"]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Reader:
    """A shared start-time limit across workers keeps below 120 registered requests/min."""
    def __init__(self, token):
        if not token or not token.isascii() or not token.isalnum():
            raise ValueError("LDA_API_KEY must hold the API key alone")
        self.token = token
        self.lock = Lock()
        self.next_call = 0.0

    def __call__(self, params):
        year, quarter, field = params
        code = CODES[field].format(quarter)
        request = Request(url(year, code), headers={
            "Authorization": "Token " + self.token, "Accept": "application/json",
            "User-Agent": "CoolCode-LobbyTrail/1.0 (+https://coolcode.ca/lobbytrail/us/)"
        })
        client = build_opener(NoRedirect)
        for attempt in range(3):
            with self.lock:
                time.sleep(max(0, self.next_call - time.monotonic()))
                self.next_call = time.monotonic() + 0.7
            try:
                with client.open(request, timeout=35) as response:
                    if response.status != 200 or response.headers.get_content_type() != "application/json":
                        raise ValueError("Unexpected response from LDA.gov")
                    return count_of(json.loads(response.read(2_000_000)), year, quarter, code)
            except HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise ValueError(f"LDA HTTP {exc.code} for {year} {code}") from None
                if exc.code == 429:
                    seconds = exc.headers.get("Retry-After", "65")
                    if not seconds.isdecimal() or int(seconds) > 150:
                        raise ValueError("LDA requested a longer pause") from None
                    with self.lock:
                        self.next_call = max(self.next_call, time.monotonic() + int(seconds) + 1)
            except (URLError, TimeoutError, OSError):
                if attempt == 2:
                    raise ValueError(f"LDA connection failed for {year} {code}") from None
            time.sleep(3 * (attempt + 1))


def validate(snapshot):
    if (set(snapshot) != {"checked", "notice", "quarters", "source"} or snapshot["notice"] != NOTICE
            or snapshot["source"] != ENDPOINT):
        raise ValueError("Invalid LDA header")
    stamp = datetime.fromisoformat(snapshot["checked"].replace("Z", "+00:00"))
    rows = snapshot["quarters"]
    if not stamp.tzinfo or not rows or [(row["year"], row["quarter"]) for row in rows] != list(periods(stamp.date())):
        raise ValueError("Incorrect LDA date coverage")
    for row in rows:
        if (set(row) != {"year", "quarter", *CODES}
                or any(type(n) is not int or n < 1 for n in row.values())):
            raise ValueError("Invalid counts or extraneous fields in LDA output")


def collect(read, stamp, path=OUTPUT):
    series = list(periods(stamp.date()))
    tasks = [(year, q, name) for year, q in series for name in CODES]
    # Check access before scheduling the other requests. Do not silently fall back to unkeyed data.
    totals = {tasks[0]: read(tasks[0])}
    with ThreadPoolExecutor(max_workers=3) as pool:
        totals.update(zip(tasks[1:], pool.map(read, tasks[1:])))
    rows = [{"year": year, "quarter": q, **{field: totals[year, q, field] for field in CODES}}
            for year, q in series]
    snapshot = {"source": ENDPOINT, "notice": NOTICE, "checked": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "quarters": rows}
    validate(snapshot)
    if path.is_file() and json.loads(path.read_text())["checked"] > snapshot["checked"]:
        raise ValueError("Refusing to replace a newer LDA snapshot")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(snapshot, indent=2) + "\n")
    temp.replace(path)
    print(f"LDA.gov returned {len(tasks)} validated counts for {len(rows)} quarters through "
          f"{rows[-1]['year']} Q{rows[-1]['quarter']}.")


if __name__ == "__main__":
    collect(Reader(os.environ.get("LDA_API_KEY", "").strip()), datetime.now(timezone.utc))
