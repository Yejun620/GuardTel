# GuardTel — Claude 작업 지침

이 레포에서 작업하는 Claude는 **반드시 `docs/reports/12_AGENT_RUNBOOK.md`를 먼저 읽고** 1장 세션 시작 체크리스트를 수행해요.

핵심 규칙(요약, 자세한 것은 런북):
- 사용자와는 한국어로 소통하고, 계획 문서는 한국어로 써요.
- 평가 규칙은 `docs/reports/10_EVAL_CONTRACT.md` v1.0과 `configs/evaluation/contract_v1.json`뿐이에요(고정 해시 있음).
- `configs/evaluation/query_split_v1/final_queries.json`은 P5(`scripts/p5_final_eval.py --suite final`, 1회)와 누출 감사의 파싱 외에는 읽거나 실행하지 않아요.
- 릴리스 동결 후에는 `configs/release/release_v1.json`에 고정된 파일을 수정하지 않아요. 새 코드는 `app/` 등 비고정 위치에 둬요.
- 서빙 코드는 `guardtel.oracle`/`guardtel.offline`을 import하지 않고 `data/`, `runs/oracle/`, 정답 파일을 열지 않아요.
- 모델은 비사설이에요. DP나 PrvTel 논문 수치 재현을 주장하지 않아요.
- 커밋·푸시·PR은 사용자 요청이 있을 때만 해요.
