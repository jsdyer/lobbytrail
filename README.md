# Lobby Trail

<!-- coolcode:guide -->
Start with the federal Canadian registry or choose Toronto, U.S. filings or U.S. foreign representation. The foreign representation view compares two locations by registration or termination date. Select a period to inspect the matching records and open a DOJ exhibit where available. In the U.S. view, select a quarter to compare report counts or the share declaring no activity with a prior quarter or year. In Toronto, search registered firms, compare firm activity in adjacent years and open a subject’s communication timeline. On the transit and zoning pages, select a year in the office-role chart to follow a role count back to dated registry entries. In the federal registry, select an organization, narrow its communication reports by year, institution or subject, and export the matching reports. Select chart bars to apply or remove filters. Copy link keeps your filters and report page. Each federal report counts once even when several subjects are named. Subject filters skip reports without a subject link. Check the monthly coverage CSV and open the original filing for missing subjects. This Canadian index excludes consultant registrations.
<!-- /coolcode:guide -->

[Open Lobby Trail](https://coolcode.ca/lobbytrail/) to explore Canadian federal lobbying communication reports from corporation and organization in-house registrations. Search registry names and aliases, select an organization, and filter its reports by year, federally named institution or recorded subject. Inspect the evidence in the federal registry and export selected reports as CSV.

The [Office of the Commissioner of Lobbying](https://lobbycanada.gc.ca/en/open-data/) publishes a joined report archive. This build uses the primary report ID, registry organization ID, communication date, institution labels and controlled subject terms. It excludes superseded IDs where an amendment records a predecessor. Each report counts once even when it names multiple institutions or subjects. The site omits consultant registrations, personal names, position details, and free-text comments. A named institution or subject is an attribute of a filed report.

The [registry changed how filers link subjects to details in October 2024](https://lobbycanada.gc.ca/en/reports-and-publications/annual-report-2024-25/). Lobby Trail matches controlled terms from `Communication_SubjectMattersExport.csv` by `COMLOG_ID`. The [coverage CSV](https://coolcode.ca/lobbytrail/subject-coverage.csv) counts in-house reports with and without a match by communication month. It is recalculated on every build. In report exports, `subject_status=unavailable` means no term was linked in this index. Check the original report before drawing conclusions about what the filer disclosed.

Run `python3 scripts/build.py` and serve `dist/` over HTTP. Pass `--input /path/to/communications.zip` to rebuild from a saved official download. Pass `--seed` to use the bundled snapshot explicitly. Python's standard library is sufficient. The organization directory loads once; the browser fetches just the compact report shard for a selected organization.

The landing page shows the acquisition method and UTC check time when the receipt matches the displayed edition, check time and counts. Follow the separate federal workflow link to check hosted attempts. A Pages build can publish an independently verified copy while the hosted download remains blocked.

## Publish a file downloaded in your browser

Download the [official communication reports ZIP](https://lobbycanada.gc.ca/media/mqbbmaqk/communications_ocl_cal.zip)
through your browser and keep it zipped. Copy it to the computer holding your Git
checkout, for example `/root/coolcode-imports/communications_ocl_cal.zip` on Linux.
Record when you actually downloaded it, including the timezone. The import works
offline and never attempts the blocked source URL.

From an up-to-date checkout, run the following commands one at a time and stop if
any fails. **Replace the example download time with the real one.**

```sh
git pull --ff-only
python3 scripts/import_snapshot.py /root/coolcode-imports/communications_ocl_cal.zip --retrieved-at '2026-11-24T06:00:00-07:00'
python3 -m unittest discover -s tests
python3 scripts/build.py --seed
git diff -- data/seed/manifest.json
git status --short
git add -A data/seed
git commit -m 'Import verified browser-downloaded lobbying data'
git push origin main
```

On Windows with Git and Python installed, the same commands work from the checkout:
use `py` instead of `python3` and a quoted Windows path for the ZIP. Use your existing
GitHub login for the push. Do not upload the raw ZIP or the generated `dist/` directory
to the repository. The new compact archive, its manifest and the deletion of the
previous compact archive must be committed together.

The importer runs the existing report parser and completeness checks, validates the
saved snapshot, and rejects an older export, a download older than the last verified
check, an invalid date or a future date. A failed import leaves the committed snapshot
untouched. Source export and acquisition timestamps remain separate. A newly downloaded
but unchanged export is still a real new acquisition; it can be saved with its real time.

The existing Pages workflow tests and publishes this data-only push without downloading
the source again. Verify the [Pages run](https://github.com/jsdyer/lobbytrail/actions/workflows/pages.yml)
and the live [index metadata](https://coolcode.ca/lobbytrail/index.json). The
[acquisition receipt](https://coolcode.ca/lobbytrail/source-receipt.json) identifies
the acquisition method, official URL, actual check time, export edition, original
ZIP byte length and SHA-256, compact seed SHA-256, report count and organization
count. Both a direct `--refresh-seed` and a validated local file import save this
evidence in the same `data/seed/manifest.json` as the archive reference.
On a Git checkout, a published `manifestCommit` pins the exact committed manifest
that readers can inspect. An uncommitted or offline copy omits that optional field.
An offline rebuild validates the receipt against the compact archive and publishes
it with its original date. A hosted HTTP 403 is still recorded as a failed hosted
download. The federal open-data catalogue points to the same ZIP. The registry's
reporting-period CSV contains counts by registrant and cannot reproduce individual
report dates, institutions, subjects and amendments.
`build.py --input` remains a local preview command; **use `import_snapshot.py` to save
the data for publication**. A manual publication does not prove the online collector
has recovered, so the watchdog may continue its six-hour recovery attempts.

See the [shared manual-import guide](https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/manual-data-import.md)
for Census Lens and the procedure for other tools.

Every Tuesday GitHub Actions requests the official export and checks its schema and organization totals before saving a new snapshot on main. A blocked download, invalid archive or older source edition fails the refresh job and leaves the published data in place. Actions also supports a manual refresh. Pushes build and publish from the verified data already in the repository, so a code update works offline. The site reports the source export date, actual UTC retrieval date and communication date range separately.

The default local build tries the official download, and uses the last verified snapshot if the source is unavailable. `python3 scripts/build.py --refresh-seed` requires a successful online acquisition and updates `data/seed/` on a changed export. It can also be run from a machine with ordinary public access when the Registry denies a hosted runner's request. Commit the resulting manifest and its data archive together. Its SHA-256 is checked before the offline build copies its index and 64 filtered shards. Run `python3 -m unittest discover -s tests` to check the acquisition and validation paths.


Contains information licensed under the [Open Data Licence Agreement — Office of the Commissioner of Lobbying](https://lobbycanada.gc.ca/en/open-data/open-data-licence-agreement/). CoolCode is independent and unaffiliated with the Government of Canada.

<!-- schedule-reliability -->
## Schedule reliability

Public GitHub repositories can have scheduled workflows disabled after 60 days of inactivity. A separate weekly [schedule guard](.github/workflows/schedule-guard.yml) calls GitHub's enable-workflow API for an explicit list of refresh workflows and itself. It can restore workflows disabled for inactivity, preserves manually disabled workflows, and runs independently of collection failures.

This is an interim mitigation, not a scheduling guarantee: GitHub does not document active-workflow renewal as a permanent exemption, and scheduled runs can be delayed or dropped. The independent scheduler on our Linux server triggers overdue refreshes and checks published freshness; its code and current target list live in [the hub repository](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog). The guard does not collect data, create dummy commits, or change source/check timestamps; successful collection and published data freshness still need monitoring.
<!-- /schedule-reliability -->

## Published freshness

`index.json.checkedAt` records the last successful online validation, even when the source ZIP is unchanged. The seed manifest preserves this check time without rewriting the data archive. Offline/fallback builds reuse that time (or the original `retrievedAt` for older seeds); they never stamp old data as newly checked.

Source requests are bounded by time and size. If the primary HTTPS client has a transport error or a 403/429/server response, the collector tries the same public URL with curl (installed on GitHub runners; optional locally). TLS verification remains enabled. A successful download and the existing data validation must both pass before a successful check is recorded. If both fail, the previous publication keeps its original dates.

On November 30, 2026, both download clients received HTTP 403 from the federal source on the GitHub runner. The same official November 30 archive downloaded successfully from a separate network. It supplied 270,745 in-house reports for 2,343 organizations. The federal status file retains the retrieval timestamp of that verified capture. The daily Toronto collector uses a separate source and workflow.


## Toronto municipal registry

The [City of Toronto Lobbyist Registry export](https://open.toronto.ca/dataset/lobbyist-registry/) includes active and closed subject-matter registrations. This separate view identifies registered firms, subjects, communication dates, methods and public office roles. It excludes registrant and office-holder names, contact details, particulars and beneficiary lists. Dated XML rows are counted individually, including multiple offices or participants in one interaction. Blank dates do not enter the timeline. A firm appearing in one of two years can have earlier activity or a spelling change. Toronto and federal reporting units differ.

The [Toronto transit office-role chart](https://coolcode.ca/lobbytrail/results/toronto-transit-lobbying/#office-mix) and [zoning chart](https://coolcode.ca/lobbytrail/results/toronto-zoning-lobbying/#office-mix) group dated entries by communication year and the reported public office holder type. Switch between counts and within-year shares. A year’s role table includes one reproducible example per role, selected by latest entry date and then registration ID. Follow it to read matching rows or expand to the full registration. The subject is attached to the registration, so these counts refer to rows on registrations that name the subject. Role tables and counts are rendered from the local shards during the normal Pages build and remain readable without JavaScript.

Run `python3 scripts/toronto.py` to fetch the daily municipal export, or pass `--input /path/to/lobbyactivity.zip`. The standard `python3 scripts/build.py --seed` build includes city search, dated static results and the child sitemap in `dist/`. The Toronto workflow refreshes daily and triggers Pages after a successful capture. The collector requires no key and rejects stale or incomplete exports. The saved results include the data even without JavaScript. Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/).


## U.S. quarterly filings

[Compare quarters](https://coolcode.ca/lobbytrail/us/) under the U.S. Lobbying Disclosure Act. Select a measure and quarter to compare with the previous quarter, the same period a year earlier or the same quarter in 2020. Copy a link to the selection or check the underlying count on LDA.gov. The table, [CSV](https://coolcode.ca/lobbytrail/us/quarterly.csv) and [JSON](https://coolcode.ca/lobbytrail/us/quarterly.json) work without JavaScript.

The daily refresh at 13:47 UTC has a separate U.S. job using the GitHub Actions secret `LDA_API_KEY`. Run just that job with `gh workflow run toronto.yml -f us_only=true`. It reads the [filings API](https://lda.gov/api/v1/filings/) for each filing year and quarter from 2020, leaving the full month after quarter end for reporting. The request uses the smallest page size. We check that the returned record matches the filters, then discard it. Only validated aggregate counts, their source, UTC retrieval date and the notice below go into `data/us/quarterly.json`. An incomplete response leaves the last verified snapshot intact.

The share equals no-activity reports (Q1Y–Q4Y) divided by the sum of those and standard quarterly reports (Q1–Q4). Standard amendments (1A–4A) are counted separately. Terminations and other filing types are outside this series. The numbers count filings by the period they cover. They cannot measure meetings, spending or influence. The Canadian registries use different units and definitions.

The [LDA terms](https://lda.gov/api/tos/) apply. Each snapshot includes the retrieval date and this notice.

> Senate Office of Public Records cannot vouch for the data or analyses derived from these data after the data have been retrieved from LDA.gov.

## U.S. foreign representation

[Compare Canada and Mexico](https://coolcode.ca/lobbytrail/fara/#a=CANADA&b=MEXICO&from=2016&to=2025&event=start) or [trace Alberta across the archive](https://coolcode.ca/lobbytrail/fara/#a=CANADA&b=&from=1942&to=2026&event=start&q=Alberta). The December 12, 2026 edition contains 61 Canada rows and 32 Mexico rows with a principal registration date in 2016–2025. The comparison starts with the ten full calendar years preceding the file year. Select a bar for its records and zoom into grouped years. Change the range, location or date field, look up a word in either party’s name, or follow a registration number across every location. Choosing **All years** includes the latest partial year. The CSV gives matching annual counts across the chosen range, independent of the selected bar.

The U.S. Department of Justice [FARA bulk repository](https://efile.fara.gov/ords/fara/fara_ws/r/api/bulkdata) provides the [foreign principal records](https://efile.fara.gov/bulk/zip/FARA_All_ForeignPrincipals.xml.zip) and [document metadata](https://efile.fara.gov/bulk/zip/FARA_All_RegistrantDocs.xml.zip). These public ZIPs need no key. The December 12 files contain 17,811 principal rows including 821 with the Canada label. We preserve repeated source rows and historical location labels without country recoding. The dates come from FP_registration_date and FP_termination_date. An earlier termination can appear beside a later registration. The chart counts each date separately without inferring activity, duration, influence, compliance or an absence of representation. Records from this U.S. regime do not share counting rules with LDA reports or Canadian communications.

We show only reported party labels, the public registration number, location, dates and an optional DOJ PDF link. Labels can include names of individuals. Addresses, contact fields, short forms and document contents stay out of the index. Exhibit AB links require a unique principal row and single matching URL in the document list for the same registration number, principal name, location and registration date equal to the stamped date. The collector checks the URL host, type, number and date. This matched 4,780 rows in that edition. Other rows still link to the [DOJ document index by number](https://efile.fara.gov/api/v1/RegDocs/json/7540). Check later filings for changes. Searches are local. Shared links contain the search in their fragment. Only following an official link opens a DOJ request.

### Refresh and verify

The [FARA workflow](https://github.com/jsdyer/lobbytrail/actions/workflows/fara.yml) checks daily at 14:17 UTC. It publishes only validated, same-day source editions to the repository. Regressions and incomplete releases leave the last verified snapshot in place. The existing Pages workflow builds from that snapshot after success. The dates and ZIP hashes are in [records.json](https://coolcode.ca/lobbytrail/fara/records.json). Older captures remain in Git history. Rebuild with Python’s standard library.

```sh
python3 scripts/fara.py
python3 -m unittest discover -s tests
node --test tests/*.test.mjs
python3 scripts/build.py --seed
```

For offline reproduction, use `python3 scripts/fara.py --folder PATH` with the two original, unmodified XML ZIP files named as linked above. To add a different comparison, choose locations and dates from the loaded menu and copy the resulting link. Add regression cases in `tests/fara.test.mjs` and `tests/test_fara.py` when extending the schema or matching rules.
