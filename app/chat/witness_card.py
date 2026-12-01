"""Answer text and card for the witness engine (app/witness_engine.py), in the chat's card format.

Verdicts map onto the chat's three boxes:
  zero          -> MODEL box (available estimates within tolerance; median zero)
  hidden        -> ABSTAIN (models disagree / too few / own checks)
  not_confirmed -> ABSTAIN with the agreed value behind "show raw estimate"
"""
from app.chat import plan as P
from app.chat import render as R

REASON = {
    'few_models': ('계산 가능한 모델 추정값이 3개보다 적어서 보류했어요.', 'Fewer than 3 model estimates are available, so it is withheld.'),
    'disagree': ('계산 가능한 모델 추정값들이 허용 오차보다 크게 엇갈려서 보류했어요.', 'The available model estimates disagree by more than the allowed error, so it is withheld.'),
    'own_checks': ('모델끼리는 일치하지만 2개 이상이 자체 검사에서 걸려서 보류했어요.', 'The models agree, but 2 or more fail their own checks, so it is withheld.'),
    'zero': ('계산 가능한 추정값들이 허용 범위 안에 있고 중앙값이 0이에요. 원본의 0을 확인한 것은 아니에요.',
             'The available estimates are within tolerance and their median is 0. The original value is not verified.'),
    'not_confirmed': ('계산 가능한 추정값들이 비슷하지만, 일치만으로는 맞다고 확인할 수 없어서 보류했어요.',
                      'The available estimates agree on a value, but agreement alone cannot confirm it, so it is withheld.'),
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
    test_line = (f"과거 round9의 해당 판정 {ev_test.get('n')}건 중 {ev_test.get('seriously_wrong', 0):.1%}가 심각한 오류" if ko else
                 f"Historical round9 group: {ev_test.get('n')} verdicts, {ev_test.get('seriously_wrong', 0):.1%} seriously wrong")
    evidence = [('엔진' if ko else 'Engine',
                 'witness · PrvTel 모델 4개 × 배치 5개 · 원본 데이터 없음' if ko else 'witness · 4 PrvTel models × 5 batches · no original data')]
    for m in res['models']:
        own = OWN[m['own_check']][i] + (f" ({m['own_reason']})" if m['own_reason'] and m['own_check'] != 'answer' else '')
        evidence.append((m['label'], f"{R.fmt(sc(m['estimate']))} · {own}"))
    if res.get('median') is not None:
        evidence.append(('중간값 ± 허용 오차' if ko else 'Middle value ± allowed error',
                         f"{R.fmt(sc(res['median']))} ± {R.fmt(sc(res['tolerance']))}"))
    available = sum(m['estimate'] is not None for m in res['models'])
    exact_zeros = sum(m['estimate'] == 0 for m in res['models'])
    evidence.append(('사용 가능한 추정 / 정확히 0인 추정' if ko else 'Available / exactly-zero estimates',
                     f"{available}/{len(res['models'])} · {exact_zeros}/{len(res['models'])}"))
    evidence.append(('과거 판정군 통계' if ko else 'Historical group statistics', test_line))
    evidence.append(('과거 연구의 분모' if ko else 'Historical research denominator',
                     '165/255 (64.7%); 165/280 (58.9%) · 미확정13건 포함' if ko else
                     '165/255 (64.7%); 165/280 (58.9%) · includes 13 unconfirmed warnings'))
    evidence.append(('평가 범위' if ko else 'Evaluation scope',
                     '20k 원본 기준 과거 평가 · 추정값 기준 오차 한도 · 현재 질문의 신뢰 확률 아님' if ko else
                     'Historical20k evaluation · estimate-relative error limit · not confidence for this question'))
    evidence.append(('기준 규모' if ko else 'Scale',
                     ('흐름 100,000개 기준으로 표시 (판정은 흐름 20,000개 기준에서 계산 · ×5)' if ko else
                      'shown per 100,000 flows (verdict computed per 20,000 flows · ×5; not a new100k evaluation)') if k != 1 else
                     ('비율·평균이라 환산 없음' if ko else 'no scaling (share or average)')))
    subj = subject or P.subject(q, lang)
    base = dict(unit=P.unit(q, lang), dsl=P.dsl(q), evidence=evidence,
                digits=0 if q['function'] in ('count', 'sum') else 1, percent=q['function'] == 'share')
    if res['verdict'] == 'zero':
        text = R.number_sentence(subj, 0, q, lang) + ' ' + REASON['zero'][i]
        return text, dict(base, decision='answer', raw=False, number=0,
                          caption=('허용 범위 내 추정값의 중앙값' if ko else 'median of available estimates within tolerance'),
                          sub='중앙값 0 · 원본에서 확인한 값 아님' if ko else 'Median zero · original value not verified')
    text = (f"GuardTel은 이 질문의 답을 **보류했어요.** {REASON[reason][i]}" if ko else
            f"GuardTel **withheld** this answer. {REASON[reason][i]}")
    return text, dict(base, decision='abstain', raw=True, number=sc(res.get('median')),
                      caption=('사용 가능한 추정값의 중간값 (확인 안 됨)' if ko else 'median of available estimates (not confirmed)'),
                      sub=('모델끼리 일치 · 확인 불가' if reason == 'not_confirmed' else '모델 비교로 보류') if ko else
                      ('Models agree · not confirmed' if reason == 'not_confirmed' else 'Withheld by model comparison'),
                      withheld=REASON[reason][i],
                      warn=('PrvTel 모델 4개를 비교한 결과예요. 아래 값은 생성 표본에서 나온 원시 추정값이라 틀릴 수 있어요.' if ko else
                            'This comes from comparing four PrvTel models. The value below is a raw estimate from generated tables and may be wrong.'),
                      suggest=R.suggestions(q, lang))
