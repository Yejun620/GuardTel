"""Answer sentences and card data (KO/EN) built from templates and backend records only — no LLM text."""
from app.chat import plan as P

FINAL = {'hybrid': (80.8, 18.3), 'gate': (72.0, 29.2), 'summary': (50.0, 16.7)}   # README final144, 3-seed means


def josa(word, pair):
    """Korean particle by final consonant: pair=('은','는') / ('이','가') / ('을','를')."""
    ch = word.strip()[-1:] if word.strip() else ''
    if not ch:
        return pair[1]
    code = ord(ch)
    if 0xAC00 <= code <= 0xD7A3:
        return pair[0] if (code - 0xAC00) % 28 else pair[1]
    if ch.isdigit():
        return pair[0] if ch in '013678' else pair[1]
    if ch.isalpha():
        return pair[0] if ch.lower() in 'lmnr' else pair[1]
    return pair[1]


def num_text(v, q, lang):
    if v is None:
        return '-'
    if q['function'] == 'share':
        return f'{v * 100:.1f}%'
    if q['function'] in ('count', 'sum', 'distinct', 'min', 'max'):
        return f'{round(v):,}'
    return f'{v:,.1f}'


def unit_word(q, lang):
    u = P.unit(q, lang)
    if lang == 'ko':
        return {'흐름': '개', '바이트': '바이트', 'ms': 'ms', '패킷': '패킷', '개': '개'}.get(u, u)
    return u


def cap(s):
    return s[:1].upper() + s[1:] if s else s


def number_sentence(subject, value, q, lang):
    n = num_text(value, q, lang)
    if lang == 'ko':
        return f'{subject}{josa(subject, ("은", "는"))} 약 **{n}{unit_word(q, lang)}**예요.'
    u = unit_word(q, lang)
    return f'{cap(subject)}: about **{n}{(" " + u) if u else ""}**.'


def fmt(v, digits=1):
    if v is None:
        return '-'
    if abs(v - round(v)) < 1e-9:
        return f'{round(v):,}'
    return f'{v:,.{digits}f}'


# ---------------------------------------------------------------- verified tier
def reason_sentence(decision, h, lang):
    conflict = bool(h.get('summary_conflict'))
    ko = {
        ('ANSWER', False): 'GuardTel Gate가 생성 표본에서 나온 모델 추정을 받아들였어요.',
        ('SUMMARY', True): '모델 추정이 요약 통계와 크게 어긋나서, 노이즈 검사를 통과한 요약 통계로 답했어요.',
        ('SUMMARY', False): 'Gate가 모델 추정을 보류했지만, 요약 통계가 이 질문을 지원하고 노이즈 검사를 통과해서 요약 통계로 답했어요.',
        ('ABSTAIN', True): '모델 추정이 요약 통계와 크게 어긋나는데, 요약 통계도 노이즈 검사를 통과하지 못했어요.',
        ('ABSTAIN', False): 'Gate가 모델 추정을 보류했고, 이 질문을 지원하는 정밀한 요약 통계도 없어요.',
    }
    en = {
        ('ANSWER', False): 'The GuardTel Gate accepted the model estimate from the generated tables.',
        ('SUMMARY', True): 'The model estimate conflicts strongly with the summary, so GuardTel answered from the summary after it passed the noise check.',
        ('SUMMARY', False): 'The Gate withheld the model estimate, but the summary supports this question and passed the noise check.',
        ('ABSTAIN', True): 'The model estimate conflicts with the summary, and the summary failed its noise check.',
        ('ABSTAIN', False): 'The Gate withheld the model estimate and no precise summary supports this question.',
    }
    table = ko if lang == 'ko' else en
    if decision == 'ANSWER':
        return table[('ANSWER', False)]
    return table[(decision, conflict)]


def verified(q, rec, h, lang, subject=None, override=None):
    """(answer text, card) for a GuardTel decision."""
    decision = rec['decision']
    dk = {'ANSWER': 'answer', 'SUMMARY': 'summary', 'ABSTAIN': 'abstain'}[decision]
    subj = subject or P.subject(q, lang)
    ko = lang == 'ko'
    reason = reason_sentence(decision, h, lang)
    if override == 'zero_support':
        base = ('Gate는 모델 추정을 받아들였지만, 생성 표본에 일치하는 행이 하나도 없어서 데모 규칙에 따라 모델 답을 쓰지 않았어요.' if ko else
                'The Gate accepted the model estimate, but no generated row matched, so the demo rule set the model answer aside.')
        tail = {'SUMMARY': ('요약 통계가 노이즈 검사를 통과해서 요약 통계로 답했어요.', 'The summary passed its noise check, so GuardTel answered from it.'),
                'ABSTAIN': ('요약 통계도 구간이 너무 넓어서 보류했어요.', 'The summary interval is also too wide, so the answer is withheld.')}[decision]
        reason = base + ' ' + tail[0 if ko else 1]
    model = h.get('model_estimate')
    if decision == 'ABSTAIN':
        text = (f'GuardTel은 이 질문의 답을 **보류했어요.** {reason}' if ko else f'GuardTel **withheld** this answer. {reason}')
        value, source = model, 'raw'
    else:
        value = rec['estimate']
        source = 'model' if decision == 'ANSWER' else 'summary'
        text = number_sentence(subj, value, q, lang) + ' ' + reason
        if decision == 'ANSWER' and (value or 0) == 0:
            text += (' 다만 생성 표본에 일치하는 행이 하나도 없어서 0으로 추정한 값이에요.' if ko else
                     ' Note: no generated row matched, so the estimate is 0.')
    sd = h.get('summary_sd')
    ev = [
        ('모델 추정 (생성 표본)' if ko else 'Model estimate (generated)', fmt(model)),
        ('요약 추정' if ko else 'Summary estimate',
         (f"{fmt(h['summary_estimate'])} ± {fmt(sd)}" if h.get('summary_estimate') is not None and sd is not None else
          fmt(h.get('summary_estimate'))) if h.get('summary_supported') else ('이 조건 미지원' if ko else 'not supported')),
        ('일치하는 생성 행' if ko else 'Matching generated rows', fmt((h.get('signals') or {}).get('support'))),
        ('학습 seed 간 불일치' if ko else 'Disagreement between seeds', fmt((h.get('signals') or {}).get('seed_disagreement'), 3)),
        ('응답 시간' if ko else 'Response time', f"{h.get('elapsed_ms', 0):.0f} ms"),
        ('보관물' if ko else 'Bundle', 'final_demo_v1 · seed 42'),
    ]
    if override == 'zero_support':
        ev.insert(0, ('원래 판정 → 데모 규칙' if ko else 'Original decision → demo rule',
                      ('MODEL → ' + {'SUMMARY': 'SUMMARY', 'ABSTAIN': 'ABSTAIN'}[decision] + (' (일치 행 0)' if ko else ' (zero matching rows)'))))
    card = dict(decision=dk, raw=decision == 'ABSTAIN', number=value, digits=0 if q['function'] in ('count', 'sum') else 1,
                unit=P.unit(q, lang), caption=P.caption(q, lang, source), dsl=P.dsl(q), evidence=ev,
                score=h.get('g2_score'), threshold=h.get('g2_threshold'),
                sub={'answer': ('Gate가 모델 답을 채택', 'Gate accepted the model'),
                     'summary': ('요약 통계에서 답함', 'Answered from the summary'),
                     'abstain': ('GuardTel 보류 · 원시 추정값', 'Withheld by GuardTel · raw estimate')}[dk][0 if ko else 1])
    if decision == 'ABSTAIN':
        card['withheld'] = 'GuardTel이 답을 보류했어요' if ko else 'GuardTel withheld this answer'
        card['warn'] = ('GuardTel이 이 답을 보류했어요. 원시 추정값은 열어서 볼 수 있지만, PrvTel 생성 표본에서 나온 값이라 틀릴 수 있어요.'
                        if ko else 'GuardTel withheld this answer. You can open the raw estimate from PrvTel generated tables, but it may be wrong.')
        card['suggest'] = suggestions(q, lang)
    return text, card


def suggestions(q, lang):
    out = []
    if q['predicates']:
        q2 = dict(q, predicates=q['predicates'][:-1])
        out.append(q2)
    if q['function'] == 'sum':
        out.append(dict(q, function='count', column=None))
    res = []
    for s in out[:2]:
        label = f"{P.conditions_label(s, lang) or ('전체' if lang == 'ko' else 'all flows')} · {P.measure_label(s, lang)}"
        res.append(dict(label=label, q=P.dsl(s)))
    return res


# ---------------------------------------------------------------- raw tier (unvalidated question types)
def group_label(group, key, lang):
    if group == 'PROTOCOL':
        return P.PROTO_NAME.get(key, str(key))
    if group in ('L4_DST_PORT', 'L4_SRC_PORT'):
        return P.SERVICE_BY_PORT.get(key, '')
    return str(key)


def raw(q, result, reason_code, lang, subject=None):
    ko = lang == 'ko'
    kind = P.RAW_REASON.get(reason_code, ('검증 범위 밖', 'outside the validated scope'))[0 if ko else 1]
    text = (f'{kind} 질문은 GuardTel이 검증하지 않은 유형이라 **보류했어요.** 원시 추정값은 카드에서 열어 볼 수 있어요.' if ko else
            f'GuardTel has not validated {kind} questions, so it **withheld** this answer. You can open the raw estimate on the card.')
    warn = (f'GuardTel이 검증하지 않은 질문 유형({kind})이에요. PrvTel 생성 표본에서 바로 계산해 전체 규모로 환산한 값이라 틀릴 수 있어요.' if ko else
            f'GuardTel has not validated this question type ({kind}). These values come straight from PrvTel generated tables, scaled to the full archive, and may be wrong.')
    card = dict(decision='abstain', raw=True, unvalidated=True, unit=P.unit(q, lang), dsl=P.dsl(q), warn=warn,
                withheld='검증되지 않은 질문 유형이라 보류했어요' if ko else 'Unvalidated question type, so it was withheld',
                sub='검증 안 된 유형 · 원시 추정값' if ko else 'Unvalidated type · raw estimate',
                caption=P.caption(q, lang, 'raw_table' if q['group_by'] else 'raw'),
                digits=0 if q['function'] in ('count', 'sum', 'distinct') else 1, percent=q['function'] == 'share')
    if q['group_by']:
        g = q['group_by']
        cols = [P.COL[g][0 if ko else 1], '서비스' if ko else 'Service', P.measure_label(dict(q, group_by=None), lang)]
        card['table'] = dict(cols=cols, rows=[[str(k), group_label(g, k, lang), v] for k, v in result.get('table', [])])
        if g in ('DST_CATEGORY', 'SRC_CATEGORY', 'PROTOCOL'):
            card['table']['cols'][1] = ''
    else:
        card['number'] = result.get('value')
    card['evidence'] = [
        ('계산 위치' if ko else 'Computed on', '생성 표본 (seed 42 풀)' if ko else 'generated tables (seed-42 pools)'),
        ('생성 표본' if ko else 'Generated tables', f"{result['pools']} × {result['rows_per_pool']:,}"),
        ('전체 규모 환산 배율' if ko else 'Scale factor', f"× {result['scale']:g}" if q['function'] in ('count', 'sum') else '—'),
        ('일치하는 생성 행 (풀 평균)' if ko else 'Matching rows (pool mean)', fmt(result.get('support'))),
        ('GuardTel 판정' if ko else 'GuardTel decision', '없음 (검증 범위 밖)' if ko else 'none (outside validated scope)'),
    ]
    return text, card


# ---------------------------------------------------------------- fixed texts
ABOUT = {
    'guardtel': ('GuardTel은 **원본 네트워크 기록을 볼 수 없는 상태**에서 통계 질문에 답할지 판단하는 시스템이에요. PrvTel 생성 모델이 만든 가짜 표(생성 표본)와 요약 통계를 근거로, 질문마다 세 가지 중 하나를 골라요.\n- **MODEL**: Gate가 생성 표본의 모델 추정을 받아들임\n- **SUMMARY**: 요약 통계로 답함\n- **ABSTAIN**: 근거가 부족해 보류함\n목표는 틀린 답을 줄이면서 최대한 많이 답하는 거예요.',
                 'GuardTel decides whether to answer a statistics question **without access to the original network records**. Using tables generated by the PrvTel model and retained summary statistics, it picks one of three decisions per question:\n- **MODEL**: the Gate accepts the model estimate\n- **SUMMARY**: answered from the summary\n- **ABSTAIN**: withheld for lack of evidence\nThe goal is to answer as much as possible while avoiding serious errors.'),
    'prvtel': ('PrvTel은 네트워크 흐름 기록을 학습해 **비슷한 가짜 기록을 만드는 생성 모델**이에요. 이 데모의 모델은 **비사설**(차등 프라이버시 없음)로 학습했고, PrvTel 논문의 수치를 재현했다고 주장하지 않아요.',
               'PrvTel is a **generative model** that learns network-flow records and produces similar synthetic records. The model in this demo is **non-private** (no differential privacy), and we do not claim to reproduce the PrvTel paper results.'),
    'decisions': ('- **MODEL**: Gate 점수가 임계값 이하라 모델 추정을 채택했어요.\n- **SUMMARY**: 모델이 보류되거나 요약과 크게 어긋났지만, 요약 통계가 질문을 지원하고 노이즈 검사를 통과했어요.\n- **ABSTAIN**: 믿을 근거가 없어 보류했어요. 검증되지 않은 질문 유형도 ABSTAIN으로 표시해요. 원시 추정값은 카드에서 열어 볼 수 있지만 틀릴 수 있어요.\nGate 점수는 판단 신호이며 정답일 확률이 아니에요.',
                  '- **MODEL**: the Gate score is at or below the threshold, so the model estimate is accepted.\n- **SUMMARY**: the model was withheld or conflicted, but the summary supports the question and passed the noise check.\n- **ABSTAIN**: no trustworthy evidence. Unvalidated question types are also shown as ABSTAIN; you can open the raw estimate on the card, but it may be wrong.\nThe Gate score is a decision signal, not a probability of being correct.'),
    'privacy': ('이 데모는 **프라이버시를 보장하지 않아요.** 모델은 비사설로 학습했어요. 응답 프로세스는 원본 기록과 정답 파일을 읽지 못하게 감사 훅으로 막지만, 운영체제 수준의 격리는 아니에요. 질문 문장은 해석을 위해 Gemini API로 보내져요. 개인정보는 입력하지 마세요.',
                'This demo gives **no privacy guarantee**. The model is non-private. The serving process is blocked from reading raw records and answer files by audit hooks, which is not an OS sandbox. Your question text is sent to the Gemini API for parsing, so do not type personal information.'),
    'dataset': ('지금 데이터는 **NF-UNSW-NB15-v2**의 흐름 100,000개예요. 쓸 수 있는 열은 출발지·목적지 포트, 프로토콜, 들어온·나간 바이트와 패킷, 지속 시간이에요. **시간, IP, 호스트, 공격 라벨은 없어요.** NF-ToN-IoT는 준비 중이에요.',
                'The current data is **NF-UNSW-NB15-v2**, 100,000 flows. Columns: source/destination port, protocol, incoming/outgoing bytes and packets, duration. **No timestamps, IPs, hosts or attack labels.** NF-ToN-IoT is coming soon.'),
    'team': ('CSE310 GuardTel 팀: Jungu, Yejun, Bilol, Sunghyun.', 'CSE310 GuardTel team: Jungu, Yejun, Bilol, Sunghyun.'),
    'limits': (f"GuardTel은 **정답을 보장하지 않아요.** 최종 평가(질문 144개, seed 3개 평균)에서 hybrid는 {FINAL['hybrid'][0]}%에 답했고, 답한 것 중 {FINAL['hybrid'][1]}%가 심각한 오류였어요. Gate만 쓰면 {FINAL['gate'][0]}% 응답, {FINAL['gate'][1]}% 오류였어요.",
               f"GuardTel **does not guarantee correct answers.** In the final evaluation (144 questions, mean of 3 seeds) the hybrid answered {FINAL['hybrid'][0]}% with {FINAL['hybrid'][1]}% serious errors among answers; the Gate alone answered {FINAL['gate'][0]}% with {FINAL['gate'][1]}%."),
}

EXAMPLES = {
    'ko': ['TCP 흐름은 몇 개야?', 'SSH로 간 TCP 흐름은 몇 개야?', '443번 포트로 들어온 바이트 합계는?', 'UDP 흐름 중 응답 없는 건 몇 개야?',
           '목적지 포트별 흐름 수 상위 5개 보여줘', 'GuardTel이 뭐야?'],
    'en': ['How many TCP flows are there?', 'How many TCP flows went to SSH?', 'Total incoming bytes to port 443?',
           'How many UDP flows got no reply?', 'Top 5 destination ports by flow count', 'What is GuardTel?'],
}

TEXT = {
    'help': ('네트워크 흐름에 대한 질문을 한국어나 영어로 물어보세요. 예: "TCP 흐름은 몇 개야?"\n'
             '- GuardTel이 판정해요: **COUNT**(흐름 수)와 **SUM(IN_BYTES)**(들어온 바이트 합계), 조건 최대 3개\n'
             '- 그 밖의 질문(평균, 중앙값, 상위 N개 등)은 ABSTAIN으로 표시하고, 원시 추정값만 열어 볼 수 있어요\n'
             '- 명령: `/examples` 예시, `/schema` 열과 규칙, `/datasets` 데이터, `/about` 소개, `/mode hybrid|witness` 엔진, `/lang ko|en`, `/reset`\n'
             '- 시간 아카이브가 연결되어 있으면 `/time`으로 흐름 개수나 가장 많은 구간을 조회할 수 있어요.\n'
             '- 쿼리를 직접 써도 돼요: `count where PROTOCOL = 6`',
             'Ask about network flows in English or Korean, e.g. "How many TCP flows are there?"\n'
             '- GuardTel decides **COUNT** (flows) and **SUM(IN_BYTES)** (incoming bytes) with up to 3 conditions\n'
             '- Other questions (mean, median, top N, ...) are shown as ABSTAIN; only a raw estimate can be opened\n'
             '- Commands: `/examples`, `/schema`, `/datasets`, `/about`, `/mode hybrid|witness`, `/lang ko|en`, `/reset`\n'
             '- With a time archive configured, `/time` supports historical flow counts and peak windows.\n'
             '- You can also type a query: `count where PROTOCOL = 6`'),
    'schema': ('**열**: `L4_SRC_PORT` 출발지 포트, `L4_DST_PORT` 목적지 포트, `PROTOCOL` (6 TCP, 17 UDP, 1 ICMP), `IN_BYTES`/`OUT_BYTES` 바이트, `IN_PKTS`/`OUT_PKTS` 패킷, `FLOW_DURATION_MILLISECONDS` 지속 시간\n'
               '**연산자**: `=` `!=` `<` `<=` `>` `>=` (정수)\n'
               '**GuardTel 판정 범위**: COUNT, SUM(IN_BYTES), AND 조건 최대 3개, 한 열은 한 번만\n'
               '**서비스 이름**: ssh 22, dns 53, http 80, https 443, smtp 25, ftp 21, rdp 3389 … (목적지 포트로 바꿔요)',
               '**Columns**: `L4_SRC_PORT`, `L4_DST_PORT`, `PROTOCOL` (6 TCP, 17 UDP, 1 ICMP), `IN_BYTES`/`OUT_BYTES`, `IN_PKTS`/`OUT_PKTS`, `FLOW_DURATION_MILLISECONDS`\n'
               '**Operators**: `=` `!=` `<` `<=` `>` `>=` (integers)\n'
               '**GuardTel scope**: COUNT, SUM(IN_BYTES), up to 3 AND conditions, each column once\n'
               '**Service names**: ssh 22, dns 53, http 80, https 443, smtp 25, ftp 21, rdp 3389 … (mapped to destination ports)'),
    'out_of_scope': ('저는 네트워크 흐름 통계에 대한 질문만 답할 수 있어요. 예를 들어 이렇게 물어보세요.',
                     'I can only answer questions about network-flow statistics. Try one of these:'),
    'not_understood': ('질문을 이해하지 못했어요. 조금 더 구체적으로 물어봐 주세요. 예시를 눌러 봐도 돼요.',
                       "I couldn't understand that question. Please be more specific, or try an example:"),
    'examples': ('이런 질문을 해 보세요.', 'Try these questions:'),
    'reset': ('대화 맥락을 지웠어요. 다음 질문은 처음부터 해석해요.', 'Context cleared. The next question starts fresh.'),
    'lang_ko': ('이제 한국어로 답할게요.', 'I will answer in Korean now.'),
    'lang_en': ('I will answer in English now.', 'I will answer in English now.'),
    'soon': ('아직 준비 중인 기능이에요.', 'This feature is coming soon.'),
    'error': ('질문을 처리하는 중에 문제가 생겼어요. 잠시 뒤에 다시 시도해 주세요.', 'Something went wrong while answering. Please try again.'),
}

UNSUPPORTED = {
    'time': ('이 데이터에는 **시간 정보가 없어서** 날짜나 시간대별 질문에는 답할 수 없어요.', 'This data has **no timestamps**, so I cannot answer questions about dates or times.'),
    'ip': ('이 데이터에는 **IP 주소가 없어서** 답할 수 없어요.', 'This data has **no IP addresses**, so I cannot answer that.'),
    'host': ('이 데이터에는 **호스트 정보가 없어서** 답할 수 없어요.', 'This data has **no host information**, so I cannot answer that.'),
    'label': ('GuardTel의 생성 모델은 **공격 라벨을 학습하지 않아서** 공격 여부에 대한 질문에는 답할 수 없어요.', 'The generative model **did not learn attack labels**, so I cannot answer questions about attacks.'),
    'application': ('이 데이터에는 **포트 외의 앱 정보가 없어요.** 서비스는 포트 번호로만 구분할 수 있어요.', 'This data has **no application names beyond ports**.'),
    'other': ('이 데이터로는 답할 수 없는 질문이에요.', 'This data cannot answer that question.'),
}


def pick(pair, lang):
    return pair[0] if lang == 'ko' else pair[1]
