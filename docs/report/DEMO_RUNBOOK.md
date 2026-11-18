# Research demo: presentation guide

Open `mini_demo.html` for the offline explanation, or use the local launcher for
actual inference from the existing frozen development API. The same page handles
both modes. No new model training, thresholds, source records, oracle calls or
final scoring are involved.

## Launch with live inference

On macOS, double-click **Start GuardTel Demo.command** in the repository folder.
It detects an existing compatible runtime, starts a detached server with logs,
and opens the browser. Closing its terminal window does not stop the demo.

The equivalent restartable command is:

```sh
python3 -B scripts/start_research_demo.py
```

It reuses a matching running instance. Use `--no-open` to avoid opening a browser,
`--restart` to restart, and `--stop` to stop the owned instance and its API.
State and logs stay ignored under `runs/demo_app/`. A missing compatible runtime
is explicitly shown as offline mode; dependencies are never installed automatically.

For a foreground server managed by your own terminal, use:

Use a compatible CPU inference Python and the existing, ignored verified bundle:

```sh
python3 -B scripts/serve_research_demo.py --runtime /path/to/inference/python
```

On the current machine, the runtime verified for this demo is:

```sh
python3 -B scripts/serve_research_demo.py \
  --runtime /tmp/guardtel-generator-challenge-conda-v1/bin/python
```

Open **http://127.0.0.1:8870/**. The launcher starts its own frozen consensus API
as a separate child process and stops it when the launcher exits with Ctrl-C.
The parent uses Python's standard library; the child needs the existing model
dependencies. No package installation or download happens automatically.
Use `--port 0` for an available local port. A missing bundle/runtime leaves the
offline demonstrations usable and visibly disables live queries.

The bundle at `runs/serving/reliability_optin_v1` remains unchanged. It is not
committed with this demo. For another checkout, follow the existing
[bundle/API guide](../OPTIN_API.md); a clean checkout alone does not contain that
ignored directory or the external inference environment.

To serve the explanation without model inference:

```sh
python3 -B scripts/serve_research_demo.py --offline
```

The single HTML file also opens directly offline. It includes its styles, script
and public aggregate data. Links to pinned GitHub sources require Internet;
local links to the report/slides require those sibling HTML files.

## Three-minute walkthrough

Click **Start the 3-minute walkthrough**. **Present** hides the sidebar and adds
a compact view selector at the top, so all sections remain reachable.

1. **Overview:** “Artificial network records can look plausible but give wrong
   answers. We study which questions can be answered after retaining less data.”
2. **Live archive query:** select one of the 360 approved development questions
   and run it. Explain its actual Answer/Decline result and the reason. Cold use
   can take several seconds. Do not claim an accepted estimate is correct: this
   view has no truth lookup or accuracy calculation.
3. **Why decline?:** run the invented wide-range scenario, then reveal its
   invented reference. Clearly distinguish this simulation from the live model.
4. **Measured findings:** show calibration, then the simple/learned fallback.
   Use the aggregate filter to show why the preferred method depends on the
   question type. These are stored results, not new measurements.
5. **A better numerical point:** try the narrow interval, the individual-truth
   counterexample, and the too-wide interval. The projected point minimizes
   worst-case absolute error among allowed points, conditional on valid bounds;
   it cannot win for every truth or recover missing information.
6. **Close:** real-data totals/averages validation against stronger controls is
   next. Its design is frozen; execution setup remains unfinished.

## Interpretation and boundaries

- Live means the earlier frozen consensus policy, not the later calibrated
  54-answer policy or a summary hybrid promoted into the API.
- The child reads its reviewed bundle, including a nonprivate trained model and
  saved synthetic auxiliary outputs. It has no oracle or original-record
  dependency. The presentation wrapper itself is not a new OS isolation boundary.
- The parent admits only a public development ID from the two hash-checked
  catalogues; the child independently checks the canonical query. No arbitrary
  query, final definition, uploaded record, file path or tuning parameter is accepted.
- Sampling uses frozen seeds and role caches. Repeat clicks are not independent
  sampling replications. Per-request elapsed times are observations, not benchmarks.
- Serving binds loopback only; it is not a public deployment. Raw exception
  details stay in the terminal, and failed inference never becomes a fake answer.
- All historical finals, query choices, parameters and stored scores stay closed.

## Build and checks

```sh
python3 -B docs/report/build_demo.py
python3 -B -m unittest discover -s tests -p test_research_demo.py -v
python3 -B -m unittest discover -s tests -p test_research_demo_launcher.py -v
```

The standard-library builder reads three public JSON blobs at the immutable
GuardTel commit recorded in the HTML. It embeds their hashes and derives the
displayed error ranges from stored exact sums. The backend tests use invented
definitions and a fake engine; they do not invoke a model or evaluator. A real
development query is a serving smoke check, not a new scientific outcome.
