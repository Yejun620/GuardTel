# Complete research results report

Open [the research demonstrator](mini_demo.html) for a guided walkthrough,
invented Answer/Decline examples, stored comparisons with aggregate filters, and
interactive point-selection geometry. It works offline as a single HTML file.
The local launcher additionally connects the existing frozen CPU model API for
genuine inference on 360 approved development questions:

```sh
python3 -B scripts/start_research_demo.py
```

On macOS, you can also double-click **Start GuardTel Demo.command** in the repo
folder. It starts or reuses a persistent local instance and opens the browser.

Open the printed localhost address and click **Start the 3-minute walkthrough**.
**Present** hides the sidebar and adds a compact view selector. Live inference,
historical results and invented arithmetic are explicitly distinguished. No
oracle, raw record, new noise or final scoring is part of the demo. The live API
is the earlier consensus policy, not the later research findings promoted into
serving. See the [launch and presentation guide](DEMO_RUNBOOK.md) for the verified
local runtime, dependency requirements, limitations and troubleshooting.

For the mid-point checkup, open [the five-slide HTML presentation](midpoint_checkup.html):
three findings with charts, exact comparison tables and speaker notes. Use arrow
keys or the buttons to navigate. “Show all” displays a continuous version;
“Print / PDF” prints all five slides. It works offline. Rebuild from committed
public aggregates with `python3 -B docs/report/build_midpoint.py`.

For readers new to the project, open the separate
[plain-language executive summary](executive_summary.html). It explains the
problem, the main findings, what they establish and what remains unproven.

Open [results_overview.html](results_overview.html) in a browser. The single HTML
file contains every chart and its data, works offline, and needs no server or
external JavaScript library. Comparison selectors, aggregate filters and the
searchable evidence ledger help navigate 39 records: 28 GuardTel topics, five
earlier retention studies and six foundation records. Online evidence links point
to immutable GitHub commits. GitHub's file view displays source; download/open the
HTML file to view the report.

The report separates real-archive evaluations, invented-data diagnostics,
engineering audits and prospective designs. It preserves negative results,
different denominators, storage scopes and outstanding privacy limitations.
No new scientific experiment or final evaluation was executed to build it.

## Files

- `results_overview.html`: standalone reader-facing report.
- `executive_summary.html`: standalone plain-language summary for a new reader.
- `midpoint_checkup.html`: presentation of three findings, with notes and navigation.
- `mini_demo.html`: standalone demonstrator with optional live development API.
- `demo_template.html.in`, `demo_app.js`, `build_demo.py`: editable demo sources and
  standard-library build from committed public aggregates.
- `DEMO_RUNBOOK.md`: live launch, presentation script and scientific boundaries.
- `build_midpoint.py`: standard-library builder for that presentation.
- `page_template.html`: compatibility link that opens the completed report.
- `page_template.html.in`: build input containing layout and browser interactions;
  placeholder tokens are replaced by the builder.
- `build_report.py`: curated results, committed-source readers and SVG charts.
- `results_catalogue.json`: report records and stored comparison counters.
- `source_manifest.json`: immutable source snapshots, source hashes and HTML hash.

## Rebuild

Use Python with Matplotlib installed, from the repository root:

```sh
python3 -B docs/report/build_report.py
```

The builder reads public committed blobs at
`2efdbd681717e1a4417780bef1baeea20c1c60d8` (GuardTel) and
`ef8f4fbfec48096edc250f5edc163f6aed2afc7e` (earlier retention). Both commits must
exist locally; no branch checkout or network request is needed. It never opens
source records, private run state, samplers or evaluation controllers. Generated
SVG text uses local browser fonts, so rendering can vary slightly across systems.

## Report checks

The interactive comparison and ledger controls were checked in a browser. Static
checks cover chart-counter consistency, unique record IDs, source hashes, inline
JavaScript syntax and the absence of external page resources. Frozen scientific
source and evaluation artifacts remain unchanged.
