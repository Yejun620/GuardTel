# 12 — GuardTel 에이전트 런북 (Claude용 실행 지침)

그림 추가검수(2026-12-08): 사용자 요청으로 본문을 줄이지 않고 6쪽을 유지한 Final figure review 2를 확정했다. 구조도는 검증답/경험추정/보류 출력 분기와 분위수·빈도 비어있지않음 증명을 명시한다. Fig2는 봉인된 기존 답변의 실행별 응답수120개를 집계해 다섯 반복 min–max를 추가했다(신뢰구간 아님, Copula는 한 fit의 표본반복). Fig4는 위험백분율+부적절/추가 건수와 N/A(0 added)를 표시하고 오류색을 통일했다. Fig3은 유지한다. 그림환경 밖 main.tex는 이전 Final과 문자단위 동일, 네 표132인쇄값과 기존138그림값·1063주장·2588산술·185출처·보호193파일을 검산했다. 6쪽 전체를 시각검수하고 독립ZIP재빌드·참조/캡션/폰트/단경계를 통과했다. Fig1/2/3/4=2/4/5/6쪽, 표I/II/III/IV=3/3/4/6쪽이다. 이전 Final은 paper/archive/final_before_figure_review_2026-12-08에 보존하며 새 완료스냅샷은 runs/paper_figure_review_2026-12-08_v1이다. 현재 빌더 scripts/paper_figures_final2.py, 그림 paper/figures/build_figures_final2.py, 입력 paper/final2_template.tex이다. 과거 Draft9 빌더는 과거9를 재현하므로 현 main.tex를 덮어쓰지 않도록 한다. 학습/질의실행/새오차채점0. 개인 미커밋 자료는 보존하고 공유는 팀통합브랜치에 한다. 세 리뷰어 평가는 실제 외부심사가 아닌 관점별 자체평가이며 텍스트로만 제공한다. 아래는 이전 이력이다.


논문 최종확정(2026-12-08): 사용자의 전체 그림/표 재검수 및 finalize 요청을 완료했다. Draft9의6쪽 배치와 본문은 적합하여 유지하고, 새 Draft10 대신 제출용 `paper/GuardTel Final.pdf`와 `GuardTel Final Overleaf.zip`를 확정했다. `scripts/finalize_guardtel_paper.py`가 검증된Draft9 ZIP을 별도 `runs/paper_finalization_2026-12-08_v1/source`에 풀어 독립재빌드하고 기존 검산기에 더해 표I21·II18·III66·IV27=132인쇄값/30행을 원본집계와 대조했다. 캡션8개(그림아래/표위), 표최초참조한쪽이내, 138그림값,185출처,보호193파일,폰트/글자경계/문단흐름을 통과했고6쪽PNG도 검수Draft9와 픽셀동일하다. Fig1/2/3/4는2/4/5/6쪽, 표I/II/III/IV는3/3/4/6쪽이며 결과float는한계절보다앞에온다. `paper/finalization.json`과 `paper/results/final_validation.json`에 해시와검증을기록했다. 실험수치/본문변경0·새학습0·질의실행0. main.tex와버전9소스는유지되고 Final PDF가제출용이다. Supplement는선택자료로유지하며수업필수라고확인하지않았다. 완료snapshot은 덮어쓰지 않으며 추가실질수정시 새finalization namespace로 검수한다. 공유브랜치는팀통합브랜치이며원격main은PR#3의Draft7(d141535)이다. 개인미커밋자료는보존한다. 아래는 이전 이력이다.

Draft9 전체 구성·그림 재배치(2026-12-08): 사용자 요청으로 5쪽의 그래프 과밀을 해소하고 본문 전체를 검수했다. `paper/GuardTel Draft9.pdf`는6쪽이며 보호효과 Fig.2는4쪽, 저장량 Fig.3은5쪽, 추가모델 위험 Fig.4는6쪽이다. Fig.1은2쪽, 표I/II는3쪽·III는4쪽·IV는6쪽이다. 각 그림은 첫 설명과 같은/다음쪽이고 placeins FloatBarrier로 결과 float가 한계/결론에 넘어가지 않는다. 결과를 보호효과→강한요약→잔여모델위험→추가생성기/표본진단→서빙비용 순서로 정리하고 CIC 요약결과를 관련 절로 통합했다. 본문 fidelity표는3개archive×3개참조생성기로 압축했고 추가포트폴리오 값은 보충표/근거에 남겼다. 내부진행메모를 제거하고 탐색적/비사설/불일치예산/재현성한계를 유지했다. 수치1063포인터·2588산술·138그림값 동일·84비교값·185출처·보호193파일·12단경계·고립ZIP재빌드를 통과했다. 새학습/질의실행0. 생성기 `scripts/paper_layout_draft9.py`, 검산기 `scripts/verify_paper_draft9.py`, 그림 `paper/figures/build_figures_v9.py`, 입력 `draft9_template.tex`/`draft9_supplement_template.tex`; 원래8은 `paper/archive/draft8_before_redistribution_2026-12-08/`에 보존한다. Supplement4쪽은 선택 근거자료이며 필수 제출물로 확인된 것이 아니다. 공유는 통합브랜치이며 원격main은 현재 PR#3의Draft7(d141535) 상태다. 개인자료/미커밋 이력은 제외한다. 아래는 이전 이력이다.

가독성 수정본 Draft8(2026-12-08): 사용자가 그림 여백과 그림 아래·단 경계의 끊긴 문장을 지적해 전체 조판을 개선했다. `paper/GuardTel Draft8.pdf`는6쪽이며 두 그래프를 위·아래 패널의 Fig.2로 합쳐 실제 인쇄 높이20.1%를 줄였다. Fig.3은 저장량-응답률 그림이다. 축/범례/캡션 중복, 늘어나는 수직 여백을 줄이고, 단 경계 하이픈·한 줄 조각을 방지하며 그림 아래 짧은 문단을 보호했다. 본문10pt·그림8pt이상·IEEE여백/float간격과 실험수치는 유지했다. main.tex의 짧은 설명을 정리했고 핵심/표 수치는 변하지 않았다. 12개 단의 시작/끝을 PDF에서 검사하고 6쪽 전체를 시각검수했다. 수치1063포인터·2588산술·138그림값 동일·66표셀·185출처·보호193파일·3벡터그림·ZIP 고립재생성을 통과했다. 생성기 `scripts/paper_layout_draft8.py`, 검산기 `scripts/verify_paper_draft8.py`, 그림 `paper/figures/build_figures_v8.py`, 입력 `draft8_template.tex`/`draft8_supplement_template.tex`; 원본7은 `paper/archive/draft7_before_layout_2026-12-08/`이다. Supplement4쪽은 별도 선택 근거자료이며 수업 필수라는 확인은 없다. 원격 최신 확인에서 Draft7은 PR#3으로 main(d141535)에 이미 병합되었다. Draft8은 그 main과 동일한 트리를 기준으로 만든 새 개선본이며 통합브랜치에 공유한다. PR API 인증은 여전히 없고 새 PR 병합은 별도 확인해야 한다. 기존 개인자료/미커밋 이력은 보존한다. 아래는 이전 이력이다.

현재 논문 검수본(2026-12-08): 사용자 요청은 IEEE 폰트·저자·공통 소속·본문·그림/표 전체 검수와 commit/push이다. Draft7은 완료 final5seed Draft6의 수치를 그대로 유지한 편집 개정이다. `paper/GuardTel Draft7.pdf`, `GuardTel Draft7 Supplement.pdf`, `GuardTel Draft7 Overleaf.zip`; 입력 템플릿은 `draft7_template.tex`, `draft7_supplement_template.tex`, 저자는 `authors.tex`; 생성기는 `scripts/paper_review_draft7.py`, 검산기는 `scripts/verify_paper_draft7.py`다. 직접 공동 편집할 때는 main.tex/supplement.tex를 수정하고, 빌더 재실행 전 템플릿에 병합해야 한다. 원래 Draft6은 `paper/archive/draft6_before_review_2026-12-08/`에 보존했다. IEEEtran 10pt 기본 서식, 공통 소속 한 번 중앙 배치·도시/우편번호·저자 순서·공동 제1저자 각주, 벡터 그림 Times 호환 8pt 이상·막대 밖 숫자, 한 단 표, 분모·오차 예산·잔여 모델 위험·탐색적 범위·재현 한계를 검수했다. 최신 집계는 `docs/results/paper_cic_five_seed_2026-12-08_v2/`에 공개하며 질의별 정답/원본/가중치/생성은행을 제외했다. 새 실험 없이 완료 집계만 사용하고 동결 실험 코드/보호193파일을 유지했다. 개인 스터디·발표 자료와 기존 개인 README/runbook 이력은 stage하지 않는다. 아래는 이전 이력이다.

- 작성일: 2026-11-08. 사람용 설명은 `12_MASTER_PLAN.md`에 있어요. 단계 ID(P/V/G)는 두 문서가 같아요.
- 이 문서는 Claude가 매 세션 따라야 할 **규칙, 파일 지도, 명령, 합격 기준**이에요. 상태가 바뀌면 3장을 갱신해요.

---

## 1. 세션 시작 체크리스트 (매번)

1. `git status --short`와 `git log --oneline -3`으로 커밋 안 된 작업이 있는지 봐요.
2. `.conda-inference/bin/python -B -m unittest discover -s tests`를 돌려요. 전부 통과해야 하고, 실패하면 다른 일보다 먼저 보고해요.
3. 계약 고정 확인: `python3 -B -S -c "import sys; sys.path.insert(0,'src'); from guardtel.contract import load_contract; load_contract(require_frozen=True)"`
4. 릴리스가 있으면: `.conda-inference/bin/python -B -c "import sys; sys.path.insert(0,'src'); from guardtel.final_guard import verify_release; verify_release('configs/release/release_v1.json')"`
5. 3장의 "다음 작업"을 확인하고, 사용자에게 한국어로 한두 줄 보고하고 시작해요.

## 2. 절대 규칙

### 반드시

- 사용자와는 **한국어**로 소통해요. 계획 문서는 한국어로 처음부터 끝까지 써요.
- 평가 규칙은 `10_EVAL_CONTRACT.md` v1.0과 `configs/evaluation/contract_v1.json`만 따라요.
- 모든 발표 숫자는 파일 경로와 JSON 키로 추적할 수 있어야 해요(`docs/reports/claims.json`, V6).
- 새 코드는 **고정되지 않은 위치**에 둬요: `app/`, `scripts/p4_*`, `scripts/p6_*`, `scripts/v*_*`, `tests/test_app*.py` 등.
- `.conda-inference`에 패키지를 추가할 때는 아래 순서를 지켜요.
  1. `pip freeze > $SCRATCH/constraints.txt`로 현재 버전을 고정해요.
  2. `pip install <pkg> --constraint $SCRATCH/constraints.txt`로 설치해요.
  3. `pip check`를 돌려요.
  4. 보정 dry-run을 다시 돌려 숫자가 동일한지 확인해요.
- 비사설 모델이에요. 모든 산출물에 `privacy_guarantee_claimed: false`와 "PrvTel 논문 수치 재현 아님"을 유지해요.

### 절대 금지

- `configs/evaluation/query_split_v1/final_queries.json`을 실행하거나, 그 쿼리의 정답·특징·추정을 계산하는 일.
  - 예외는 두 가지뿐이에요: 누출 감사의 파싱, 그리고 P5의 `final_guard.load_final_suite` 경로.
- P5(`--suite final`)를 두 번 실행하는 일. `runs/p5/final/`은 한 번만 쓰여요.
- 릴리스 동결 후 고정 파일(4장)을 수정하는 일.
- 결과를 보고 τ, 응답률, 비교 대상, 게이트 후보, 격자, 임계값 규칙을 바꾸는 일.
- 사용자 요청 없이 커밋, 푸시, PR을 하는 일.
- GPU 학습 산출물을 릴리스 경로(`runs/pools/`, `configs/release/`, `examples/development_evaluation/`)에 섞는 일.
- 서빙 코드(`src/guardtel/` 중 오라클이 아닌 모듈, `app/`)가 `guardtel.oracle` 또는 `guardtel.offline`을 import하거나, `data/`·`runs/oracle/`·정답 파일을 여는 일.

## 3. 현재 상태와 다음 작업 (갱신 대상)

최신 Draft6 및5seed 확장 완료(2026-12-08): 사용자 요청 CPU1·2·3과 TITAN PrvTel/TVAE seed48·49 네 학습을 별도 `paper_cic_five_seed_2026-12-08_v2`에서 실행했다. 기존 Main 전역 제한은 변경하지 않고 승인된 GuardTel4개·소유자전체6개·GPU여유2GiB 범위를 공용레지스트리에 예약했다. 모든 기존 동결소스와193보호파일을 보존했다. 세 corpus의 큰histogram 이후 모델추가기여·개별residual보정·기존5seed/CIC추가5seed를 평가하고,864질의×3반복×5경로×3자료의45개 독립GNU-time 자식에서 답변fingerprint/실제RSS/지연시간을 확인했다. 기존3seed로 측정한 seed42 경로는 최종5seed의점·상태동일성을확인한경우에만재사용한다.

새 `paper/GuardTel Draft6.pdf`, `GuardTel Draft6 Supplement.pdf`, `GuardTel Draft6 Overleaf.zip` 및수치/그림/소스재생성검산을 만들었다. 공통소속·이메일·저자순서·공동제1저자를유지하고Draft5는 `paper/archive/draft5_before_draft6_2026-12-08`에보존했다. 최신빌더는 `scripts/paper_write_draft6.py`,검산기는 `scripts/verify_paper_draft6.py`다. 새5seed가새질문/독립네트워크검증이되는것은아니며,강한요약뒤의모델기여와한계를모두보고한다. 현재요청에는새commit/push가없다. 아래는이전이력이다.

추가5seed 및Draft6 진행(2026-12-08): 사용자 요청 CPU1·2·3과 TITAN PrvTel/TVAE seed48·49 네 학습을 tmux `guardtel-cic-five-seed-20261208`, `scripts/paper_cic5_queue.py`에서 실행 중이다. namespace `runs/paper_cic_five_seed_2026-12-08_v2`, 설정은동일이름configs다. 승인된CSE4/소유자전체6/여유2GiB만공용레지스트리에예약하며Main policy/.max_mine는바꾸지않았다. TVAE48/49완료,PrvTel48/49학습중이다. `cpu/previous3seed`의기존모델3자료큰요약잔여분석과45독립프로세스비용측정완료. 새CIC5seed는GPU후자동평가하며기존모델42의점/상태동일성확인후비용측정재사용. `paper_preview/GuardTel Draft6 Preview.pdf`는기존CIC3seed기준의레이아웃미리보기6쪽/보충4쪽이며정식최종이아니다. 1063수치포인터·2588산술·138그림값·겹침0·독립ZIP재컴파일통과. `paper_ready.json`에검증된빌더/벡터그림/검산기를등록했으므로GPU→최종5seedCPU→정식Draft6자동생성이연결돼있다. `paper/GuardTel Draft6.pdf`와ZIP은정식빌드검증후발행되고Draft5는보존된다. 전체324tests=316pass+8skip,193보호파일동일,구final0,자동승격0. 이번요청에는commit/push가없다. controller의v1은실행전상태수정으로보존하고v2만실행했다. 아래는이전이력이다.

최신 동기화 및 계산 완료(2026-12-08): 사용자 요청으로 origin/main을 fast-forward pull하고 로컬 저자·개인 자료 변경을 복원했다. 원격에는 지난 확인 이후 새 팀원 커밋이 없었다. 저자는 Yejun Lee, Sunghyun Choo, Bilol Meliboev, Jungu Kang 순서·개별 이메일·공동제1저자를 유지하며 공통 소속 "Department of Computer Science, Stony Brook University, NY, 11794, USA"를 중앙에 한 번만 표시한다. Draft5 본문6쪽/보충2쪽/PDF·ZIP·검산을 갱신했으며 과학 본문·그림·근거는 기존 스냅샷 그대로다.

추가 실험은 CIC GPU6본학습+2프로파일 및 CPU closeout8단계·24표본은행이 모두 완료했다. 새120배치RNG seed는 겹치지 않지만12고정체크포인트의 표본반복이며 독립학습/독립자료가 아니다. CIC 비어있지 않은774질의·3seed에서 PrvTel 단독coverage/risk70.54/61.36%, grid+both36.26/0.12%, 작은hist43.80/0%다. Histogram 이후 모델추가7개 중1오류이므로 전체오류율이 낮다고 추가모델이 신뢰할 만하다고 주장하지 않는다. 고정 공개격자 확장hist는481.3KiB에서90.31/0%, 엄격계약에서82.17/0%다. 모두 선언된오차기준의 관측값, 새holdout/배포보장/DP/모델필요성 입증이 아니다. 이추가과학결과는 현재Draft5본문에 아직 반영되지 않았다.

공유는 `scripts/paper_cic_gpu_*.py`, `scripts/paper_closeout_*.py`, 새테스트·등록, `scripts/paper_publish_closeout.py`, `docs/results/paper_cic_gpu_2026-12-07_v2`와 `paper_cpu_closeout_2026-12-08_v1`의집계다. Exporter가질의별정답예시를제외하고원본·가중치·생성은행은Git에서제외한다. 동결실험코드/193보호파일 보존, 구final재실행0, 자동모델승격0, 현재GuardTel CPU/GPU대기0이다. Yejun단독author/committer·공동작성자trailer없음으로 기존통합브랜치에commit/push한다. 개인스터디·발표·복구·포스터·smoke는보존하고공유대상에서제외한다. 아래는이전이력이다.

저자 수정(2026-12-07): 사용자 지정 순서 Yejun Lee, Sunghyun Choo, Bilol Meliboev, Jungu Kang 및 각 stonybrook.edu 이메일을 `paper/authors.tex`에 공통화해 본문/보충자료에 반영했다. 소속은 Stony Brook University, Stony Brook, NY, USA이며 네 명 모두 별표와 "All authors contributed equally and share first authorship." 각주를 쓴다. 본문6쪽/보충2쪽/Overleaf ZIP 재생성, 저자 순서·이메일·공동제1저자·ZIP 동기화 검사와 기존 수치 검산을 수행했다. 과학 근거/주장/그림/CSV 해시는 동일하다. 이전 Git fetch 시도는 자동 승인 검토 서비스의 사용량 한도 오류로 실행되지 않았다. 사용자 재요청 후 정상 승인 경로의 원격 확인을 완료했고, Yejun 단독 신원으로 저자 수정의 commit/push를 진행한다. 실험 CPU15/15와 GPU31본학습+5프로파일은 완료·실패0이며 추가 GuardTel 학습은 예약하지 않았다. 아래는 이전 이력이다.

Draft5 공유 요청(2026-12-06): 사용자가 논문 수정 완료 후 commit/push를 명시 승인했다. 공유 범위는 Draft5 본문6쪽·보충2쪽 PDF, Overleaf ZIP·편집tex·벡터그림·재생성/검산코드, 완료CPU11~15 집계와63은행fidelity, Draft4 보관본이다. Yejun 단독 author/committer이며 공동작성자 trailer는 넣지 않는다. 개인 발표·스터디·복구자료와smoke 산출물은 기존 상태로 보존한다. 원본·가중치·생성은행·질의별정답은 별도 의존성이다. 658수치포인터·2,448집계산술·84그림값·171출처해시·고립ZIP재생성 및 컴파일 검증을 통과했다. 아래는 이전 이력이다.

논문 Draft5 갱신(2026-12-06): 사용자 요청으로 완료 CPU1~15/GPU 포트폴리오를 반영했다. `paper/GuardTel Draft5.pdf`, `GuardTel Draft5 Supplement.pdf`, `GuardTel Draft5 Overleaf.zip`; 생성기 `scripts/paper_write_draft5.py`, 검산기 `scripts/verify_paper_draft5.py`, 템플릿 `paper/draft5_template.tex`, 그림생성기 `paper/figures/build_figures_v5.py`다. Draft4 원본은 `paper/archive/draft4_2026-12-06`에 보존한다. 새2,754질의/평가864/비어있지않은684·15문맥(각2archive),18등록설정,강한hist이후모델추가/규제·CTGAN·용량,독립63은행fidelity,정제요약저장량,제3출처CIC의요약전용339/774를명시했다. 1MiB상한의실제요약642.7/665.1KiB,새질의coverage96.05/94.30%,허용오차내관측심각오류0이다. 5%경험보정목표는보장이아니며model추가위험을별도보고한다. CPU재표본18은행은쌍마다5배치중4RNGseed공유로독립반복이아니고CI확대근거에서제외했다. 표본/질문/모델추론재실행없이완료집계만사용,동결코드/보호193파일보존. 공개집계는완료15단계스냅샷으로갱신했다. 저자·소속/학회상한과팀독립검토는남는다. 이번사용자요청은논문수정이며새commit/push는하지않는다. 아래는이전이력이다.

CPU 후속 큐 공유(2026-12-06): 사용자 지정 CPU1~15를 `scripts/paper_cpu_extension_{common,queue,worker}.py`와 `configs/paper_cpu_extension_2026-12-06_v1`에 등록했다. 18개 설정, 기존7,776질의 정렬 비교와 새2,754개 공개상수 스트레스질의(상위문맥별 보정/평가 분리)다. 1개 직렬 작업/BLAS2스레드/Torch1스레드, GPU비활성, 실패1회재시도, 완료결과 재사용, 의존실패 표기를 적용했다. 실시간 상태는 `runs/paper_cpu_extension_2026-12-06_v1/state.json`; 공유 집계는 `scripts/paper_cpu_extension_publish.py`로 `docs/results/paper_cpu_extension_2026-12-06_v1`에 완료단계만 스냅샷으로 내보낸다. 스냅샷 시점과 전체완료 여부를 구분한다. 새 원본·가중치·생성은행·질의별정답·smoke는 Git에서 제외한다. 동결 코드15개와 보호193파일은 실행 중 수정하지 않는다. 추가GPU는 CPU 결과 검토 후 판단하며 자동제출하지 않는다. 관련17테스트와 소규모 연결시험을 통과했다. 사용자 요청으로 이 큐와 아래 GPU 코드/완료 집계를 Yejun 단독 신원으로 통합브랜치에 공유한다. 개인 발표/스터디/포스터 변경은 보존한다. 아래는 이전 이력이다.

GPU 제출 배치 완료(2026-12-06): 로컬/원격의 본학습31+프로파일5 및 생성은행/독립 CPU 평가가 완료됐다. `scripts/submission_gpu_{queue,worker,evaluate}.py`, 등록설정, `docs/results/paper_submission_2026-12-05`의 완료집계를 공유한다. 서로 다른 환경의 통제군을 혼합하지 않으며 400epoch 궤적은 beta 스케줄과 best-so-far 체크포인트의 영향이 있어 순수 epoch 효과로 주장하지 않는다. Draft4에는 이 최신 전체 GPU 포트폴리오와 진행 중 CPU 후속 결과가 아직 반영되지 않았다. 아래는 이전 이력이다.

Draft4 논문 공유(2026-12-05): 사용자가 최신 논문 commit/push를 명시 승인했다. 공유 대상은 Draft4/Compact PDF·Overleaf ZIP·LaTeX·벡터그림·집계/출처 검산과 관련 CPU 구현·테스트·등록이다. 작성자/committer는 기존 Yejun 단독이며 공동작성자 trailer는 추가하지 않는다. 통합 브랜치 `yejun/team-integration-2026-11-21`로 공유한다. 개인 발표/스터디/포스터 자료와 진행 중 GPU 대기열 구현은 이번 논문 커밋 범위에 포함하지 않는다. 원본·가중치·생성은행·질의별 채점표는 별도 의존성이다. 아래는 이전 이력이다.

Draft4 compact 레이아웃(2026-12-05): 사용자 피드백으로 그림3개 내부·외부여백,노드/행간격,중복축제목,캡션간격만축소했다. 실제본문폭환산그림높이는구조도32.4%/coverage25.2%/추가모델risk30.6%감소, 폰트최소7.5pt유지, 겹침·화살표충돌·잘림0이다. 두결과그림이5쪽에함께배치된다. 기존6쪽Draft4 canonicalPDF/ZIP도갱신했고 명확한새이름 `paper/GuardTel Draft4 Compact.pdf`, `paper/GuardTel Draft4 Compact Overleaf.zip`을제공했다. 원본은 `paper/archive/draft4_before_compact_2026-12-05`에보존. `--reuse-evidence`로재조판했으며 원래JSON/CSV SHA동일, 캡션간격3개명령을제외한main.tex전체동일을검증했다. 109수치/22그래프행,별도ZIP컴파일동일성/6쪽렌더검사통과. `runs/paper_draft4_2026-12-05/compact_revision.json`참고. 데이터·실험·학습큐변경이나commit/push없음. 아래는이전이력이다.

논문 Draft4 개정(2026-12-05): 사용자 요청으로 `paper/GuardTel Draft4.pdf`(IEEE conference 6쪽), `paper/GuardTel Draft4 Overleaf.zip`, `paper/main.tex`를 작성했다. 새 CPU 조건부 histogram/기본grid/동일PrvTel+TVAE·Copula verifier/엄격오차/완료된 원격3seed규제비교를 통합했다. 새31개GPU학습의 미채점 결과는 제외한다. 비어있지않은 최종질의는UNSW270/2문맥,ToN540/6문맥으로 적어 일반화/유의성 주장을 제한한다. 그림3개(오프라인·서빙·평가경계,응답률+심각오류누적막대,모델추가답변오류율)는 벡터PDF+편집SVG, `paper/figures/build_figures_v4.py`, JSON/CSV 데이터로 재생성한다. renderer 기반 글자·상자·화살표충돌0/잘림0, 6쪽렌더시각검사, 109숫자근거/22그래프행·전체원본집계SHA/참조·폰트검증, ZIP별도폴더컴파일텍스트일치 통과. `paper/results/draft4_validation.json` 및 `runs/paper_draft4_2026-12-05/delivered_artifacts.json` 참고. 이전113024KiB일률RSS는 Python부모고수위기록이계승된측정이라 보존하고 `scripts/paper_resource_v2.py`의GNU-time독립실행24회(3반복×4서빙경로×2자료)로 교정했다. 논문표는 이재측정값만사용, object-load/전체processpeak/공유host부하·저장비용제외항목을 명시한다. Draft3는 `paper/archive/draft3_2026-12-05`에 보존. 편집기는 `scripts/paper_write_draft4.py`, 검산 `scripts/verify_paper_draft4.py`이며 main.tex인간수정시해시가다르면재생성거부한다. 저자·소속·학회페이지제한은미확정. 시작전체302tests=294pass+8skip, 보호파일동일, 구final추론0, 학습큐변경0, 이번commit/push없음. 아래는 이전 이력이다.

제출 보완 실행(2026-12-05 17:04 KST): 사용자 지정 CPU1·2·3→11·12·13→18·19·23·35→37·38·42·43·44의 계산과 검산을 `runs/paper_submission_cpu_2026-12-05` 및 `runs/paper_submission_audit_2026-12-05`에서 완료했다. 새7,776질의/평가1,656/11상위문맥, 두 데이터셋 각5반복이며 기존 소진 최종은 실행하지 않았다. SUM 필드/uint64 검사·전역극값 clipping·조건부 비어있지 않음 검증은 새버전 모듈에만 추가했다. 기본 grid의 비어있지 않은 질문 응답률52.22%(UNSW)/66.67%(ToN) 대비 조건부 histogram 비교군71.11%/93.89%, 심각오류0이다. 저장51,775B/55,825B로64KiB에 이미 맞아 모든 예산점이 같은 산출물을 고른다. 엄격ρ.1+축소절대하한 재보증은57.78%/82.78%, 심각오류0. 모든0은 해당오차계약의 관측값이며 정확일치/배포보장이 아니다. 모델 필요성을 선험 주장하지 않는다. 구간11,520·수식5,000·인증5,625검사, 손상5종/경계차단3종,3회씩48개 latency/RSS 실행, 고립폴더512답변133,419B재현ZIP 통과. 주장 JSON-pointer 검산과 IEEE/참고문헌 점검 완료. Draft3는 이새CPU결과를 아직 반영하지 않았고 저자·학회·페이지상한 확정은 남는다. 새 계획문서 없이 사용자에게 텍스트로 설명한다.

GPU 자동 큐는 tmux `guardtel-submission-local-20261205`, `guardtel-submission-remote-20261205`, 코드 `scripts/submission_gpu_{queue,worker,evaluate}.py`다. 본학습31+사전점검5등록(로컬18/원격18). 로컬최대4프로세스+Main공용admission gate유지, 원격rtx2080별칭의 실제TITAN RTX최대4/GuardTel합계4GiB. 로컬: hidden256/1024·diagonalVAE·400epoch고정beta궤적50/100/200/400저장·CTGAN 각3seeds. 원격: 규제10/0추가48/49, 연속/범주항개별제거·계수1/3각42/43/44. 선행원격규제10/0각3seed는완료. 서로다른torch환경끼리손실효과를혼동하지 않는다. 12월8일정오 KST 전CPU검산2시간을확보하지못하는새작업은건너뛴다. 학습→은행생성→새고정질의평가 자동연결, 자동모델승격없음. 현재상태는 `runs/paper_submission_gpu_2026-12-05/{local,remote}/state.json`. 공개집계/재현ZIP자동갱신 tmux `guardtel-submission-publish-20261205`, `scripts/submission_publish.py --wait`; Git commit/push는 이번 요청에 포함되지 않아 하지 않았다. 새소스·테스트·프로토콜은 파일해시로 동결했으므로 직접수정/동일경로재실행 금지, 오류시원래시도보존후버전복구. 아래는 이전 이력이다.

논문 실험 공유 업데이트(2026-12-05): 사용자 요청으로 CPU 보정 질문 확대와 원격 GPU 규제 제거 비교를 실행하고 현재 논문·실험 업데이트를 Yejun 단독 Git 신원으로 commit/push한다. CPU는 새7,776질의(보정6,120/평가1,656)를52상위문맥(41/11)으로 분리하고20/50/100% 보정량을 동일 평가에서 비교했다. 원래 모델·5%경험위험목표·최소20응답/5문맥 규칙은 보존했다. 전체 보정에서 UNSW 추가34건/부적절1건(빈부분집합에숫자), ToN 추가18건/심각오류2건으로 경험적5%목표의 평가위험 보장은 성립하지 않는다. 직전 ToN학습5+5와 두 데이터셋 새질의 비교도 완료했으며 논문Draft3와docs/results/paper_2026-12-05에 집계를 공개한다. 코드·등록·검산·실패기록을 보존하고 원본·가중치·생성은행·질의별정답은 Git에서 제외한다.

원격 GPU는 사용자 지정rtx2080별칭(bcl-lurker)의 실제TITAN RTX에서2개동시로 실행 중이다. 기존PyTorch2.1.2와 로컬2.5.1의 차이를 통제하려고 동일 원격환경에서규제10/0각3seeds42/43/44,200epochs를 재학습한다. 초기텐서·부호화입력·함수AST동일성을 확인하며2epoch시험2개가 통과했다. 자동수집→동일CPU생성→새고정질의평가를 연결했다. 진행중 상태를 완료 결과로 쓰지 않으며 기본 데모·보호193파일·이미 소진된 구최종세트는 보존한다. 아래는 이전 이력이다.

Witness 선택 통합 완료(2026-12-02): 사용자 승인으로 `sunghyun/final` c011dcb를 병합했다. 기본hybrid 유지, witness는메뉴/`/mode witness`,복귀`/mode hybrid`다. 수치K8/K9함수·상수는upstream AST동일이다. zero는3개이상계산가능·사용추정값허용범위·중앙값0이며 네개정확한0/원본0확정이아니다. 과거생성280·평가255·표시165(미확정13포함)·오류16=9.7%;165/255=64.7%,165/280=58.9%다. 현재chat은미확정을ABSTAIN하므로과거표시정책과다르며,estimate-relative기준을팀truth-relative144/576과직접비교하지않는다. verdict20k·표시100k×5는새100k검증이아니다. generated asset4개해시검증과groupby명시보류를추가했다.237tests=229pass+8skip,공개HTTP4건·EN/KOChromium·메뉴/명령전환·raw기본접힘·worker금지접근0확인.193보호파일/계약동일,기존누락3보존,newfinal/GPU/Gemini0.근거`docs/results/witness_integration_2026-12-01/`.Jungu가미팅에서시연을선택한다.개인스터디가이드와무관파일은이번공유에서제외한다.아래는이전이력이다.

최종발표 v2(2026-12-01): 사용자가 소개→전체통계→중간점검후개발→전체아키텍처→데모→결론 순서와 담당을 다시 명확히 지정했다. `scripts/build_final_presentation_v2.py`가 보존된 v1 drawing helper를 재사용하여 `docs/final_presentation_2026-12-01/GuardTel_Final_Presentation_v2.pptx`와PDF를 만든다.14장,EN본문+EN/KO노트,계획14분(데모4분)+여유1분이다.1–2Bilol소개,3–5Bilol통계,6–9Yejun개발,10–12Sunghyun아키텍처,13JunguLive Demo,14BilolConclusion이다. 실제chat CPU에공개예시6개만실행해MODEL(TCP),SUMMARY(UDP),ABSTAIN(port443 SUM)을기록했다. 원본·정답·Gemini요청0이며오류율벤치마크가아니다. 통계는과거동결final144(3seed평균)와별도fine요약final576을명확히분리하고채팅추가규칙의미재평가를명시했다. Gemini는선택적입력query planning,최종출력은템플릿,PrvTel생성은offline·live는저장표조회라는실제코드를반영했다.25claims검증과실제LibreOffice PPTX→PDF의14장텍스트누락/화면밖shape/ENKO노트 검사를통과했다. 검증은deck_validation.json,수치는claims.json,실제예시는demo_examples.json이며v1원본과모델/백엔드는보존했다. 이번수정에새final실행·학습은없다. 아래는이전이력이다.

발표 준비 및 팀 데모 병합(2026-11-30–12-01): 사용자 명시 순서에 따라 Bilol 선택 통합을 `119730d`로 commit/push했다(Yejun 단독 author/committer, coauthor trailer 없음). `git pull --ff-only origin yejun/team-integration-2026-11-21`로 현재화한 뒤 `origin/jungu/chatbot`의 c64da2c/a626cfa를 검사하고 26개 추가 파일을 충돌 없이 병합했다. 병합 커밋은 `54d5db8`, 병합 후 전체220 tests=212pass+8skip다. `origin/sunghyun/dev`는44872fa를 별도 `team_workspaces/sunghyun-latest`에 확보했다. Jungu 데모의 `app/chat/nlq`는 해당 Sunghyun 파서의 주석·상대 import만 바꾼 포팅임을 확인했다. 별도 graded 연구 파일이나 보류 중인 `jungu/v2-eval`은 통합하지 않는다. 기존 본체·고정 소스·이미 소진된 최종 세트는 보존한다.

PPTX 초안은 `docs/final_presentation_2026-11-30/GuardTel_Final_Team_Draft.pptx`이며 영어 본문·EN/KO 노트·담당자·근거·시간을 포함한다. 사용자 확정: 데모 포함15분 상한, 데모 전환 슬라이드 표시, 마지막Conclusion. 실제 구성14장, 계획14분(데모4분)+여유1분이다. 13장이 Jungu Live Demo,14장이 Bilol Conclusion이며 나머지 역할 순서는 요청대로다. 별도 `/tmp/guard-final-deck-20261130` 도구 환경과 `/tmp/guard-final-lo-20261130`의 추출 전용 LibreOffice를 사용했으며 프로젝트 환경/시스템 설치를 변경하지 않았다. 실제 PPTX→PDF14페이지를 렌더링하고 텍스트 누락·화면 밖 shape·source claims23개를 검사했다. `scripts/check_chat_for_presentation.py`는 --no-llm 임시 owned 서버를 띄워 실제 HTTP4건과 EN/KO Chromium 화면을 확인하고 서버를 종료했다. 실제 Gemini 검증은 하지 않았으며 요청0이다. 화면은 assets/chat_demo*.png, 검증은 chat_verification/deck_validation.json, 생성기는 scripts/build_final_presentation.py다. 직접 수정한 PPTX를 보호하려고 generator는 명시 --replace-generated 없이 기존 파일을 거부한다. 채팅의 zero-support 추가 규칙과 과거 평가 정책을 구분한다. 이 자료와 데모 병합을 현재 공유 브랜치에 함께 푸시한다. 아래는 이전 이력이다.

Bilol 선택 통합 완료(2026-11-30): 사용자가 실제 구현 적용을 요청해 두 브랜치에서 서빙 가능한 코드를 별도 `app/bilol_vendor/`로 가져왔다. `UPSTREAM.json`에 branch/commit/source/published SHA와 함수 SHA를 기록했고 원본과 byte/function body 일치를 확인했다. Calibration의 query/feature/gating/retained_evidence 및 saved_zero_consensus 함수가 현재 보관 은행에 연결된다. Query-workload는 structural coverage 함수만 사용하며 원래 CIDDS category·clipping·private 실험은 적용하지 않는다. 원래 코드·가중치·웹 데모·기본 정책은 보존했다. `scripts/bilol_backend.py --policy bilol_fine --text 'count where PROTOCOL = 6'`은 공통 response-v1 JSON-lines이고 요청의 truth/labels·정책변경을 거부한다. 실행 시 raw/evaluator/final 접근과 oracle/offline import를 차단한다. 이 경계는 Python 감사훅이며 OS 샌드박스가 아니다.

`artifacts/integration/bilol_v1`의 139,410B coarse binary는 100k 원본의 비사설 집계다. `build_bilol_bundle.py`만 offline 준비에서 raw를 읽고 serving은 coarse/fine·보관 표본/참조만 읽는다. `runs/bilol_integration_2026-11-30/manifest.json`으로 새 source/정책/질의를 고정한 뒤 native/backoff × 3 seeds·기존 exploratory tuning 810 + mixed 1,024를 실행했다. 6 case 모두 예측을 봉인한 후 parent가 기존 labels를 열었다. 66,024결정·22,008구간·193보호파일의 stdlib 독립 검산을 통과했고 원래 3개 누락은 보존했다. 새 final실행 0 / GPU학습 0 / 임계값재보정 0 / 자동승격 0이다. Mixed의 fine 978/1,024·오류 0에 비해 backoff의 fine+Bilol은 seeds 42/43/44가 1,007/1,001/1,001·오류 8/12/5였다. 실험용 전이 Gate를 기본 정책으로 바꾸지 않는다. 원래 5×4,096/20k와 현재 20×20,000/100k가 다르며 오류 규칙도 원래 Bilol 결과와 섞지 않는다. 전체 203 tests = 195 pass + 8 skip이다. 보호된 source/manifest는 후속 변경 시 새 버전을 만든다. 공개 근거는 `docs/results/bilol_integration_2026-11-30/`, 별도 수치 claims는 `claims_bilol_integration_2026-11-30.json`에 있다. 기존 consumed final·과거 실험·다른 팀 코드는 건드리지 않았다. 사용자가 2026-11-30 이번 통합의 commit/push를 명시했으며 Yejun 단독 author/committer로 공유한다. 아래는 이전 이력이다.

팀 공유 준비(2026-11-28):사용자가 이번 변경의commit/push를명시했고,author/committer는기존Git신원Yejun만사용하며Co-authored-by trailer를넣지않도록요청했다. 대상은공유브랜치 `yejun/team-integration-2026-11-21`의새코드·테스트·공개질의·진단근거다. `docs/results/guard_automation_2026-11-27/`와 `docs/results/guard_followup_2026-11-28/`에완료JSON·일부스크린샷49개와publication해시목록을복사했다. `scripts/publish_guard_evidence.py --verify`는raw/local runs 없이Python stdlib로공유본검증이가능하다. 원래실험재실행은로컬의고정입력이필요하다. Raw/생성은행/신경망가중치/브라우저설치·환경과별도제안서/포스터작업은이번커밋에포함하지않는다. Clean staged source+고정upstream/기존Python환경에서도194tests=186pass+8skip,증거스냅샷검증통과했다. `claims_guard_followup_2026-11-28.json`의40개독립scope수치를검증했다. 원격fetch에서Sunghyun의새44872fa(nlq2자연어IR/knowledge-anchor)커밋을발견했으며현재공유브랜치와원격의기존HEAD는동일하다. 새팀코드통합은후속작업이다.

추가 진단1–4 완료(2026-11-28):`runs/guard_followup_2026-11-28/`의 state/report는 completed다. 새GPU 학습0,새final실행0,원래/직전 실험 입력·소스 보호 해시 동일이다.1번은backoff/independent/joint×3seeds의 conditional/mixed 검증에서 G2·구간폭·기존위험모델·support의 AUC/cluster-bootstrap500회/risk–coverage를 분석했다. 동점 점수는 함께 승인하며 사후 정답 선택은 평가용 상한으로만 쓴다. 기존backoff의조건부검증은 요약276/788 응답,사후 최적선택 추가241–298건(총coverage65.61–72.84%)이 있으나 온라인 안전 Gate로 달성한 성능이 아니다.

2번은 raw/정답 접근을 차단한 child에서 요약서비스의 실제 응답·보류를10/25/50% 오차요구에 맞춰 다시 계산했다. 기존 절대하한을 유지했다. fine의혼합검증은906/1024(88.48%),952/1024(92.97%),978/1024(95.51%)에 응답하고각각심각오류0이다. 원래주계약은변경하지 않았다.3번은 저장된400k표본×9구성과 원래100k의 꼬리질량·조건조합·평균편향·tuning 최악SUM20건을 분해했다. joint seed42는상위1%가byte질량69.79%,학습에없는protocol/port조합이byte질량91.60%다. 이는원인후보의집중위치이지 인과 입증이나 새clipping모델 성능이 아니다. 새GPU 작업을자동등록하지 않았다.

4번은 별도 /tmp 환경의 Playwright/Chromium159에서 기존공개 hybrid 데모를실제렌더링하여EN/KO·세결정·입력거부·worker손실·서버재시작·모바일/데스크톱23검사를 통과했다. 오류때직전숫자가남는UX문제를발견해원래소스를보존한 `scripts/serve_checked_demo.py --port 8881` 별도실행기를추가했다. 새요청시숫자/판단강조/근거를지우고5xx시연결불가를표시하며5개실제브라우저회귀검사통과다. 기존8880데모는교체하지 않았다. 이브라우저검사는기존100k hybrid용이며새fine요약의UI통합을주장하지 않는다. screenshots/trace는stage4/에있다. 독립검산144AUC/17906곡선점/16308정책결정/9꼬리목록·실제브라우저28검사통과,전체194tests=186pass+8skip이다. 완료근거는completion_evidence.json,검산은independent_verification.json에있다. 아래는이전실험이력이다.

순차 보강 전체 완료 확인(2026-11-28):CPU1–8,GPU9–11,후속 독립검산 모두 완료했다. state.json completed 시각은2026-11-28 03:50:10 KST이며 해당 실험 프로세스는 남아 있지 않다.9번은0.226% tuning 개선으로 반복 제외,10번은pilot 조건을 통과해11번에서seeds43/44까지 끝냈다. 출력 head8개(대조군 포함)×30epochs이며 VAE 본체 재학습은 없다. 혼합검증에서 joint의 새 independent 대조군 대비 SUM NAE 변화는seed42 -65.784%,43 +10.391%,44 -12.398%다. 세 seed 평균 joint0.25328165,기존 backoff0.09784946으로 신규가약2.59배 크며 모든seed에서 기존 backoff보다 불리하다. 신규 모델을 승격하지 않는다. 상세 파생 수치·입력 해시는 runs/guard_automation_2026-11-27/completion_analysis_2026-11-28.json에 보존했다.

CPU Gate18그룹 채택0,fine synopsis 혼합검증978/1024 응답·기존50%상대오차/절대하한 기준 심각오류0이다. 같은 고정 응답을10% 기준으로 보면46/978(4.703%)이며 정확 일치 보장이 아니다. workload-aware grid는 조건부검증 개선과 혼합검증 악화가 함께 있어 자동 채택하지 않았다. 새 dependency/HTTP 검증 통과,실제 브라우저 렌더링은검증하지 않았다. 최신190tests=182pass+8skip,CPU324지표와 GPU192정책/32raw지표 독립검산 통과,보호 파일·소스·가중치 해시 동일,기존 release3누락 상태 유지다. 새 final 실행0이다. 추가 GPU를 자동 등록하지 않으며 다음 작업은 기존 방법과 신규 실험의 적용범위·한계를 발표와 데모에 반영하는 것이다. 아래 내용은 진행 당시의 기록이다.

큐 재개 확인(2026-11-28):9번과10번 seed42의 GPU 학습은 모두30epochs 완료했으나 원래 controller는10번 생성 중 native 숫자 필드의 소규모 반올림 차이를 bitwise replay 실패로 처리해 멈췄다. 실패 로그·원래 소스·기존 가중치는 보존했다. `scripts/guard_auto_generate_v2.py`는 같은 adapter/RNG로 latent feature를 캡처하고, categorical 일치와 numeric `1+32*float32_epsilon*abs(retained)` 이내 재현을 검사한다. 이는 bitwise latent/수치 재현 보장이 아니다. 출력의 비대상 필드는 기존 은행에서 그대로 가져와 bitwise 보존한다. 새 roundoff 진단도 실험 지표나 채택 규칙은 변경하지 않는다. 새 후속 소스·기존 학습 가중치를 `runs/guard_automation_2026-11-27/resume_2026-11-28/manifest.json`에 고정했다.

9번은 tuning SUM NAE0.1654334454→0.1650594448(0.226%감소)로10% 조건 미달이다.10번은 새 matched independent 대조군2.0297569112→joint0.7041797109(65.307%감소),raw 심각오류621→597/810로 반복 조건을 통과했다. 다만 기존 backoff seed42의 같은 tuning SUM NAE0.1654319739보다 나쁘므로 기존 방법 대비 개선으로 주장하거나 자동 채택하지 않는다. `scripts/resume_guard_automation.py`가11번의10번 구성 seeds43→44를 GPU 한 작업씩 실행 중이다. 최신 상태는 기존 `state.json` 또는 resume/state.json에서 확인한다. tmux `guardtel-auto-resume-20261128`, controller PID3615021이다. 독립검산 `scripts/verify_guard_gpu_completion.py --wait`는 tmux `guardtel-gpu-verify-20261128`에서 완료 보고서를 기다렸다가 실행한다. 현재 pilot96개 정책지표·16개raw지표 검산 통과,190tests=182pass+8skip이다. 전체 큐 완료로 오해하지 않는다. 재학습 없이 seed42를 재사용했으며 final 실행0,원래47동결파일 중 기존44동일/3누락 상태도 유지한다. 아래 기록은 당시 상태다.

사용자 승인 순차 보강 큐(2026-11-27): `runs/guard_automation_2026-11-27/`의 CPU1–8이 completed다. 새 질의3400개/1700그룹, tuning/calibration/conditional-validation의 COUNT·SUM별 fine 보류 사례256개씩을 확보했다. metadata-only 최초300개 목표 미달은 `_initial_cluster_quota` 경로에 보존했고, 정답 계산 전에256개로 조정했다. tuning에서 정한 단일 cutoff를 calibration에서 검사했으며18그룹 중 채택0이다. Mixed validation에서 fine은978/1024,conditional validation에서276/788에 응답하고 심각 오류0이다. workload-aware global grid는 같은17337B 예산에서17207B medium_16을 tuning만으로 선택했지만 mixed894/1024,conditional342/788로 상충하므로 자동 승격하지 않았다. 추가6개 기존 모델·고정 가중치의3RNG 반복·오차분포·새 dependency 설치와 실제HTTP 검증도 완료했다. 새환경은 별도 venv이며 기존 환경을 수정하지 않았다. 브라우저 렌더링 검증은 하지 않았다.

자동 controller는 `scripts/run_guard_automation.py --status`, tmux `guardtel-auto-20261127`, PID2876515다. 현재 상태는 반드시 state.json으로 확인한다. CPU 완료 후 tuning 진단이9·10번 기준을 만족해서9번 GPU matched SUM-loss/continued-NLL pilot(seed42)이 시작됐다. 이후10번 matched joint/independent pilot, 그리고 tuning에서 SUM오차10% 이상 감소·심각오류 비증가·정상답변 비감소를 모두 만족한 방법만11번 seeds43/44 반복으로 연결된다. GPU는 한 프로세스씩, 자원 상한 없음, 공유GPU 시작 여유1GiB만 확인하며 다른 작업은 중단하지 않는다. source/설계는 controller_manifest.json에 고정했다. 완료·실패 경로를 덮어쓰거나 같은 controller를 중복 실행하지 않는다. 기술 실패시 로그·부분 산출물을 보존하고 재개 경로를 명시한다. 새 final 실행0, 과거 final·원래 동결 파일 유지. 186tests=178pass+8skip(샌드박스 localhost 포함), 저장 결과324지표 독립검사 통과. 아래 기록은 이전 실험 이력이다.

최신4단계 보강 완료(2026-11-27): `runs/guard_refinement_2026-11-27/state.json`은 completed다. 구간 projection/veto, 집계별 위험 보정, cost-matched adaptive boxes/global grids, 새 최종576개를 모두 완료했다. 개발576·보정2048·최종576,1600predicate groups,두 모델구성×3seeds로19,200회 모델질의 실행이다. 모델·요약·집계별72개 임계값 그룹은 empirical5%/multiplicity-adjusted binomial10% 기준을 통과한 것이0개다. Fine synopsis의 보류 표본 COUNT61/SUM52는0오류라도 필요한91개보다 작다. CP는교환가능그룹 가정의 screening diagnostic이며 배포보장 아님. Group disjointness도 의미·통계 독립성 보장 아님.

선택은 개발에만 기반했고 primary=public_fine, primary_model_extension=None이다. Fine이 새 public288/288,midpoint257/288에 응답해 심각 오류0. 일부 근삿값이며 원래τ50%와 절대하한을 유지한다. 중간요약+backoff의 projection은 pooledcoverage87.27% 고정에서risk6.03→4.38%,veto는acceptable1417건을 유지하고bad91→54로 감소했다. 사전 지정 비교군이며 시험후 승격 없음. Adaptive484boxes9014B는 저장예산 내이나 coverage38.89%/46.88%로 낮아 선택하지 않았다. 두 adaptive budget은동일물이다. Export는 artifacts/research/guard_refinement_v1.zip(32281B), 기존Python/NumPy·고립 소스트리 공개6예시 재현 통과. 새dependency설치는검증안함. 새CLI scripts/refined_backend.py, 기존demo유지.178tests=171pass+7skip. 독립768metrics/576000decisions/115200bounds통과. 새92claims prefix refine2026. HTML docs/results/guard_refinement_2026-11-27/overview.html.

`final/consumed.json`이 있으므로 이번 새576개를 다시 실행하거나 consumed를 지우지 않는다. `run_guard_refinement.py`는 기존실행/정의폴더를 거부하며 `package_guard_refinement.py`는 기존export를 보존한다. `verify_guard_refinement.py`는 저장 예측·정답만 검사하고 추론을 재실행하지 않는다. 실험코드도 manifest로해시고정했으므로 후속 구현은 이전소스를 보존한 새버전/경로로 한다. 원래47동결파일·과거final은유지,사전누락3파일은그대로다. 이번GPU학습0. 아래는 이전 상태 기록이다.

팀 공유(2026-11-27): 사용자가 commit/push를 명시 지시했다. 공유 브랜치는 `yejun/team-integration-2026-11-21`이며 원래 main과 동결 파일은 유지한다. 공통 백엔드와 기존 통합 의존 코드, 공개 서빙/요약 보관 데이터, 실험 근거, 중간점검 자료를 포함한다. raw·학습 runs·별도 poster 작업은 로컬에 보존한다. 아래 commit/push 없음 기록은 당시 이력이다.

최신 CPU 보강 완료(2026-11-27): 사용자 요청3작업 전부 완료. 공통 인터페이스 `app/backend_api.py`, 감사훅 worker `scripts/backend_worker.py`를 추가했다. `python -B scripts/backend_worker.py --mode summary --text 'count where PROTOCOL = 6'` 또는 JSON-lines로 사용한다. 기존 hybrid, 선택된 medium 요약, 실험용 summary_then_g2를 지원한다. 모델 답변에 요약 보증을 전이하지 않는다. 기존 live demo는 유지한다. 새 추가 실험은 `runs/team_strengthening_2026-11-27/`의 manifest/state/report/verification에 있다. 기존 가중치로 어휘 밖 행만 보정한2후보와 원래3비교군을3seeds·개발/보정/스트레스 각144개에서6,480회 평가했다. GPU학습0·최종실행0. 새 보정은 알려진 조건과 비바이트 필드를 보존하고 두 후보의OOV표본이 동일함을 검증했다. 기존context/unconditional의 예측·판단을 재현했다. 모든 예측 commitment 후에만 raw 평가를 했다. 완료 폴더를 덮어쓰거나 실행기를 다시 돌리지 않는다.

개발 평균 context_backoff coverage80.79%/risk10.25%, 기존context80.56%/11.87%; SUM NAE0.410920→0.113223(-72.45%)는seed42가 주도한다. 원래 생성 표본 대비seed44는 악화한다. 전체 비조건부 보정은84.72%/13.55%로 응답이 늘며 위험도 높아진다. 스트레스의context_backoff 위험35.59%, medium요약에 추가한 답변 위험은개발17.19%·스트레스28.79%다. 정밀 요약은개발에 이미 전부 응답하므로 모델 추가 기여0. 자동 승격 없음, 새 최종 결과나 모델 우수성 주장 없음. 168테스트 중161통과·7건너뜀. 독립 검사405지표·19,440API·19,440구간 통과. `scripts/verify_team_strengthening.py`는 저장 결과만 재계산하며 추론하지 않는다. 발표 근거50개는 `scripts/v6_claims_check.py --id-prefix strength2026.`로 확인한다. source/data는 로컬 변경이며 commit/push 없음. 아래는 이전 상태 기록이다.

최신 추가 개선 완료(2026-11-26): 사용자 요청1–6을 전부 수행했다. `runs/team_research_2026-11-26/`의 manifest/selection/fresh_final/report/verification을 확인한다. 단순 정책8종·생성 풀 크기4종×3seeds·비사설 joint-grid3종을 개발 비교했고 medium을 사전 기준으로 선택했다. 새 in-grid144/off-grid144를 한 번 평가했다: 기존 hybrid 평균 coverage/risk74.31%/16.47%,73.61%/35.18%; medium84.03%/0%,63.89%/0%; 사전 fine 비교군100%/0%,86.11%/0%. 심각 오류0은 정확 일치가 아니며 공개 질의 계열·비사설 조건이다. Fine의 시험 후 승격 없음. 기존 final144는 재실행하지 않았다. `fresh_final/consumed.json`이 있으므로 새288개도 재실행하거나 consumed를 삭제하지 않는다. `run_team_research_extension.py final`을 다시 실행하지 않는다. 추가 GPU 학습 없음. 원래 live demo는 변경하지 않는다.

결과 HTML은 `docs/results/team_research_2026-11-26/overview.html`, 근거는 같은 폴더 evidence.json이다. 팀원12방법의4평가 조건은 `team_evidence.json`에 분리했다. medium의 소스·데이터ZIP은 `artifacts/research/general_summary_v1.zip`(19,053B), 원본·가중치 없이 별도 폴더 공개 예시6개 재현 통과다. 기존 Python/NumPy를 사용했으며 새 설치는 검증하지 않았다. 패키징 스크립트는 기존 export 덮어쓰기를 거부하므로 재실행할 필요 없다. 전체161테스트:154통과·7건너뜀·실패0. research2026.20claims와 team2026.20claims를 별도 검증했고 저장 예측7,776건의 최종 오류 판정을 추론 재실행 없이 독립 확인했다. 기존47동결파일 중 존재44개는 동일, 사전 누락3개는 보존, 과거14claim은 누락 보고서로 전체 검증 불가 상태다. 커밋/push 없음. 아래 기록은 당시 상태이며 계획 설명은 사용자 선호대로 대화로 한다.

최신 확인(2026-11-26): 자동 실험1/2/3 모두 completed, 9개 모델 각200epochs와 CPU 평가가 완료됐다. 6seed 개발 평균 통합81.37% coverage/11.81% risk, 별도100k 표본81.25%/11.70%, log-standard90.05%/24.95%다. 마지막 전처리는 채택하지 않고 기존 최종 후보·결과를 보존했다. 새 final 실행0. 원격 fetch와 main ff-only pull 완료, 새 원격 커밋 없음. Jungu0db828c, Sunghyun28파일 내용 일치, Bilol worktree f9f3b0b. 기존 변경269파일과 patch를 backups/final_prep_2026-11-26에 보존했으며 커밋/push 없음. 발표 데모는 `scripts/start_final_demo.py --no-open`, URL127.0.0.1:8880, EN/KO·COUNT/SUM·3-way decision·결과 화면이다. `app/final_demo_service.py`는 원본/정답/평가 보고서 접근 금지 child이며 HTTP 표시와 분리된다. Portable13.3MiB bundle은 artifacts/serving/final_demo_v1, 원래 최종 seed42와 같은 정책이다. Bilol 실행기에서 적용한 owned-PID 재시작/재사용/종료를 검증했다. 전체154테스트 중147통과·7건너뜀·실패0. `runs/final_prep_2026-11-26`에 검증/시각 확인 기록을 보존한다. 아래 상태와 PID, 최종 미채점 문구는 당시 이력이다.

최신 실행(2026-11-24): 사용자 지시로 실험1→2→3 자동 실행 큐를 등록하고1번의 세 native worker를 시작했다. 진입점은 `scripts/run_team_experiment_sequence.py --status`, 실행 루트는 `runs/team_experiment_sequence_2026-11-24/`, tmux는 `guardtel-sequence-20261124`, controller PID2618076이다. Stage1 seeds45/46/47은 기존100k·원래전처리, Stage2 seeds42/43/44는 원래 source-row100k를 제외한 균일 새100k(같은NF-UNSW, sampling seed20261124), Stage3 seeds42/43/44는 기존100k·숫자5열log→standard다. 세 단계 모두200epochs,batch128,기존native model/loss/checkpoint규칙이다. 각 단계 GPU학습→모든seed CPU생성은행→접근 차단 개발/보정평가→무결성검사 후 다음단계가 자동 시작된다. 오류시 기록을 보존하고 다음단계를 시작하지 않는다. 정확도가 낮아도 모든seed 결과를 남기며 기술적 완료면 다음단계로 간다. 신·구 최종 질의는 이 큐에서0개실행하며 기존 최종144 결과와 frozen입력은checksum으로 보호한다. 재학습 후 최종 성능 주장은 새 시험이 필요하다. 학습allocator/group상한None,실제시작여유1GiB를 확인하고 현재단계의3개작업을 여유에 맞춰 시작한다. Native시작guard의1536MiB→1024MiB 변경은 메모리실측과실제원문AST를검증한runtime변환만사용하고 원래코드파일·free값은변경하지않는다. 초기1.5GiB대기큐(학습시작0)는 `_initial_wait`경로에 보존했다. 원래P5나 `run_team_reserved_final.py --run-once`를 새 큐 대신 실행하지 않는다. 사용자가 계획 파일을 원하지 않으므로 후속 설명은 대화로 한다.

최신 완료(2026-11-22): 사용자 명시 지시로 새 reserved144 최종 CPU 평가를 완료했다. `scripts/run_team_reserved_final.py --prepare`에서 기존 100k 세 seed의 코드·모델·보관 표본·요약·임계값 97개 입력을 해시 고정하고, 개발 결과 재현 후 `--run-once`를 한 번 실행했다. `runs/team_final_2026-11-22/consumed.json`이 존재하므로 서빙을 재실행하거나 삭제해서 다시 평가하지 않는다. 총 144개 고유 질의 × 3 seeds = 432회이며, 모든 답변 해시를 기록한 후에만 원본을 파싱해 정답을 계산했다. 결과 `report.json.mean_per_seed`: answer_all 응답률100%/심각 오류율43.287%, G2 71.991%/29.156%, summary_only 50%/16.667%, hybrid 80.787%/18.334%. 심각 오류율의 분모는 응답 수다. 세 seed 모두 G2 대비 개선됐으나, general 질의 결과는 동일하고 개선은 summary 지원 operator 질의에서 발생했다. 합산 고정 모델의 hybrid−G2 위험 차이 bootstrap 95% 구간 [-15.594, -6.963]pp는 이 벤치마크 조건부다. 개발 결과와 섞거나 일반적인 정확도 보장으로 주장하지 않는다. 기존 contract의 자동 최종 비활성화 필드는 보존했고 별도 명시 실행만 허용했다. 원래 FINAL96과 개인 FINAL144는 이번에 채점하지 않았다. 아래 “최종144 미채점” 기록은 과거 상태이며 **새 reserved144는 이제 소진됐다**. 다음 작업은 최종 수치·비용·범위·실패를 발표에 반영하는 것이다. 새 GPU 재학습은 필요하지 않다.

완료 확인(2026-11-22): categorical GPU 학습3seeds×30epochs와5-arm 생성/CPU 질의 평가가 모두 completed다. 이번 참조 표본 통일 대조군(native_matched)의 개발144개·세 seed 평균 응답률78.935%·응답 중 심각 오류율10.453%다. field_nn은동일수준,field_nn_byte는81.481%·10.871%,category_head는80.324%·13.570%,category_head_byte는82.870%·15.379%다. 이전 대조군의10.709%와 참조 draw가 다르므로 직접 혼합하지 않는다. Learned category head는세 seed 모두에서 위험이 높아져 채택하지 않았다. 목적지/프로토콜 vocabulary 밖 비율은CPU projection과GPU head모두0이지만 query정확도 개선과동일하지 않다. Field NN+byte의모델SUM mean NAE는1.014475→0.124365(-87.7%)이나 hybrid위험감소는입증되지 않았다. 참조 파일·생성 풀·정책·모델의설정은현재결과대로보존하고 자동승격없음으로유지한다. 새 최종144개는0개실행. 원래 동결 파일변경0,본체변경0,테스트136개중129통과·7건너뜀·실패0. `runs/team_category_head_2026-11-21/verification_2026-11-22.json` 참조. 아래 categorical 진행중 설명과PID는과거기록이다.

현재 categorical 실험(2026-11-21): user GPU 질문은 이전의 즉시 실행·자원 상한 해제 지시에 따라 후속 실행으로 처리했다. `runs/team_category_head_2026-11-21/seed{42,43,44}` categorical head30epochs 학습 완료. GPU 학습 PID3507962/3507963/3507964, 후속 watcher PID3517255. 현재5-arm matched bank 생성 중이며 정확도 결론은 아직 없다. 첫 latent draw에서 기존 native 은행의 모든 숫자 필드가 같은지 검증한 후 같은 표본으로 field-specific NN, learned category head 및 각 byte-head 결합을 생성한다. 새 참조표 draw seed=2000+training seed이므로 기존 결과와 직접 혼합하지 않고 native_matched 대조군을 포함한다. watcher가 생성 후 원본 접근을 차단한 개발/보정 질의 평가까지 실행한다. 원래 동결 파일·모델 본체와 최종 질의는 변경하지 않는다. 자원 상한 없음. GPU head는2posterior draws/row의 frozen decoder.base_net 특징에서 DST22,942개·protocol223개 class를 학습했고 추론은 categorical sampling이다. CPU 대조군은학습 DST domain으로 제한한 cosine NN이다. 자동 채택 없음.

최신 추가 작업 완료(2026-11-21): 사용자 요청 CPU1~4 전부 완료. `runs/team_cpu_diagnostics_2026-11-21/`의 codec6개, offline_truth_query_breakdown, uncertainty_100k, runtime_cost, verification을 참조한다.100k 세 seed의 codec SUM 손실은10.06~18.93%, seed42 생성 mean ratio는13.90(고정20k probe)이다. 실제 serving-read 파일 closure는약14MB, 모델 추가 시약101MB,100k CPU p95는21.85~24.62ms였다. 세 seed 각각 노이즈100회·paired bootstrap10,000회를 실행했다. 주 정책/임계값/실제 보관 요약은 이 분석으로 변경하지 않았다.

사용자가 모든 운영 자원 상한 해제를 요청하여 새 실험은 allocator cap/group budget/concurrency cap=None으로 실행했다. `runs/team_byte_head_2026-11-21/`에서 seeds42/43/44 각각 context/unconditional head를30epochs 학습하고 CPU 비교까지 완료했다. VAE·생성 조건 필드는 보존했고 IN_BYTES만 바꿨다. Native 개발 SUM mean NAE1.014475→context0.410920(-59.5%), unconditional0.405106(-60.1%). Hybrid 응답 중 심각 오류율은 native10.71%, context11.87%, unconditional10.38%였다. Context 모델은 seed44에서 SUM도 악화했다. 자동 채택하지 않았으며 기존 후보를 유지했다. Seed42의 head 적용률48.35%로, 학습 vocabulary 밖 생성 목적지/프로토콜 조건은 원래 바이트를 유지했다. 현재 추가 실험 state도 completed다. 원본/최종 답을 서빙에 넣지 않았고 최종 질의는0개 실행했다. 테스트131개 중124통과·7건너뜀·실패0이며 원래 동결 파일 변경0이다. 사용자에게는 계획 파일 대신 대화로 설명한다. 아래 단계/PID/제한은 당시 이력이다.

완료 업데이트(2026-11-21): GPU 세 seed 각200epochs, 기존 CPU postflight, 추가20k/100k 세 seed 비교가 모두 완료됐다. `queue_state.json`과 안정성 `state.json`은 completed다. 병렬 controller의 마지막 cpu_postflight_handoff는 완료 전 인계 기록이며 현재 학습이 진행 중이라는 뜻이 아니다. 실제 최고 그룹 메모리는998MiB였다.100k 개발144개 세 seed 평균 G2 응답률68.52%·심각 오류율20.01%→통합79.40%·10.71%.20k 통합은79.86%·10.40%다. 최종144개는 미채점으로 유지했다. 추가 GPU 실행 없음. 후속 CPU 진단에서100k seed42 생성 IN_BYTES 평균68,451B 대 원본4,994B의 과대 추정이 확인됐다. 정규화 COUNT/SUM 오차도 규모 확장으로 일관되게 개선되지 않았다. 기존 주 평가를 바꾸지 않고 별도 `runs/team_seed_stability_2026-11-21/scale_error_diagnosis.json`에 기록했다. 아래 실행 중 설명과 PID는 역사적 기록이다.

| 단계 | 상태 | 비고 |
|---|---|---|
| P0–P2 | 완료, 커밋됨 | `fed9061`, `156eaab`, `cca3f70` |
| P3 선택 | 완료, 커밋됨(`410dfa5`) | G2(d_seed, λ=4), t\*=0.27696, 비교 대상 disagreement_seed |
| V3 | 자동 검사 V3-1~5 **통과** (2026-11-08, `32_V3_VERIFICATION.md`), V3-6은 작성자 자가 리뷰로 완료(2026-11-09, 발견 2건 수정) | 다음: 사용자 커밋 → 동결 |
| P3-F 동결 | **완료** 2026-11-09 (UTC 11-08 15:06), 기준 커밋 `2ab0964`, 47개 파일 고정 | `release_v1.json` 커밋 필요. 이제 `10_EVAL_CONTRACT.md` 포함 고정 파일은 오타 수정도 금지 |
| P4 | 1차 완료(2026-11-09): `app/` 서비스·결정 로그·DSL·CLI·대시보드·평가 화면, `scripts/p4_demo_boundary.sh`, 데모 쿼리 고정(`app/demo_queries.json`), Streamlit 1.67.0을 기존 버전 고정으로 설치(dry-run 동일 확인) | 완료 |
| P6-prep | **완료** (2026-11-09): `scripts/p6_make_report.py`(그림 4개 + 보고서 + summary.json, 보정 dry-run으로 검증), 실패 분류 고정 `40_FAILURE_TAXONOMY.md`, `scripts/v6_claims_check.py` + `docs/reports/claims.json`(17개 통과), `scripts/demo_check.sh`(V7, PASS), `scripts/p5_run_once.sh` | 과거 일정은 아래 참조. 현재 작업은 11-21 통합 현황 문서 기준 |
| P5 | **실행 이력 재검토 필요** (2026-11-21 확인) | Bilol 브랜치에서 동일 공용 FINAL96 채점 완료. 새 통합 후보의 미사용 시험으로 재실행하지 않는다. 6.4절 실행 지침은 이력·평가 계약 정리 전 자동 적용하지 않는다 |
| 중간점검 후 통합 | **개발 경로 구현** (2026-11-21) | 사용자 확인: seed 불일치+요약 통합, 100k 확장. 기존 동결 파일은 보존. [현재 상태와 다음 작업](../resume_2026-11-21/README.md), [프로젝트 진입점](../PROJECT_STATUS.md) 참조 |
| 후속 개선 v2 | **20k 검증 완료, 100k GPU 대기 큐 가동** (2026-11-21) | 비사설 tail 합계 + 요약 노이즈 검사. 새 개발 144개: G2 응답111/오류19 → 통합 응답118/오류15. 전체 테스트119개 중112통과·7건너뜀. 원래 동결 파일 변경0 |

후속 실행 상태는 `python -B -m app.team_followup_cli --status`로 현재 epoch와 CPU 작업을 함께 확인한다. 사용자가 즉시 학습을 명시적으로 지시하여 이전 대기 큐(PID2738450)를 종료하고 GPU 큐 PID2818599를 `--run --allow-shared-gpu`로 시작했다. 기존 다른 작업은 중단하지 않았다. 사용률 조건 대신 여유메모리2GB 이상을 확인하며 학습 allocator 한도1GB를 유지한다. 100k 2-epoch smoke는 완료·통과했고 seed42의200epochs 본 학습이 진행 중이다. 이후43/44와 CPU 개발·보정 검증이 순차 실행된다. CPU 전용 안정성 작업 PID2828239도 별도로 시작했다:20k의 세 모델을 지금 평가하고,100k 완료 후 같은 절차를 세 모델에 적용해 규모 비교까지 수행한다. 실행 입력85개는 `execution_manifest.json`으로 고정되어 있으며 스케줄러 변경 전 원본 manifest·상태·소스는 `*.before_shared_start.*`에 보존했다. 기존 최종96, 개인 최종144, 새 예약 최종144 모두 이번 작업에서 채점하지 않았다. 새 개발/보정/예약 최종은 API 호환 문법으로 각144개이며 정확한 predicate-group 중복과 보완 조건 중복을 제외했다. 개인 최종144는 정확한 중복0이나 현재 API 호환은32개뿐이라 새 통합 평가에 그대로 사용하지 않는다. 사용자는 진행 계획을 파일로 제공하지 말고 대화에서 설명하도록 요청했다.

추가 CPU 검증:123개 테스트 중116통과·7건너뜀·실패0. 고정 개발144개에서 predicate group 단위10,000회 층화 paired bootstrap을 수행했다. 심각 오류 수 차이의95% 구간은[-8,-1]이며 최종 평가 증거로 해석하지 않는다.100회 노이즈 재현에서100k 전체 바이트 합계의 평균 상대 오차는 clipping18.65%→비사설 tail보정1.92%였다. 기존0.44%는 고정 노이즈 한 번의 결과다. 실제 보관 요약·정책·임계값은 이 결과로 다시 선택하거나 교체하지 않았다. 근거는 `runs/team_followup_2026-11-21/uncertainty_diagnostics.json`이다.

사용자 추가 지시로100k seeds42/43/44를 **합계5GiB 예산에서 병렬 실행**하도록 전환했다. controller PID2836581이 기존 supervisor PID2818599만 SIGSTOP으로 일시 정지했고, 학습 자식 PID2820418(seed42)은 중단하지 않았다. 신규43/44의 PID는2836619/2836622다. 기존42 allocator1GiB를 유지하고 신규 작업에는 각각1280MiB를 허용하며, CUDA 부가 메모리1536MiB를 합계 예산에서 별도 확보했다. 신규 wrapper는 모델·배치·epochs·seed 설정을 바꾸지 않고 allocator allowance만 조정하며 실제 한도를 완료 summary의 `runtime_resource_override`에 기록한다. 세 작업의 실제 합계966MiB를 확인했다. 모든 학습이 끝나면 controller가 기존 supervisor를 SIGCONT로 재개하여 원래 CPU postflight를 수행한다. 중간에 supervisor만 임의로 재개하거나 중복 큐를 시작하지 않는다. 실제 다중 작업 상태는 `parallel_state.json`, 실행 바인딩은 `parallel_execution_manifest.json`을 확인한다. GPU 합계 예산을 넘으면 새로 시작한 두 작업을 종료하고 실패 상태를 보존한다. 현재 CLI `--status`는 병렬 상태도 표시한다. 최신 테스트127개 중120통과·7건너뜀·실패0이다. CPU20k 세 seed 평가는 완료되어100k 학습과 postflight 완료를 대기 중이다.

2026-11-21 세션 점검: 계약 해시 통과. 원래 릴리스 47개 중 존재하는 44개는 해시 일치, 원래 풀 2개·보정 정답 1개는 없어 전체 릴리스 검증은 실패한다. 새 개발 풀은 별도 경로에 재현했고 원래 G2 NPZ 해시와 일치한다. 원본/정답 읽기를 차단한 새 통합 서빙 296개 질의 검증은 통과했다. 원래 P5와 동결 파일은 변경하지 않았다.

기존 일정(현재 실행 지시 아님): V3 11-09–13, 동결 11-13–14(최종 기한 11-21), P4 ~12-01, P6-prep 11-15–21, P5 11-22, V5 11-22–23, P6 11-23–29, G 트랙 go/no-go 11-24, P7 11-30–12-06, V7 12-04·12-05, 데모 12-07.

## 4. 파일 지도

### 4.1 동결 후 고정되는 파일 (`p3_release_freeze.py`의 `pinned_paths`, 47개)

- `configs/evaluation/contract_v1.json`과 `.sha256`, `docs/reports/10_EVAL_CONTRACT.md`
- 개발·보정·최종 세트, `configs/evaluation/calibration_v1/manifest.json`, `runs/oracle/calibration_v1_truth.json`
- `runs/pools/native_nonprivate_seed42_v1_k20_n20000.{npz,json}`
- `examples/development_evaluation/manifest.json`과 참조 CSV 5개, `configs/inference/team_model.json`
- `runs/artifacts/native_nonprivate_seed42_v1/*`
- `configs/release/gate_v1.json`
- `src/guardtel/*.py` **전부**. 새 모듈을 `src/guardtel/`에 추가해도 고정 목록이 바뀌니, 동결 후에는 `app/`에만 추가해요.
- `scripts/p5_final_eval.py`, `scripts/p3_select_gate.py`

### 4.2 모듈 역할

| 모듈 | 서빙 가능? | 역할 |
|---|---|---|
| `contract`, `query`, `executor`, `pools`, `estimate`, `features`, `baselines`, `gate`, `serving`, `metrics` | 예 | 계약 로드, 쿼리 대수, 실행기, 풀, 추정, 특징, 점수, 게이트, 서빙 컨텍스트, 지표 |
| `oracle`, `offline` | **아니오** | 원본 정답, 라벨 부여 |
| `leak_audit`, `final_guard` | 해당 없음 | 감사, 최종 세트 가드 |
| `generator`, `team_demo`, `saved_evaluation` | 기존 팀 코드 | 생성기, 참조 실행기, 저장 출력 평가 |

## 5. 핵심 숫자 (보정 세트, 계약 v1.0)

| 항목 | 값 |
|---|---|
| 아카이브 / 풀 | N=20,000 / 20×20,000, seed 1000–1019, sha `8f03a9b0…` |
| 라벨 | τ_rel=0.5; 하한 COUNT 10, SUM 49,368.737 B, MEAN 10 ms |
| 보정 기본 비율 | 26.5% (답변 가능 347개, 강제 기권 37개) |
| 단일 신호 AUROC | 지지도 0.568, 변동 0.859, d_seed 0.846, d_all 0.804 |
| 보정 SR@70 | 지지도 0.321, 변동 0.160, d_seed 0.160, d_all 0.193, 무작위 0.265, 오라클 0.052 |
| 교차검증 SR@70 | G2 0.117, G1(C=10) 0.114, 변동 0.137, d_seed 0.149 |
| 동결 게이트 | G2 d_seed λ=4, t\*=0.27696, 보정 기준 0.123 |
| 비용 | p95 26 ms, 추가 저장 15.7 MB |

## 6. 단계별 실행 지침

### 6.1 V3 동결 전 검증

1. **`scripts/v3_negative_controls.py`** (새로 작성)
   - 라벨 셔플: seed 0–999로 보정 라벨을 섞어요. `p3_select_gate`와 같은 폴드·같은 후보 격자로 one-SE 선택 전체를 반복하거나, 비용이 크면 선택된 G2 구성만 고정해 평가해요(두 방식 중 하나를 문서에 명시).
     - 합격 기준: 셔플 분포의 중앙값이 0.265±0.05이고, 실제 교차검증 SR@70(0.117)이 셔플 분포의 1% 분위보다 낮아요.
   - 신호 셔플: `log_d_seed` 열만 섞어 G2를 평가해요. 합격 기준: SR@70이 지지도 게이트 수준(≥0.25)으로 올라가요.
   - 오라클 정책 값이 0.052와 일치하는지 확인해요.
2. **서빙 독립성**: 정답 파일을 변조한 사본을 임시 위치에 두고, 서빙만 다시 계산해요. 원본 파일은 건드리지 않아요. 추정·신호·결정 JSON이 바이트 단위로 같아야 해요.
   - 구현 방법: `ServingContext().describe`를 원본 정답이 없는 상태(감사 훅으로 `runs/oracle` 차단)에서 실행한 결과와, 정상 실행 결과를 비교해요.
3. **`scripts/v3_independent_check.py`** (새로 작성)
   - `guardtel` 모듈을 import하지 않아요(표준 라이브러리만). `runs/p5/<suite>/per_query.json`과 계약 JSON만 읽어요.
   - 라벨을 직접 다시 계산해요.
   - SR@70은 동점 묶음의 비율 포함 공식을 독립적으로 구현해요.
   - 배치 지표는 t\*로 결정해요. AUROC는 쌍 비교 O(n²) 방식으로 계산해요.
   - 합격 기준: report.json과 1e-12 이내 일치.
4. **깨끗한 클론 재현**
   - `git worktree add $SCRATCH/v3clone HEAD`로 클론을 만들어요.
   - `data/`, `runs/artifacts`, `runs/pools`, `runs/oracle`는 읽기 전용 심볼릭 링크 대신 **복사**해요.
   - P1 감사 → `p2_signal_study` → `p3_select_gate`(출력 경로 주의: 클론 내부) → dry-run을 차례로 실행해요.
   - 합격 기준: `gate_v1.json` 바이트 동일, dry-run의 핵심 숫자 동일.
5. **사람 리뷰**: 사용자에게 리뷰 체크리스트(계약 §5·§7·§10, `p5_final_eval.py`의 H2·H1·부트스트랩 부분)를 한국어로 만들어 주고, 서명 결과를 `30_GATE_RELEASE.md`에 기록해요.
6. **고정 파일에서 버그가 나오면**: 고친 뒤 P3 선택을 다시 하고, 계약 changelog에 날짜·이유·"최종 세트 정보 사용 없음"을 적고, 사용자에게 보고해요.

### 6.2 P3-F 동결

1. 사용자가 커밋해요.
2. `python3 scripts/p3_release_freeze.py`를 실행해요. 트리가 깨끗하지 않으면 거부돼요.
3. 사용자가 `release_v1.json`을 커밋해요.
4. 3장을 갱신해요.

### 6.3 P4 (모두 `app/`과 비고정 스크립트에)

- `app/service.py`: `ServingContext` + `gate.decide` → 결정 레코드(로그 스키마 6.6). 정답 필드는 넣지 않아요.
- `app/decision_log.py`: `runs/logs/decisions.jsonl`에 추가만 해요. 원자적 쓰기, 한 줄에 JSON 하나.
- `app/query_dsl.py`: `count|sum IN_BYTES|mean FLOW_DURATION_MILLISECONDS where COL OP VAL and ...` → QuerySpec. `query.validate`로 검증하고, 지원하지 않는 형태는 명확한 오류로 거부해요.
- `app/cli.py`: `python -m app.cli ask "<dsl>"`, `python -m app.cli demo`.
- `app/dashboard.py`(Streamlit): 탭은 질문, 신호, 최근 결정, 차단 증거 네 개예요. 정답을 표시하지 않아요.
- `app/evaluator_view.py`: 별도 프로세스예요. `runs/p5/<suite>/report.json`과 `per_query.json`을 읽어 곡선, 기준 비교, 층별 결과를 보여줘요. P5 전에는 "보정 dry-run(증거 아님)" 배너를 표시해요.
- `scripts/p4_demo_boundary.sh`: R7과 같은 방식으로 `unshare --user --map-root-user --mount`, `data/`와 `runs/oracle/`에 tmpfs를 덮은 뒤 대시보드나 CLI를 실행해요.
- `scripts/p4_pick_demo_queries.py`: 보정과 개발 쿼리에서 결정적 규칙으로 골라요.
  1. 개발 `tcp`
  2. 게이트가 답한 쿼리 중 합성 지지도가 가장 큰 보정 COUNT
  3. 게이트가 기권했고 실제 지지도가 1–99이며 심각 오류인 보정 쿼리 중 id가 가장 작은 것
  4. 모델이 낼 수 없는(OOV) 포트를 묻는 쿼리 중 id가 가장 작은 것
  5. 답변했지만 심각 오류이고 d_seed ≤ 0.25인 "안정적이지만 틀림" 사례 중 id가 가장 작은 것

  고른 결과는 **P5 전에** `app/demo_queries.json`으로 고정해요.
- Streamlit 설치는 2장의 패키지 추가 절차를 따라요.
- 테스트: `tests/test_app.py`, `test_app_boundary.py`, `test_dashboard_smoke.py`(`streamlit.testing.v1.AppTest`), `test_demo_queries.py`.

### 6.4 P5와 V5

- 11-22에 한 번만 실행해요: `bash scripts/p5_run_once.sh --i-understand-this-runs-once`. 이 스크립트가 demo_check → P5 → V5(독립 재계산) → P6 보고서(`docs/reports/40_FINAL_RESULTS.md`)를 차례로 실행하고, `runs/p5/final_run.log`를 남겨요. 트리가 깨끗해야 하고, `runs/p5/final`이 이미 있으면 거부해요.
- 직후 V5를 해요.
  1. `v3_independent_check.py --suite final`이 일치해야 해요.
  2. `runs/p5/final/report.json`의 sha256을 `40_FINAL_RESULTS.md`에 기록해요.
  3. 사용자에게 H2 판정을 3장의 문장 틀(마스터 플랜 3장)대로 보고해요.

### 6.5 P6 분석과 V6

- P6-prep(P5 전)에서 `scripts/p6_figures.py`와 `scripts/p6_make_report.py`를 보정 dry-run 입력으로 완성하고 테스트해요.
- P5 후에는 같은 스크립트를 `--suite final`로 실행해요.
- 실패 분류 규칙은 P6 시작 전에 `docs/reports/40_FAILURE_TAXONOMY.md`로 고정해요.
- V6: `docs/reports/claims.json`의 각 항목(문장, 파일, JSON 경로, 값, 허용 오차)을 `scripts/v6_claims_check.py`로 대조해요. 슬라이드에는 이 목록의 숫자만 써요.

### 6.6 결정 로그 스키마

필드: `ts`(ISO8601, +09:00), `source`(cli|dashboard|test), `release_commit`, `gate`, `threshold`, `query`, `query_canonical`, `decision`(ANSWER|ABSTAIN), `reason`, `estimate`, `score`, `signals`{`support`, `s_var`, `d_seed`, `d_all`, `oov`}, `latency_ms`. **정답 관련 필드는 금지예요.**

### 6.7 G 트랙 (선택, P5 이후에만)

1. `.conda-gpu`를 따로 만들어요(torch ≥ 2.7 cu128). `.conda-inference`는 수정하지 않아요.
2. 11-24까지 짧은 학습(2 epoch)이 RTX 5060에서 돌면 진행하고, 아니면 중단해요.
3. 아카이브 B: `data/raw/.../NF-UNSW-NB15-v2.csv`에서 `pilot_source_rows.npy`에 없는 행만 골라 균일 표본 20,000행(seed 2026)을 `data/processed/nf_unsw_nb15_v2/archive_b_selected.csv`로 저장해요.
4. 설정은 `configs/nf_unsw_nb15_v2/native_reference_queue_v1/native_nonprivate_seed4{2,3,4}.json`을 복제하고, 입력만 B로 바꿔 `configs/nf_unsw_nb15_v2/archive_b/`에 둬요.
5. 산출물은 `runs/archive_b/` 아래에만 둬요.
6. 동결된 `gate_v1.json`을 그대로 적용해요. 판정 기준(사전 선언): B에서 G2 SR@70 < d_seed SR@70. 이 결과는 보조 결과로만 보고해요.

## 7. 보고서 작성 규칙

- 계획 문서는 한국어로 써요. 결과 보고서(20, 30, 40)는 기존 관례대로 영어 본문 + 한국어 요약이에요. 단, 사용자가 다른 언어를 요청하면 따라요.
- 결과는 그대로 보고해요. "PARTIAL"이나 "NOT SUPPORTED"를 완곡하게 바꾸지 않아요.
- 보정 세트 숫자를 최종 결과처럼 쓰지 않아요("in-sample, not evidence" 표기).
- 판단(예측) 문장과 측정 문장을 구분해 써요.

## 8. 사용자와의 소통

- 커밋, 푸시, PR은 요청이 있을 때만 해요. 작업이 끝나면 커밋할 파일 목록을 보여주고 제안해요.
- 긴 작업 중에는 짧은 진행 보고를 해요.
- 막히거나 계약 해석이 필요하면, 작업을 진행하기 전에 한국어로 짧게 묻거나 해석을 명시해요.
