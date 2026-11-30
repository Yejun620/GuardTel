# GuardTel 챗봇 데모 기획 대화 기록 (2026-11-30)

Jungu와 Claude의 대화를 정리한 기록이에요. 확인한 사실, 내린 결정, 아직 답이 필요한 질문을 모두 담았어요.

---

## 0. 커밋·푸시

- **요청:** "대충 커밋 푸시 해줘"
- **결과:** 커밋 `982b183` "v2 eval draft: contract, guardtel_v2 package, workload script, tests"를 만들고, `origin/jungu/v2-eval`에 새 브랜치로 푸시했어요(원격 추적 설정 완료).
- **포함한 파일**
  - `docs/reports/12_AGENT_RUNBOOK.md` 수정분 (v2 진행 상황, P5 보류)
  - `docs/reports/50_EVAL_CONTRACT_V2_DRAFT.md`, `configs/evaluation/v2/contract_v2_draft.json`
  - `src/guardtel_v2/`, `scripts/v2_make_workload.py`, `tests/test_v2_eval.py`
  - `프로젝트 내용/`의 PDF 2개 (통합 제안서, 포스터 v11)
- **커밋 전에 확인한 것:** 런북은 `release_v1.json` 고정 목록에 없어요. 같은 폴더의 다른 PDF들도 이미 커밋돼 있어요. 테스트는 이번에 돌리지 않았어요. PR은 만들지 않았어요.

---

## 1. 목표

자연어로 질문하면 GuardTel이 그 질문을 돌리고 자연어로 답하는 데모를 만들어요. Claude 웹사이트처럼 대화형으로 GuardTel 챗봇과 이야기할 수 있는 웹사이트예요.

---

## 2. 브랜치 현황 (2026-11-30 fetch 기준)

| 브랜치 | 작성자, 최근 날짜 | 내용 | 관계 |
|---|---|---|---|
| `yejun/team-integration-2026-11-21` | Yejun, 11-28 | Jungu v1(readiness), 성현 guard3·studio, 웹 데모(8880), 공통 백엔드 `scripts/backend_worker.py`, 실험 근거 다수 | **이미 통합된 브랜치예요** (`0db828c` 위에 있음) |
| `sunghyun/dev` | 성현, 11-27 | 위 내용에 더해 **nlq2**(규칙 기반 영어 → 쿼리 IR 변환기) | nlq2(`44872fa`)는 통합 브랜치에 **아직 없어요** |
| `codex/bilol-guardtel-calibration` | Bilol, 11-18 | 연구용 미니 데모, 실행기 | 통합 안 됨 |
| `codex/bilol-query-workload` | Bilol | NF-ToN-IoT COUNT 연구 (flat, Private-PGM) | 통합 안 됨. 데이터셋이 달라요 |
| `jungu/v2-eval` | Jungu, 11-30 | v2 계약 초안 | 통합 안 됨 |
| `main`, `jungu/test`, `sunghyun/test` | — | PR #1 (prvtel-pilot) 병합 상태 | 기준점 |

---

## 3. 1차 질문과 답

### Q1. 여러 브랜치를 오가는 가장 좋은 방법은? (폴더 4개를 만들어 다 들고 있을까?)
**결정: 폴더를 복사하지 말고 `git worktree`를 써요.** 저장소(.git)는 하나로 두고 브랜치마다 작업 폴더만 따로 생겨요. fetch도 한 번만 하면 돼요.
```bash
git worktree add ../GT-yejun    origin/yejun/team-integration-2026-11-21
git worktree add ../GT-sunghyun origin/sunghyun/dev
```
- 코드를 읽기만 할 때는 폴더도 필요 없어요. `git show 브랜치:경로`나 `git diff A B`로 충분해요.
- `data/`와 `runs/`는 git에 없어서 새 폴더에는 생기지 않아요. 다만 Yejun 브랜치에는 서빙 보관물(13.3 MiB)이 들어 있어서, 데모는 그 폴더만으로 돌아가요.
- 현재 `/home/waynd/GT-yejun`에 Yejun 브랜치 worktree를 만들어 뒀어요.

### Q2. 합칠까, 조원별 모델로 따로 돌릴까, 성능을 비교할까? Yejun 통합 브랜치만으로 될까?
**결정: Yejun 통합 브랜치를 기준으로 쓰고, 전부를 합치지는 않아요.**
- 조원별 결과 숫자는 직접 비교할 수 없어요. 쓰는 기준이 서로 달라요.
  - Jungu v1: 허용 오차 50%와 하한
  - v2 초안: q-error > 2
  - 성현: 자체 "serious" 기준
  - Bilol: 데이터셋 자체가 ToN-IoT
- 그래서 데모에서 "조원별 모델 4개 비교"를 보여주면 오해를 사요. 같은 계약으로 다시 돌려야 의미가 있는데, 데모 전에는 무리예요.
- 같은 백엔드 안의 모드(`summary` / `hybrid`)는 같은 조건이라 비교할 수 있어요. "엔진 선택" 정도로 보여주는 건 괜찮아요.
- 가져올 것은 성현의 nlq2 파서 하나예요. 챗봇 앞단(자연어 → 쿼리)에 붙여요.

### Q3. 성현 데모는 이미 자연어 → GuardTel → 자연어를 구현했나? 어떤 LLM을 쓰나?
**반만 맞아요.**
- 자연어 → 쿼리: 있어요. 영어만 받고, 정해진 규칙으로 변환해요(`sunghyun_lab/nlq2/nlparse.py`, `studio/nlq.py`).
  - 성현이 직접 만든 테스트에서 98% 정확, 2% 거절, 오답 0%였어요. 다만 같은 사람이 쓴 질문이라는 한계가 있어요.
- GuardTel 판정: 있어요(ANSWER / SUMMARY / ABSTAIN).
- 쿼리 → 자연어: 정해진 문장 틀에 숫자를 채우는 방식이에요. 생성형 답변이 아니에요.
- 화면: 터미널 전용이에요(`sunghyun_lab/guard3/demo.py`). 웹 UI(Studio)는 커밋 `737c60a`에서 지웠어요.
- **LLM API는 쓰지 않아요.** 코드 주석에 "no LLM, no API key, works offline"이라고 적혀 있고, anthropic·openai 같은 호출이 하나도 없어요.

### Q4. 성현 데모의 입력 데이터는? 다른 데이터도 넣을 수 있나? 웹 방문 기록으로 데이터를 만들 수 있나?
- **성현 데모의 입력:** 원본은 읽지 않아요. NF-UNSW-NB15-v2(20k 표본)로 학습한 생성 모델(`native_nonprivate_seed42_v1`)이 만든 가짜 표와 요약표(`summary_table.json`)를 써요.
- **우리가 가진 데이터는 2종이에요.**
  - NF-UNSW-NB15-v2: 로컬에 원본과 20k 표본이 있어요. Yejun이 100k와 400k 표본도 썼어요.
  - NF-ToN-IoT: Bilol 쪽에 있어요.
- **추가로 구할 수 있는 것:** 같은 NetFlow 형식인 NF-BoT-IoT, NF-CSE-CIC-IDS2018, NF-UQ-NIDS 등이 공개돼 있어요(UQ).
- **데이터를 바꾸려면** 생성 모델 재학습(GPU), 요약 재생성, Gate 임계값 재보정이 모두 필요해요. 파일만 갈아끼우는 걸로는 안 돼요.
- **웹 방문 기록은 안 돼요.** URL과 시간 목록이라 포트, 바이트, 패킷 수가 없어요.
  - 직접 만들려면 Wireshark/tcpdump로 pcap을 잡고, nfstream이나 CICFlowMeter로 flow로 바꾼 다음, 위 세 단계를 다 해야 해요. 이번 데모 범위 밖이에요.
- **결정:** 데모 데이터는 NF-UNSW-NB15-v2 하나로 고정해요. 사용자 업로드 기능은 넣지 않아요.

### Q5. 배포해야 하나?
**결정(추천): 공개 배포는 하지 않아요.**
- 발표 노트북에서 로컬로 돌리고, 원격 서버라면 SSH 터널을 써요. 영상·스크린샷 같은 대체 자료(`docs/demo_fallback/`)도 준비해요.
- 이유: 공개 URL이면 API 키 노출, 비용, 남용 위험이 있어요. 현재 서버는 감사 훅 기반이라 공개 호스팅용이 아니에요.
- 수업에서 공개 URL을 요구할 때만 다시 생각해요.

### Q6. 쓸 수 있는 쿼리 종류와 요소는?
**백엔드가 판정해 주는 범위** (`src/guardtel/query.py`, `app/query_dsl.py`):
- 열 8개: `L4_SRC_PORT`, `L4_DST_PORT`, `PROTOCOL`, `IN_BYTES`, `OUT_BYTES`, `IN_PKTS`, `OUT_PKTS`, `FLOW_DURATION_MILLISECONDS`
- 연산자 6개: `= != < <= > >=`. 값은 정수만 돼요.
- 조건은 AND로만 묶고 최대 3개예요. 한 열은 한 번만 쓸 수 있어요.
- 집계는 COUNT와 SUM(IN_BYTES)만 돼요. MEAN은 v1 코어에는 있지만 통합 데모에서는 빠졌어요.

**성현 파서는 더 많이 이해해요.**
- 서비스 이름(dns → 53 등 약 50개), 카테고리(web, email…), share, top N, group by, median, percentile, distinct, ratio
- 시간, IP, 호스트, 앱 질문은 거절해요. 데이터에 그런 열이 없어서예요.

**결정:** 백엔드 밖의 기능은 기본적으로 "지원 안 함"으로 거절해요. 서비스 이름 → 포트 하나는 단순 치환이라 허용해요.

### 1차에서 정한 설계 원칙
1. **"GuardTel이 판정하고, LLM은 말만 한다."** 숫자와 판정은 백엔드 응답(`guardtel-response-v1`)에서만 가져와요. ABSTAIN이면 숫자를 지어내지 못하게 막아요.
2. **어떻게 이해했는지(Read as)를 항상 보여줘요.** 틀리게 해석하고 그럴듯하게 답하는 게 가장 위험해요.
3. **파이프라인:** 질문 → (LLM 또는 nlq2) 쿼리 JSON → 검증기 → `backend_worker` → 응답 → 답 문장. LLM이 실패하거나 키가 없으면 nlq2와 템플릿으로 자동 전환해요.
4. **작업 위치:** Yejun 통합 브랜치에서 새 브랜치(예: `jungu/chatbot`)를 만들고, 코드는 `app/chat/`에 둬요. 동결 파일은 건드리지 않아요.
5. **새 패키지는 설치하지 않아요.** LLM 호출은 표준 라이브러리 HTTP로 할 수 있어요.

---

## 4. Yejun 웹 데모 확인

- **실행:** `/home/waynd/GT-yejun`에서 `.conda-inference`의 python으로 `scripts/start_final_demo.py --no-open`을 실행했어요.
- **주소:** http://127.0.0.1:8880/ (`?lang=ko` 한국어, `?view=results` 결과 화면)
- **끄는 법:** `cd /home/waynd/GT-yejun && python3 -B scripts/start_final_demo.py --port 8880 --stop`
- **상태:** `archive_rows` 100000, `training_seed` 42. 원본 접근은 감사 훅으로 막혀 있어요(OS 샌드박스는 아님). `privacy_guarantee_claimed: false`.
- **어떤 데모인가:** 웹 화면에 DSL(`count where PROTOCOL = 6`)을 입력하면 ANSWER / SUMMARY / ABSTAIN, 추정값, 이유를 보여줘요. 자연어 입력과 LLM은 없어요.
- **API:** `POST /api/query {"text": ...}`, `GET /api/status`, `/api/questions`, `/api/evidence`

### 시험 결과
| 쿼리 | 판정 | 값 | 이유 |
|---|---|---|---|
| `count where PROTOCOL = 6` | ANSWER | 78,590 | Frozen G2 accepted the model |
| `sum IN_BYTES where L4_DST_PORT = 443` | ANSWER | **0** | Frozen G2 accepted the model |
| `count where L4_DST_PORT = 22 and PROTOCOL = 6` | SUMMARY | 1,997 | 모델(0)과 요약 충돌 → 요약 사용 |

- **⚠️ 이상한 점:** 443 포트 SUM이 0인데 ANSWER로 나왔어요. 모델 추정, 요약 추정, support가 모두 0이에요.
  - 데이터에 정말 443 트래픽이 없는지, Gate가 놓친 건지는 확인하지 않았어요.
  - 챗봇 예시에서는 피하거나 Yejun에게 물어봐요.

---

## 5. 2차 질문과 답

### Q1. LLM을 쓰면 더 넣을 수 있는 기능은?
**원칙:** 숫자와 판정은 항상 백엔드에서만 나오고, LLM은 이해하고 말하는 일만 해요. 슬래시 명령은 LLM을 거치지 않고 코드가 직접 처리해요(결과가 매번 같고 빨라요).

**슬래시 명령 (코드가 처리)**
| 명령 | 하는 일 |
|---|---|
| `/help` | 사용법과 예시 |
| `/datasets` | 데이터셋 목록과 준비 상태 |
| `/dataset NF-ToN-IoT` | 데이터셋 전환. 보관물이 준비된 것만 돼요 |
| `/examples` | 판정별 대표 예시 |
| `/schema` | 쓸 수 있는 열, 연산자, 서비스 이름 → 포트 표 |
| `/mode summary\|hybrid` | 백엔드 엔진 전환 |
| `/compare <질문>` | 같은 질문을 두 엔진에 돌려 나란히 보여주기 |
| `/why` | 직전 답의 근거 (점수, 요약 지지 여부, 모델과 요약의 충돌) |
| `/query` | 직전 질문을 어떻게 이해했는지 쿼리 JSON으로 보여주기 |
| `/dsl count where ...` | LLM 없이 직접 쿼리 입력 (전문가용, 대체 수단) |
| `/lang ko\|en`, `/reset`, `/about` | 언어, 초기화, 프로젝트 소개 |

**자연어로 할 수 있는 것 (LLM이 처리)**
- **설명형 질문:** "GuardTel이 뭐야?", "ABSTAIN은 왜 나와?", "PrvTel이랑 뭐가 달라?" 정해 둔 소개문을 근거로 답해요. "비사설이고 DP 보장은 없다"도 정확히 말하게 해요.
- **방금 답에 대한 해설:** "왜 기권했어?" → 응답의 `reason`과 `evidence`를 쉬운 말로 풀어 줘요.
- **이어지는 질문:** "그럼 UDP는?", "그중 포트 53만"처럼 말하면 직전 쿼리를 고쳐서 다시 돌려요.
- **되묻기:** "큰 flow"처럼 모호하면 기준을 되물어요. 짐작해서 답하지 않아요.
- **단위·이름 변환:** "1MB 넘는" → `IN_BYTES >= 1048576`, "SSH" → `L4_DST_PORT = 22`
- **해석 확인:** 답할 때마다 질문을 어떻게 이해했는지 함께 보여줘요.
- **대안 제안:** ABSTAIN이 나오면 "조건을 하나 빼면 답할 수 있어요" 같은 제안을 해요.
- **비교 질문:** "TCP가 UDP보다 몇 배야?"는 쿼리 2개로 나눠 각각 판정을 받아요. 나눗셈은 코드가 하고, 하나라도 ABSTAIN이면 비율을 내지 않아요.
- **질문 추천:** "이 데이터로 뭘 물어볼 수 있어?" → 지원 범위 안에서 예시를 만들어 줘요.

**거절하는 것**
- 범위 밖 질문 (예: 김치찌개 레시피) → 지원하지 않는다고 하고 예시를 보여줘요.
- 데이터에 없는 정보: 시간("어제"), IP, 공격 여부(Label 열은 모델이 학습하지 않음)
- LLM이 직접 숫자를 짐작하는 것

### Q2. NF-ToN-IoT는 왜 안 쓰나? 가져오면 되지 않나?
**데이터는 가져오면 되지만, 데이터만으로는 GuardTel이 돌아가지 않아요.**
- **데이터 자체는 쉬워요.**
  - 공개 데이터이고 zip이 8,676,145 B예요. Bilol이 받아서 해시까지 검증했어요(`research/runs/`, git 제외). 출처는 UQ, Sarhan et al.이에요.
  - 실제 열은 12개 + Label/Attack이고, 우리가 쓰는 8개 열이 모두 들어 있어요. 데이터 행은 1,379,274줄이에요.
- **없는 건 서빙 보관물이에요.** 데이터셋마다 세 가지가 따로 있어야 해요.
  1. 그 데이터로 학습한 PrvTel 생성 모델 (GPU)
  2. 요약(synopsis)
  3. 보정된 Gate 임계값: UNSW의 t\*=0.27696은 UNSW 오류 분포에 맞춘 값이라 그대로 쓸 수 없어요.
- **Bilol의 작업으로는 대신할 수 없어요.** DP 요약(flat, Private-PGM)으로 COUNT만 연구했어요. 생성기는 채택되지 않았고, final 실행은 중간에 끊겼어요.
- **추천:**
  - 챗봇은 UNSW 하나로 먼저 완성해요.
  - `/datasets`는 처음부터 여러 데이터셋을 받을 수 있게 만들고, ToN-IoT는 "준비 중"으로 표시해요.
  - 여유가 있으면 ToN-IoT 보관물을 만들어 끼워 넣어요. 보정 결과가 UNSW보다 나쁠 수도 있어요.

### Q3. "Gate 보정을 거치지 않았다"는 무슨 뜻인가?
**PrvTel은 숫자를 낼 수 있지만, GuardTel은 그 숫자를 믿어도 되는지 판단할 근거가 없다는 뜻이에요.**
- **PrvTel:** 가짜 데이터 표를 만들어요. 그래서 median, top N, group by 등 어떤 질문이든 숫자는 계산돼요. 맞는지는 모르는 숫자예요.
- **GuardTel의 판정:** "점수가 임계값보다 낮으면 ANSWER" 같은 규칙이에요. 임계값은 정답을 아는 보정용 쿼리로 "이 점수 아래면 심각한 오류가 이 정도"를 측정해서 정해요.
- **측정한 범위:** COUNT, SUM(IN_BYTES)(MEAN은 v1에서만), AND 조건 최대 3개, 단순 비교뿐이에요.
- **측정하지 않은 쿼리**(median, top N, group by, 여러 포트를 묶은 IN 등)
  - 점수와 오류의 관계를 확인하지 않아서, ANSWER가 나와도 근거 없는 판정이에요.
  - top N이나 group by는 답이 숫자 하나가 아니라 "심각한 오류"의 정의도 없어요.
  - 요약도 지원하지 않아서 SUMMARY로 답할 수도 없어요.
- **선택지**
  1. 거절 (현재 기본값)
  2. "⚠️ GuardTel 판정 없음 – PrvTel 원시 추정값"이라는 딱지를 붙여 보여주기 (보호가 없을 때의 위험을 대비해 보여주기 좋음)
  3. 보정 범위 넓히기 (데모 전에는 무리)

---

## 6. 아직 답이 필요한 질문 (Jungu 결정)

1. **LLM 사용:** Anthropic API 키가 있나요? 비용은 누가 내나요? (추천: LLM을 쓰고 nlq2를 대체 수단으로)
2. **데모 일정·형식:** 12-07 현장 노트북 데모가 맞나요? 공개 URL이 필요한가요?
3. **역할 분담:** 챗봇 담당자는 누구인가요? Yejun 통합 브랜치를 기준으로 하는 데 Yejun·성현이 동의했나요? nlq2를 통합 브랜치에 넣는 건 성현에게 맡길까요?
4. **v2-eval:** Yejun 브랜치에서 이미 새 final(144개, 576개)을 실행했어요. Jungu의 v2 계획(동결 11-25)은 팀 일정과 어긋날 수 있어요. 챗봇에 집중하고 v2는 보류할까요?
5. **질문 언어:** 한국어 질문도 받을까요? (기존 웹 데모는 EN/KO 지원)
6. **검증 안 된 질문 유형:** 거절할까요, 참고용 딱지를 붙여 보여줄까요? (추천: 기본은 거절하고 `/raw` 명령에서만 보여주기)
7. **NF-ToN-IoT:** 데모 전에 보관물을 만들까요, "준비 중"으로 둘까요?

---

## 7. 다음 할 일 (답을 받은 뒤)

1. Yejun 통합 브랜치에서 `jungu/chatbot` 브랜치 만들기
2. `app/chat/` 뼈대 만들기: 슬래시 명령 처리기, 자연어 → 쿼리(LLM, 실패하면 nlq2), 검증기, `backend_worker` 호출, 답 생성(템플릿과 LLM)
3. 채팅 UI: 기존 8880 데모의 정적 자원과 서버 구조를 재사용해요. 새 패키지는 설치하지 않아요.
4. 데모 예시 쿼리 고르기: ANSWER, SUMMARY, ABSTAIN 각각 나오는 것. 443 SUM=0처럼 이상한 사례는 확인한 뒤에 쓰기
5. 대체 자료(녹화, 스크린샷) 준비
