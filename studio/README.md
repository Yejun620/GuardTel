# PrvTel Studio (Sunghyun)

Three user-facing tools on top of a retained PrvTel model (English UI):

| Tab | What the user does | File |
|---|---|---|
| 💬 Ask | Types an English question ("How many DNS flows with no reply?"). A rule-based parser (no API key, works offline) shows what it understood, then answers with a trust badge. | `nlq.py` |
| 🧱 Firewall what-if | Picks ports / services / categories / protocol to block; sees how many past flows and bytes the rule would have hit. | `whatif.py` |
| 🗺️ Service map | Sees traffic per service category, top services, and which services the model can never produce. | `service_map.py` |

Shared: `engine.py` (batches + extended queries), `ports.py` (port groups), `trust.py` (badge).

## Run
```bash
PYTHONPATH=src:. streamlit run studio/app.py
PYTHONPATH=src:. python -m unittest tests/test_studio.py
```

## Rules this code keeps
- Serving-only: reads the retained model artifact; never raw data, truth files or the final suite
  (checked by `test_serving_boundary`).
- Lives in `studio/`, not `src/guardtel/`, so it never touches the team's frozen release files.
- The trust badge is a simple heuristic (batch spread in tolerance units + rows per batch), **not**
  the team's calibrated GuardTel gate. "Consistent" does not mean "correct".
