"""Interactive GuardTel-3 demo in the terminal.

  python sunghyun_lab/guard3/demo.py                      # interactive
  python sunghyun_lab/guard3/demo.py "How many DNS flows?" # one question

Serving-only: uses the retained model, the cheat sheet (artifacts/summary_table.json) and the frozen
settings (artifacts/frozen.json). It never reads raw data or truth files.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / 'src'):
    sys.path.insert(0, str(p))

from studio.engine import Studio, describe  # noqa: E402
from studio.guard3 import Summary, decide, signals  # noqa: E402
from studio.nlq import CATEGORY_ALIASES, SERVICE_ALIASES, parse  # noqa: E402
from studio.whatif import simulate  # noqa: E402

ART = Path(__file__).resolve().parent / 'artifacts'
EXAMPLES = [
    ('Easy, should be answered', 'How many DNS flows were there?'),
    ('Whole category (cheat sheet can help)', 'How many web flows?'),
    ('Protocol + size', 'How many TCP flows larger than 1 MB?'),
    ('Model blind spot', 'How many TCP flows to port 22?'),
    ('Model and cheat sheet disagree', 'How many flows to port 5190?'),
    ('Unstable -> abstain', 'Average size of UDP flows'),
    ('Share of all traffic', 'What share of flows are UDP with no reply?'),
    ('Many conditions', 'How many TCP flows to port 80 with more than 10 packets?'),
    ('Email traffic volume', 'How much traffic went to email?'),
    ('Firewall what-if', 'What if we block SMB and RDP?'),
]
HELP = """
How to ask (English). Mix and match these pieces:
  WHAT       how many ... / what share of ... / how much traffic ... / average size of ... / average duration of ...
  PROTOCOL   tcp, udp, icmp
  SERVICE    dns, http, https, ssh, smtp, ftp, smb, rdp, mysql ...   (type 'services' for all)
  CATEGORY   web, email, database, remote access, file sharing, vpn, voip, p2p
  PORT       to port 445 / from source port 53
  SIZE       larger than 1 MB / under 500 bytes / over 10 KB
  PACKETS    more than 10 packets / single-packet
  REPLY      with no reply / unanswered
  WHAT-IF    what if we block ssh / what if we block port 23 and 3389
Commands:  1-10 = run an example | examples | help | services | clues (on/off) | quit (or empty line)
"""
ICON = {'ANSWER': '✅ ANSWER ', 'SUMMARY': '📋 SUMMARY', 'ABSTAIN': '🚫 ABSTAIN'}
EXPLAIN = {'ANSWER': 'GuardTel trusts the model here.',
           'SUMMARY': 'The model looked risky, so the privacy-protected cheat sheet answered instead.',
           'ABSTAIN': 'GuardTel thinks any answer here would be unreliable.'}


def fmt(x, f):
    if x is None:
        return '-'
    if f == 'share':
        return f'{x:.1%}'
    return f'{x:,.1f}' if f == 'mean' else f'{x:,.0f}'


class Demo:
    def __init__(self):
        frozen = json.loads((ART / 'frozen.json').read_text())['three_way']
        self.params = {'lambda': float(frozen['lambda']), 'threshold': float(frozen['threshold']),
                       'direct_check': True}   # Version 2: R1 blind-spot rule
        print('Loading the PrvTel model (about 5-10 seconds)...')
        self.studio, self.summary = Studio(), Summary(ART / 'summary_table.json')
        self.clues = True

    def ask(self, text):
        p = parse(text)
        print('\n' + '─' * 72)
        print(f'❓ {text}')
        if p['intent'] == 'whatif':
            return self.whatif(p)
        q = p['query']
        f = q['aggregate']['function']
        print(f'   Read as : {describe(q)}')
        if p['ignored']:
            print(f"   Ignored : {', '.join(p['ignored'])}  (rephrase if these words mattered)")
        s = signals(self.studio, self.summary, q)
        d = decide(s, self.params)
        tag = '  (R1 blind-spot rule)' if d.get('rule') == 'R1' else ''
        print(f"\n   {ICON[d['decision']]}  →  {fmt(d['answer'], f)}{tag}")
        print(f"   {EXPLAIN[d['decision']]}")
        print(f"   Why     : {d['reason']}")
        if d.get('suggestion'):
            print(f"   Try     : {d['suggestion']}")
        disagree = (d['decision'] == 'ANSWER' and s['fits'] and s['summary_answer'] is not None and
                    abs(s['summary_answer'] - (s['estimate'] or 0)) > max(0.5 * abs(s['summary_answer']), 10))
        if disagree:
            print(f"   ⚠️  The cheat sheet says {fmt(s['summary_answer'], f)}. The model may have a blind spot here.")
        if self.clues:
            print(f"   Clues   : model {fmt(s['estimate'], f)} | batch spread {s['spread']:.2f} "
                  f"(risky above {self.params['threshold']:.2f}) | matching fake rows per table {s['rows']:.0f}/4000")
            print(f"             cheat sheet: "
                  f"{fmt(s['summary_answer'], f) if s['fits'] else 'cannot answer this exact question'}")

    def whatif(self, p):
        rule = p['rules'][0]
        if not (rule['ports'] or rule['category'] or rule['protocol']):
            print('   I could not tell what to block. Try: what if we block ssh / port 445 / web')
            return
        r = simulate(self.studio, p['rules'])
        print(f"   Rule    : {r['rules'][0]}")
        print(f"\n   🧱 Would have blocked about {r['blocked_flows']:,.0f} flows "
              f"({r['flow_share']:.1%} of flows, {r['byte_share']:.1%} of bytes)")
        print(f"   Range across fake tables: {r['blocked_flows_range'][0]:,.0f} – {r['blocked_flows_range'][1]:,.0f}")
        print(f"   Trust   : {r['trust']['label']} — {r['trust']['reason']}")
        if r['blocked_flows'] == 0:
            print('   ⚠️  0 can mean "no such traffic" OR "the model never learned this service".')

    def loop(self):
        print(HELP)
        self.list_examples()
        while True:
            try:
                text = input('\nAsk a question (or a number, help, quit) > ').strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            low = text.lower()
            if low in ('', 'quit', 'exit', 'q'):
                break
            if low == 'help':
                print(HELP)
            elif low == 'examples':
                self.list_examples()
            elif low == 'services':
                print('   Services :', ', '.join(sorted(k for k, v in SERVICE_ALIASES.items() if v)))
                print('   Categories:', ', '.join(sorted(CATEGORY_ALIASES)))
            elif low.startswith('clues'):
                self.clues = not self.clues if low == 'clues' else low.endswith('on')
                print(f"   Clues are now {'ON' if self.clues else 'OFF'}.")
            elif low.isdigit() and 1 <= int(low) <= len(EXAMPLES):
                self.ask(EXAMPLES[int(low) - 1][1])
            else:
                self.ask(text)
        print('Bye!')

    def list_examples(self):
        print('Examples (type the number):')
        for i, (label, q) in enumerate(EXAMPLES, 1):
            print(f'  {i:>2}. {q:<58} [{label}]')


def main():
    demo = Demo()
    if len(sys.argv) > 1:
        demo.ask(' '.join(sys.argv[1:]))
    else:
        demo.loop()


if __name__ == '__main__':
    main()
