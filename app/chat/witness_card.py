"""Answer text and card for the witness engine (app/witness_engine.py), in the chat's card format.

Verdicts map onto the chat's three boxes:
  zero          -> MODEL box ("all four models agree: 0")
  hidden        -> ABSTAIN (models disagree / too few / own checks)
  not_confirmed -> ABSTAIN with the agreed value behind "show raw estimate"
"""
from app.chat import plan as P
from app.chat import render as R

REASON = {
    'few_models': ('답할 수 있는 PrvTel 모델이 3개보다 적어서 보류했어요.', 'Fewer than 3 PrvTel models can answer, so it is withheld.'),
    'disagree': ('PrvTel 모델 4개의 답이 허용 오차보다 크게 엇갈려서 보류했어요.', 'The four PrvTel models disagree by more than the allowed error, so it is withheld.'),
    'own_checks': ('모델끼리는 일치하지만 2개 이상이 자체 검사에서 걸려서 보류했어요.', 'The models agree, but 2 or more fail their own checks, so it is withheld.'),
    'zero': ('PrvTel 모델 4개가 모두 거의 없다고 해요.', 'All four PrvTel models agree there is (almost) none.'),
    'not_confirmed': ('모델 4개가 비슷한 값을 냈지만, 일치만으로는 맞다고 확인할 수 없어서 보류했어요.',
                      'The four models agree on a value, but agreement alone cannot confirm it, so it is withheld.'),
}
OWN = {'abstain': ('보류', 'hide'), 'zero': ('0', '0'), 'warn': ('경고', 'warn'), 'answer': ('통과', 'ok')}


def card(q, res, lang, subject=None):
    ko = lang == 'ko'
    i = 0 if ko else 1
    reason = res.get('reason')
    if res['verdict'] == 'unsupported':
        return (('이 엔진은 숫자 하나로 답하는 질문만 판단해요.' if ko else 'This engine judges single-number questions only.'),
                dict(decision='abstain', raw=True, unvalidated=True, unit=P.unit(q, lang), dsl=P.dsl(q),
                     sub='witness · 범위 밖' if ko else 'witness · out of scope', evidence=[]))
    # The engine was tested per 20,000 flows; the chat speaks of the 100,000-flow archive. Counts and sums are
    # shown scaled (the verdict itself is unchanged); averages and shares need no scaling.
    k = (100000 / res.get('answers_per_flows', 20000)) if q['function'] in ('count', 'sum') else 1.0
    sc = lambda v: None if v is None else v * k  # noqa: E731
    ev_test = res.get('evidence_in_testing') or {}
    test_line = (f"테스트에서 이런 판정 {ev_test.get('n')}건 중 {ev_test.get('seriously_wrong', 0):.0%}가 심각한 오류" if ko else
                 f"In testing, {ev_test.get('n')} such verdicts: {ev_test.get('seriously_wrong', 0):.0%} seriously wrong")
    evidence = [('엔진' if ko else 'Engine',
                 'witness · PrvTel 모델 4개 × 배치 5개 · 원본 데이터 없음' if ko else 'witness · 4 PrvTel models × 5 batches · no original data')]
    for m in res['models']:
        own = OWN[m['own_check']][i] + (f" ({m['own_reason']})" if m['own_reason'] and m['own_check'] != 'answer' else '')
        evidence.append((m['label'], f"{R.fmt(sc(m['estimate']))} · {own}"))
    if res.get('median') is not None:
        evidence.append(('중간값 ± 허용 오차' if ko else 'Middle value ± allowed error',
                         f"{R.fmt(sc(res['median']))} ± {R.fmt(sc(res['tolerance']))}"))
    evidence.append(('테스트 성적' if ko else 'In testing', test_line))
    evidence.append(('기준 규모' if ko else 'Scale',
                     ('흐름 100,000개 기준으로 표시 (판정은 흐름 20,000개 기준에서 계산 · ×5)' if ko else
                      'shown per 100,000 flows (verdict computed per 20,000 flows · ×5)') if k != 1 else
                     ('비율·평균이라 환산 없음' if ko else 'no scaling (share or average)')))
    subj = subject or P.subject(q, lang)
    base = dict(unit=P.unit(q, lang), dsl=P.dsl(q), evidence=evidence,
                digits=0 if q['function'] in ('count', 'sum') else 1, percent=q['function'] == 'share')
    if res['verdict'] == 'zero':
        text = R.number_sentence(subj, 0, q, lang) + ' ' + REASON['zero'][i]
        return text, dict(base, decision='answer', raw=False, number=0,
                          caption=('모델 4개 합의' if ko else 'agreement of four models'),
                          sub='모델 4개 모두 0' if ko else 'All four models say 0')
    text = (f"GuardTel은 이 질문의 답을 **보류했어요.** {REASON[reason][i]}" if ko else
            f"GuardTel **withheld** this answer. {REASON[reason][i]}")
    return text, dict(base, decision='abstain', raw=True, number=sc(res.get('median')),
                      caption=('모델 4개의 중간값 (확인 안 됨)' if ko else 'middle of four models (not confirmed)'),
                      sub=('모델끼리 일치 · 확인 불가' if reason == 'not_confirmed' else '모델 비교로 보류') if ko else
                      ('Models agree · not confirmed' if reason == 'not_confirmed' else 'Withheld by model comparison'),
                      withheld=REASON[reason][i],
                      warn=('PrvTel 모델 4개를 비교한 결과예요. 아래 값은 생성 표본에서 나온 원시 추정값이라 틀릴 수 있어요.' if ko else
                            'This comes from comparing four PrvTel models. The value below is a raw estimate from generated tables and may be wrong.'),
                      suggest=R.suggestions(q, lang))
