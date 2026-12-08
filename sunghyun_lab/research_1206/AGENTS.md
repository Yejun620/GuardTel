# AGENTS.md — sunghyun_lab/research_1206 작업 지침 (Codex 등 코드 에이전트용)

이 폴더에서 일하기 전에 **같은 폴더의 `README.md`를 끝까지 읽어요.** 연구 목적, 최종 기준(GuardTel v2), 파일 지도, 고정 해시, 다음 작업이 모두 거기에 있어요.
레포 전체 규칙은 `docs/reports/12_AGENT_RUNBOOK.md`와 루트 `CLAUDE.md`를 따라요.

## 반드시 지킬 것

1. 사용자(성현)와는 한국어로 소통해요.
2. **정답과 실제 데이터는 레포에 넣지 않아요.** 다음은 커밋하지 않아요.
   - `/home/claude/private/` 아래 파일 전부: 정답(`truth*.json`), 생성 테이블(`gen/`), 플래그(`*.pkl`), 결과 행(`*_rows.csv`)
   - 실제 값이 든 CSV
   - `sunghyun_lab/nlq2/exp/labels.json`, `exp/batches/`, `exp/witnesses/`, `patterns_*.pkl`
3. `configs/evaluation/query_split_v1/final_queries.json`은 열지도, 정답을 계산하지도 않아요.
4. 서비스 코드(`app/` 등)는 `data/`, `runs/oracle/`, 정답 파일, `guardtel.oracle`/`guardtel.offline`을 읽지 않아요. 실제 데이터는 오프라인에서 집계로만 써요.
5. **이미 채점한 라운드는 다시 채점하지 않아요.** 10라운드, 시간 라운드, 11라운드가 해당돼요. `variants.py test`, `time_eval.py grade`, `guardtel_v2.py grade`는 재실행을 거부하도록 돼 있어요.
6. 고정된 파일은 수정하지 않아요: `guardtel_v2.py`, `time_eval.py`, `frozen_policy.json`, `questions_round10.json`, `questions_round11.json`, `questions_time.json`, `src/guardtel/`의 고정 파일. 기준을 바꾸려면 새 파일과 **새로 고정한 질문 세트**로 해요.
7. 사후에 떠오른 아이디어는 "검증 안 됨"이라고 표시해요. 그 숫자를 결과처럼 쓰지 않아요.
8. 모델은 비사설이에요. DP나 PrvTel 논문 수치 재현을 주장하지 않아요.
9. 커밋, 푸시, PR은 사용자가 요청할 때만 해요. `git add .`이나 `-A`는 쓰지 않고 파일을 하나씩 지정해요.

## 환경 메모

- 스크립트에는 실험 환경의 절대 경로(`/home/claude/private`, `/mnt/user-data/uploads/...`)가 들어 있어요. 다른 환경에서 돌리면 `README.md` 6장 표대로 경로를 맞추고, 실제 데이터 파일은 사용자에게 받아요.
- PrvTel 학습(`prvtel_time.py`, `prvtel_like.py`)은 업스트림 PrvTel 커밋 8775033과 Python 3.12 가상환경이 필요해요(README 6장).
