# Municipal Ballot

[Compare the 2026 Langley elections](https://coolcode.ca/municipalballot/?area=BC%3ALangley&year=2026). Read the mayor, council and school trustee results side by side. Choose one municipality to follow it back through earlier elections. Each chart scales votes to the largest count in that race. Several votes per ballot are possible in a multi-seat race.

<!-- coolcode:guide -->
Try **Langley Township** and **Langley City** side by side. Compare their 2026 mayors, select 2022 or open the Township’s 2025 council by-election. The year menu shows the elections saved for the area. Monthly checks follow the national research archive. Separately reviewed local results can cover newer elections. Each card links to its source.
<!-- /coolcode:guide -->

## Scope and attribution

The [Canadian Municipal Elections Database](https://doi.org/10.5683/SP2/4MZJPQ) supplies the historical races under CC0 1.0. See web/config.json for the research team credits. Edition 6.0 covers selected races during 1867–2022. Gaps, inconsistent office labels, encoding errors and missing vote counts can occur in the source. Check original election returns for official outcomes. The source check time is distinct from the election year.

The [Township](https://www.tol.ca/the-township/elections/2026-elections/2026-election-results) and [City](https://www.langleycity.ca/2026Results) published separate 2026 results. The [2025 Township by-election](https://www.tol.ca/the-township/elections/2025-council-by-election/results) filled one council seat. These local additions in sources/municipal.json transcribe candidate facts from official returns, with separate review dates and municipal links. Ballots cast and turnout describe the whole election. A mayoral vote total can be smaller. The City opinion vote is outside this candidate directory.

Some 2022 national race identifiers combine municipalities. The importer separates the reviewed Langley, North Vancouver and Hamilton jurisdictions using census subdivision codes. Existing area URLs remain valid. Other historical records retain the source’s provincial race grouping. Structured charts are available for reviewed jurisdictions. Selecting a place fetches its saved file. Filtering stays in the browser. Opening a share link requests its URL, including filters, from CoolCode.

## Expand or customize

1. Edit web/config.json for presets and static examples. Each example gives a slug, title, area code and query. Choose phrases unique to the intended race. Build again to publish example pages and the project sitemap.
2. For additional municipal returns, register the census code, province, existing archive area and distinct jurisdiction label in sources/places.json. Add an election in sources/municipal.json with the official URL, UTC review date, year and races. Each candidate tuple gives name, votes, elected flag and optional affiliation text. Extend the source description and browser hint for new places. Run the refresh and inspect both jurisdiction filters. Local supplements require review when municipalities publish corrections or later elections.
3. Run `python scripts/refresh.py` to resolve the current public DOI edition and rebuild web/data. For an offline replay pass both `--file elec.tab` and `--metadata dataset.json` from the same edition. A replay cannot advance the online check date. web/data/status.json records the file ID, archive checksum and separate latest election years.
4. Check the changes. Run `node --test tests/*.test.mjs`, `python -m unittest discover -s tests -v`, `python scripts/build.py` and `python tests/browser_smoke.py` with Playwright Chromium installed. Preview dist locally, commit reviewed changes and push main for GitHub Pages.

The monthly workflow runs on the eighth at 11:37 UTC and also accepts manual dispatch. It discovers new national editions, validates the schema, licence, coverage and reviewed jurisdictions, and preserves the local supplements. If a national release overlaps a local race, matching final name words, vote counts and outcomes retain the municipal version once. Different totals or unfamiliar overlapping offices stop publication for review. Changed source formats, lost places and shrinking archives also require investigation. Inspect the publisher release and update mappings or validation with tests before rerunning. A separate guard protects the schedule against inactivity. The main catalogue registers the workflow and independent freshness probe. No keys or server-side visitor searches are required.
