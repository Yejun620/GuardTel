# GuardTel midpoint progress / 중간 진행 보고

Prepared **2026-11-17** for the **2026-11-18** midpoint review. This package covers **Yejun’s experiments**, with results through November 16 and code at `711bec8` (`yejun/integrated-retention-pilot`). It does not rank teammates’ alternatives.

11월 18일 중간 발표와 팀의 주제 선택을 위해 정리한 **Yejun 개인 실험 자료**다. 다른 팀원의 결과를 비교하거나 팀 최종안을 대신 선택한 자료는 아니다.

## Open / 열기

- **`GuardTel_Midpoint_KO_EN.html`** — standalone offline report. Open with Chrome, Edge or another modern browser. Switch **한국어 / English / 한영**, show **all 15 pages / core 8**, enter **Present** and use **← / →**, or enable speaker notes. All fonts and figures are embedded; opening this one file is enough to read it offline.
- **`GuardTel_Midpoint_Core8_KO_EN.pdf`** — 8-page bilingual brief for a short presentation or quick team discussion.
- **`GuardTel_Midpoint_KO_EN.pdf`** — full 15-page Korean/English parallel report.
- **`GuardTel_Midpoint_EN.pdf`** — full 15-page English report.
- **`GuardTel_Midpoint_KO.pdf`** — full 15-page Korean report; technical figures use English labels with Korean explanations.
- **`Speaker_Notes_KO_EN.md`** — a short opening and page-by-page notes in both languages.

HTML은 파일을 더블클릭해 브라우저에서 열면 된다. VS Code에서 소스만 보이면 파일을 다운로드한 뒤 로컬 브라우저로 연다. **핵심 8장**은 전체의 1·2·6·8·10·11·13·14페이지이며 PDF도 이 순서다. 인쇄 버튼은 전체 15장을 출력한다. 핵심 자료만 필요하면 8장 PDF를 사용한다.

## Contents / 구성

1. What was built and the strongest findings / 완료한 일과 핵심 결과
2. Research question and information boundary / 주제와 정보 경계
3. Experimental contract and metric definitions / 데이터·평가·지표
4. Full experiment trail / 실험 진행 지도
5. Early Gate and byte-feature ablation / 초기 Gate·byte 신호
6. Support diagnosis and categorical outputs / support 손실과 범주 출력
7. Three-seed byte-distribution repair / byte 분포 복원
8. Context-only byte improvement / 가장 반복적인 생성 개선
9. Summary-only correction controls / 요약 기반 단순 보정
10. Actual Gate coverage and risk / 실제 Gate 응답률·위험률
11. Matched-draw retention costs / 동일 표본 저장 비교
12. Implementation and verification / 구현·검증·데모
13. Candidate directions for the team / 팀 논의용 후보 비교
14. Midpoint message and next steps / 중간 발표와 이후 계획
15. Evidence and likely questions / 근거·예상 질문

## Evidence / 수치의 범위

- **23.7%** is the reduction in the three-seed mean **raw development SUM NAE** from the prior distribution head to the context-only head. It is not a final-test result, an average percentage error, or an improvement in every metric.
- The earlier **12.1%** compares a different pair: the previous conditioned head and the first distribution repair. These percentages are not additive.
- **92–93%** refers to retained disk bytes for the **same fixed draws and unchanged policy**, including the independent table, summary and metadata. The bank does not produce arbitrary fresh samples.
- The latest Gate’s 48 requests were previously inspected development questions. A 10% CAL target is not a statistical guarantee. Risk is undefined when no answers are given.
- The primary experiments are **non-private**, using the same 20k archive. **FINAL144 remains unscored**. No new training or FINAL evaluation was run while preparing this package.

숫자의 출처와 정확한 값은 `evidence.json`과 `sources/`에 있다. 모든 원본 보고서의 SHA256을 기록했다. `figures/`에는 재사용 가능한 SVG와 PNG가 있다. 그래프와 테이블은 서로 다른 평가 경로(raw model / summary-first / Gate)를 구분한다.

## Validation / 확인

`browser_checks.json`: language switching, core-8 mode, presentation keyboard navigation, mobile overflow and browser runtime errors.

`layout_check.json`: all 15 pages × 3 language modes measured against the printed footer. PDFs use A4 landscape with embedded fonts. `package_validation.json` records PDF page counts, text checks and source integrity.

HTML의 발표 기능과 세 언어 모드를 실제 브라우저로 확인하고, PDF의 페이지 수·한글 텍스트·주요 수치를 점검했다. 기존 실험에서 저장된 59개 검사는 보고한 기록이며 이번 문서 제작에서 재실행하지 않았다.

## Editable sources / 편집용 원본

- `content.py` / `content.json`: shared bilingual content.
- `build_report.py`: evidence extraction, standard Matplotlib charts, font subsetting and HTML generation.
- `style.css` / `interaction.js`: layout and local presentation controls.
- `render_and_check.cjs`: Chromium PDF export and browser checks. Its default browser/tool paths reflect this school server; adapt them on another machine.

The existing `cse310` Python environment supplies Matplotlib and fontTools. The builder reads existing local reports and fonts. The delivered HTML and PDFs need no Python, server or network access.
