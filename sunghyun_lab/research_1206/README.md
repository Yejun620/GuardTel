# research_1206 — GuardTel 확장 연구 (2026-12-06 ~ 12-08)

이 폴더는 성현(sunghyun_lab)의 GuardTel 확장 연구 코드예요. 오프라인 실험 전용이고, 서비스 코드(`app/`)에는 아직 연결되지 않았어요.
사람이 읽는 전체 보고서(숫자와 표 전부)는 Claude Doc에 있어요: <https://claude.ai/artifact/6p3ry1GESdwiKZ9QxuVyRZ>.
이 파일은 코드 에이전트(Codex 등)가 같은 내용을 레포 안에서 이해하도록 정리한 거예요.

---

## 0. 한 줄 요약

PrvTel 같은 생성 모델이 만든 가짜 NetFlow로 질문에 답할 때 틀린 답을 숨기는 기준(GuardTel)을 세 가지로 연구했어요.

1. 기준을 출처가 있는 "카드"로 정리했어요(RQ1).
2. 같은 카드가 다른 생성기에도 통하는지 확인했어요(RQ2).
3. 시간 질문에도 적용해 봤어요(RQ3).

최종 기준은 **GuardTel v2**(`guardtel_v2.py`, 검사 24개)이고, 2026-12-08에 확정했어요.

## 1. 용어

| 용어 | 뜻 |
|---|---|
| PrvTel | 팀이 쓰는 NetFlow 생성 모델(NSDI 2026). 여기서는 비사설(non-private) 파일럿만 써요. DP나 논문 수치 재현은 주장하지 않아요. |
| 질문 / IR | 자연어 질문을 `sunghyun_lab/nlq2`가 구조(IR: `filters` + `measure`)로 바꾼 것 |
| 추정(estimate) | 생성 테이블에서 IR을 계산하고 아카이브 크기로 늘린 값. 배치 5개의 평균이에요. |
| 심각한 오답(serious) | 팀 계약 기준: \|e−y\| > max(0.5\|y\|, floor). floor는 count 10, sum_bytes 49368.737, sum_pkts 10, stat_bytes 10, stat_pkts 1, share 0.005. 구현은 `harness.serious_contract`, 원본은 `src/guardtel/metrics.serious` |
| 카드(card) | 답을 숨기는 규칙 하나. 경고 단계는 없고 숨기기만 해요. |
| K8 | 모델 하나의 자체 검사(관문 1·2) |
| K9 | 증인 여러 개의 합의 검사(관문 3) |
| 계열(family) | 학습 파이프라인. PrvTel 파이프라인에서 나온 모델은 구조, 정규화, 크기, 노이즈가 달라도 모두 한 계열이에요. |
| 라운드 | 미리 고정한 질문 세트. 6, 7, 9는 개발용, 10, 11, 시간 라운드는 처음 보는 질문으로 한 번만 채점했어요. |

## 2. 최종 기준: GuardTel v2 (검사 24개)

질문 하나는 모델마다 관문 1, 2를 거치고, 살아남은 모델들이 관문 3에서 합의해요. 하나라도 걸리면 숨겨요.
결과는 셋 중 하나예요: **숨김**, **0**(모두 0이라고 동의), **숫자**("확인 안 됨" 표시를 붙여 보여줌).

**카드 채택 조건 (4개 모두)**

1. 임계값에 출처가 있어요: 물리, 프로토콜, 공개 포트 목록, 데이터 설명서, 오류 정의, 또는 모델 자신의 출력. 답을 보고 튜닝하지 않아요.
2. 실제 데이터 행에서 0.1% 이하만 깨져요(하드 규칙). 비율 카드(R-TCP, R-UDPB)는 모델 자신의 비율과 비교해요.
3. 개발 라운드에서 이 카드가 숨긴 답의 오답률이 평균보다 높아요(RQ1 평균 22.2%, RQ3 평균 51%).
4. 숨기기만 하고 경고는 없어요.

**관문 1 — 이 모델이 답할 수 있나 (4개)**: R-STAB(배치 5개의 답이 흔들림), R-SVC0(흔한 서비스를 생성 안 함), R-F(설명서에 있는 서비스/종류가 0.1% 미만), T-RANGE(물어본 날짜·시간대에 생성 행이 없음).

**관문 2 — 답에 쓴 행이 진짜 같나 (14개)**: R-ROWS가 아래 물리·시간 하위 규칙을 씁니다. 물어본 행의 위반율이 모델 자신의 비율 + 2σ를 넘거나 50%를 넘고, 위반 행이 3개 이상이면 숨겨요.

- 패킷 없는데 바이트 있음, 바이트 없는데 패킷 있음
- 패킷당 20B 미만, 1,500B 초과
- DNS 패킷 1,232B 초과, NTP 100B 초과
- TCP 서비스가 UDP로, UDP 서비스가 TCP로
- T-SPLIT(흐름 125초 초과), T-ORDER(종료가 시작보다 빠름), T-DUR(시각 차와 기록된 시간이 1초 넘게 다름)

여기에 비율 카드 R-UDP, R-TCP, R-UDPB가 더해져요.

**관문 3 — 증인이 동의하나 (6개)**: 답 3개 이상, 허용 범위(max(0.5|v|, floor)) 안에서 일치, 모두 0이면 0, 2개 이상 자체 검사에 걸리면 숨김, **D-FAM**(0이 아닌 답은 서로 다른 계열끼리 동의해야 보여줌), T-PEAK("언제" 답은 피크와 범위가 같아야 보여줌).

**뺀 카드**: R-SVCB(정밀도 12.3%, 평균 미만), R-BARE(28.4%, 다른 카드가 안 잡은 것만 보면 12%).

**기록만 하고 채택하지 않은 후보**(사후 아이디어이고 검증 안 됨):

- R-PROTO0: 모델이 한 번도 안 만든 프로토콜에는 0으로 답하지 않기
- D-FAM을 0 답에도 적용
- A-HDR-UDP: UDP 패킷 28B 미만이면 위반
- A-SEND: 20KB 넘는 SMTP에서 서버가 더 많이 보내면 위반

## 3. 주요 결과 (숫자는 보고서와 같아요)

- **RQ1 (규칙 근거)**: 실제 행의 하드 규칙 위반은 0.01%, 생성 행은 12–40%였어요. 카드 9개 중 7개의 정밀도가 53–74%였어요.
- **RQ2 (10라운드, 404문항)**: 카드가 0이 아닌 질문의 오류를 33–53%에서 15–33%로 줄였어요. 같은 계열은 오류가 겹쳐요(phi: 같은 계열 0.69–0.90, 다른 계열 0.49). 계열 4개를 섞은 증인은 보여준 답의 오류가 0.6%(1/166)였어요.
- **RQ3 (시간 라운드, ToN-IoT v3 4만 행, 204문항)**: 모델 혼자는 0이 아닌 시간 개수 질문에서 37–79%가 틀렸어요. TVAE 증인은 3.1%(2/64), 혼합 증인은 0/37이었어요. PrvTel-T 증인은 날짜를 가운데로 몰아서 16/23이 틀렸어요.
- **v2 검증 (11라운드, 319문항, PrvTel 형제 3종)**: 카드가 형제 모델의 오류를 26–36%에서 11–17%로 줄였어요. D-FAM은 같은 계열끼리 합의한 0이 아닌 오답을 모두 없앴어요(CTGAN 37→0). 남은 약점은 PrvTel 계열이 ICMP를 전혀 만들지 않아 다 같이 0이라고 틀리는 것이에요(배포 세트 오답 9개 중 5개). 계열 4개 혼합 증인은 0.8–2.4% 오류, 39% 응답이었어요.
- **앱 패턴 (6개 데이터셋, 5개 기관)**: 서비스별 크기와 방향은 데이터셋마다 달라요(SMTP 중간 크기 88B–40,642B). 모든 데이터에서 맞는 건 프로토콜 사실뿐이었어요. 그래서 v2를 유지해요.
- **실무 권고**: PrvTel만으로 증인을 구성하지 말고, TVAE나 Copula 같은 다른 계열 증인을 최소 하나 섞으세요.

## 4. 파일 지도

| 파일 | 하는 일 | 주요 출력(비공개 폴더) |
|---|---|---|
| `harness.py` | 질문(라운드 6, 7, 9 숫자형 1,126개), 생성기 목록 `GENERATORS`/`available()`, 정답 계산(`truth_all`), 채점 함수 | `truth.json`, `answers.pkl` |
| `guardtel_r.py` | v1 규칙 카드 엔진. `FlagModel.flags(ir)`, `k8`, `k9` | — |
| `flags.py` | 개발·10라운드 플래그 | `flags_dev.pkl`, `flags_test.pkl` |
| `variants.py` | v1 정책 변형 비교. `test`는 10라운드를 한 번만 채점하고 재실행을 거부해요. | `variants_*.json` |
| `frozen_policy.json` | v1 최종 정책(`guardtel_r_final`: min_broken=3, veto_before_zero, warn_as_hide) | — |
| `make_round10.py`, `questions_round10.json` | 10라운드 질문(404개, seed 20261206) | — |
| `train_generators.py` | Copula/TVAE/CTGAN/indep/bootstrap 학습(UNSW v2 파일럿) | `gen/*.csv` |
| `rule_compliance.py`, `rulecards.py`, `shared_errors.py`, `analyze.py` | 규칙 위반율, 카드 정밀도, 오류 상관, 표 | `rule_compliance.json`, `rulecards.json`, `shared_errors.json` |
| `guardtel_v2.py` | **최종 기준 v2**. `flags`, `freeze`, `grade`(11라운드, 한 번만) | `flags_r11.pkl`, `r11_freeze.json`, `r11_graded.json`, `r11_rows.csv` |
| `prvtel_like.py` | PrvTel 형제 3종(prv_vae, prv_mmd, prv_small) 학습 | `gen/prv_*_s4[234].csv` |
| `make_round11.py`, `questions_round11.json` | 11라운드 질문(319개, seed 20261208) | — |
| `profile_v3.py` | NetFlow v3 시간 범위, 시간대별 집계, T-규칙 준수율 | `time/profile_*.json` |
| `time_prep.py` | ToN-IoT v3에서 4만 행 + DAY/HOUR/ATTACK(seed 20261206) | `time/ton_pilot.csv` |
| `time_generators.py` | 시간 필드를 포함한 Copula/TVAE/CTGAN/indep/bootstrap | `time/gen/*.csv` |
| `prvtel_time.py` | PrvTel-T(DAY/HOUR 연속값 또는 `onehot`). 업스트림 PrvTel 8775033, Python 3.12 가상환경 필요 | `time/gen/prvtel*_s*.csv` |
| `time_eval.py` | 시간 질문 8종, GuardTel-T, `questions`(고정), `grade`(한 번만) | `time/time_graded.json`, `time/time_rows.csv` |
| `time_research.py` | 초기 시간 설계 초안(범위 힌트, 이상 구간). `time_eval.py`가 대체했어요. | — |
| `app_profile.py`, `app_rules.py`, `app_cards_dev.py` | 서비스별 흐름 모양, 앱 규칙 후보의 위반율과 정밀도 | `app/*.csv`, `app/app_cards_dev.json` |
| `ext_flows.py`, `ext_one.py` | 외부 캡처(Westermo, nDPI)를 nfstream으로 흐름으로 변환 | `ext/*_flows.csv` |

## 5. 고정 해시 (재채점 금지 확인용)

| 대상 | sha256 |
|---|---|
| 10라운드 질문 `questions_round10.json` | `572d73fa4b6e558cec22…` |
| v1 정책 `frozen_policy.json` | `06ee8e87c08faaada12b…` |
| 시간 질문 `questions_time.json` | `f6fc9440c11e8c59a38511ec32569dff2e094db9707bb4a63271bfef96c908b4` |
| 시간 정책 `time_eval.py` | `021a83a727bd693ee6be90051b7542b0e3af5d301d9ea102ff07767341552405` |
| ToN 파일럿 `ton_pilot.csv` | `ac4540920945d39d0b60ca7d97e9aa80190a5e94846db9537d67300152689a71` |
| v2 정책 `guardtel_v2.py` | `d8b466e5fbe052de467fa5ca7e2c1294b78871c930e810a7919b19418b7bea71` |
| 11라운드 질문 `questions_round11.json` | `22f0fc14003d677f3ac596c0ac84384df495fb73c4542cced48fabab0ceb2429` |
| UNSW v2 파일럿 CSV | `f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30` |

`guardtel_v2.py`와 `time_eval.py`는 수정하면 해시 검사에 걸려요. 바꾸려면 새 파일(예: `guardtel_v3.py`)과 새 라운드를 만들어요.

## 6. 경로와 데이터 (레포에 없는 것)

스크립트에는 실험 환경의 절대 경로가 박혀 있어요. 다른 환경에서는 아래를 맞춰야 해요.

| 상수/경로 | 내용 | 레포에 있나 |
|---|---|---|
| `harness.PRIVATE = /home/claude/private` | 정답, 생성 테이블, 플래그, 결과. 실제 값이 들어 있어 **커밋 금지** | 없음 |
| `harness.PILOT = /mnt/user-data/uploads/f1840816-pilot_selected.csv` | UNSW-NB15 v2 파일럿 2만 행(8필드) | 없음(실데이터) |
| `/mnt/user-data/uploads/*NFV3DATA-A11964*.zip` | NF-UNSW-NB15-v3, NF-ToN-IoT-v3 (UQ 배포) | 없음 |
| `/home/claude/ext/PrvTel` | 업스트림 PrvTel, 커밋 8775033 (`git clone https://github.com/Froot-NetSys/PrvTel`) | 서브모듈 `external/PrvTel` |
| `/home/claude/venv_prvtel` | PrvTel용 Python 3.12 (numpy 1.26.4, pandas 2.2.3, rdt 1.13.2, dask 2024.12.1, gensim 4.3.2, torch 2.5.1, scipy 1.12) | 없음 |
| `/home/claude/ext_data` | NSL-KDD, Westermo, nDPI 테스트 캡처(GitHub에서 받음) | 없음 |

기본 Python은 3.13 + SDV 2.2예요. SDV는 `_set_random_state(seed)`를 호출해야 시드가 반영돼요.

## 7. 다음 작업 후보 (아직 안 한 것)

### 7.1 시간 질문을 서비스에 연결 (가장 요청이 많았던 것)

지금 `app/`과 `sunghyun_lab/nlq2/`에는 날짜·시간 처리가 전혀 없어요. 필요한 일은 다섯 가지예요.

1. **nlq2 파서**: "4월 27일", "3일 뒤", "14시–17시"를 `DAY`/`HOUR` 필터로 바꿔요. IR의 `filters`에 `{"field": "DAY", "op": "eq", "value": d}`와 `HOUR` 범위를 추가하고, `ir.py`의 허용 필드도 고쳐요.
2. **질문 종류 3개**: `time_eval.py`의 `number`(개수·비율), `hint`("언제" → 80% 범위와 피크), `unusual`("그날 특이사항": 그날 비율이 평소의 3배 이상이고 2% 이상인 공격)를 `app/` 쪽 모듈로 옮겨요. 기존 고정 파일은 수정하지 않아요.
3. **시간을 아는 생성기**: 배포된 PrvTel은 시간을 만들지 않아요. PrvTel-T는 날짜를 가운데로 몰아요(연속 DAY 기준 첫날 생성 2행 vs 실제 8,302행). 시간 표현을 개선하거나 TVAE 같은 다른 계열을 시간 증인으로 함께 써야 해요.
4. **GuardTel-T 연결**: T-RANGE, T-SPLIT(125초), T-PEAK, 0이 아닌 답의 D-FAM을 `app/witness_engine.py` 흐름에 넣어요.
5. **데이터**: v2에는 타임스탬프가 없어서 NetFlow v3(`FLOW_START_MILLISECONDS`, UTC)가 필요해요.

### 7.2 그 밖의 후보

- 확산 계열 생성기(TabSyn, TabDDPM)에 v2를 적용하는 새 라운드
- "그날 특이사항" 전용 카드
- 시간 단위 T-PEAK 완화(피크가 같고 많이 겹치면 인정)

모두 새 질문 세트를 고정한 뒤 한 번만 채점해요.
