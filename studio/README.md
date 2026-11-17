# studio/ — GuardTel-3 (Sunghyun)

GuardTel-3 checks every answer of the retained PrvTel model before a user sees it, and picks one of three:

| Decision | When |
|---|---|
| ✅ ANSWER | the model's fake tables agree and the model does not disagree with the cheat sheet |
| 📋 SUMMARY | the model looks unreliable (or has a blind spot) and the noise-protected cheat sheet can answer |
| 🚫 ABSTAIN | the model looks unreliable and the cheat sheet cannot answer; a simpler question is suggested |

| File | Role |
|---|---|
| `guard3.py` | **GuardTel itself**: cheat-sheet reader, spread signal, blind-spot rule (R1), 3-way decision |
| `engine.py` | generates fake tables from the retained model and runs queries on them |
| `ports.py` | port → service / category names |
| `nlq.py` | English question → query (rule-based, offline) |
| `whatif.py`, `trust.py` | "what if we block port X" in the demo |

Serving-only: nothing in `studio/` reads raw data, answer keys or the sealed final suite.

Experiments, rules, results and the demo: `sunghyun_lab/guard3/` (start with `RESULTS.md`).

```bash
PYTHONPATH=src:. python sunghyun_lab/guard3/demo.py               # interactive demo
PYTHONPATH=src:. python sunghyun_lab/guard3/show.py sheet ssh      # look at the cheat sheet
PYTHONPATH=src:. python -m unittest tests/test_guard3.py tests/test_studio.py
```
