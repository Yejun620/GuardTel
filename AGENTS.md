# AGENTS.md — GuardTel 레포 (Codex 등 코드 에이전트용)

이 레포의 작업 규칙은 `CLAUDE.md`와 `docs/reports/12_AGENT_RUNBOOK.md`에 있어요. 에이전트 종류와 관계없이 같은 규칙을 따라요.

- 사용자와는 한국어로 소통해요.
- 평가 규칙은 `docs/reports/10_EVAL_CONTRACT.md` v1.0과 `configs/evaluation/contract_v1.json`뿐이에요.
- `configs/evaluation/query_split_v1/final_queries.json`은 읽거나 실행하지 않아요(P5 최종 평가 1회와 누출 감사 파싱만 예외).
- 서비스 코드는 `guardtel.oracle`/`guardtel.offline`을 import하지 않고 `data/`, `runs/oracle/`, 정답 파일을 열지 않아요.
- 고정된 파일(`configs/release/release_v1.json`에 있는 것, `src/guardtel/` 고정 파일)은 수정하지 않아요. 새 코드는 `app/` 등 고정되지 않은 위치에 둬요.
- 모델은 비사설이에요. DP나 PrvTel 논문 수치 재현을 주장하지 않아요.
- 커밋, 푸시, PR은 사용자 요청이 있을 때만 해요.

## 최근 연구 (GuardTel 기준 v2, 시간 질문, 다른 생성기)

`sunghyun_lab/research_1206/`에 있어요. 그 폴더의 `AGENTS.md`와 `README.md`를 먼저 읽어요.
최종 기준은 GuardTel v2(`sunghyun_lab/research_1206/guardtel_v2.py`)예요. 시간 질문을 서비스에 연결하는 작업은 아직 안 됐고, 할 일은 README 7.1장에 있어요.
