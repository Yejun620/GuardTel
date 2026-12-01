"""Write the parse test set: English question -> the IR it must become.

  python sunghyun_lab/nlq2/make_tests.py      -> sunghyun_lab/nlq2/parse_tests.json

Two piles:
  dev  (build the parser by looking at these)
  test (written separately, in DIFFERENT words; graded once at the end)
Expected IRs follow the conventions at the top of ir.py.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ir import f, not_understood, query, unsupported, whatif  # noqa: E402

TCP, UDP, ICMP = 6, 17, 1
DST, SRC, PR = 'L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL'
TB, TP, DUR = 'TOTAL_BYTES', 'TOTAL_PKTS', 'FLOW_DURATION_MILLISECONDS'
CAT, SVC = 'DST_CATEGORY', 'DST_SERVICE'
KB, MB = 1024, 1024 ** 2
WEB, MAIL, DB = 'Web', 'Email', 'Database'

DEV = [
    # ---- basic counts
    ('basic', 'How many flows are there?', query()),
    ('basic', 'How many TCP flows?', query(filters=[f(PR, 'eq', TCP)])),
    ('basic', 'How many UDP flows were there?', query(filters=[f(PR, 'eq', UDP)])),
    ('basic', 'How many ICMP flows?', query(filters=[f(PR, 'eq', ICMP)])),
    ('basic', 'How many DNS flows?', query(filters=[f(DST, 'eq', 53)])),
    ('basic', 'How many SSH connections?', query(filters=[f(DST, 'eq', 22)])),
    ('basic', 'Number of flows to port 443', query(filters=[f(DST, 'eq', 443)])),
    ('basic', 'How many TCP flows to port 22?', query(filters=[f(PR, 'eq', TCP), f(DST, 'eq', 22)])),
    ('basic', 'How many flows from source port 53?', query(filters=[f(SRC, 'eq', 53)])),
    ('basic', 'How many web flows?', query(filters=[f(CAT, 'eq', WEB)])),
    ('basic', 'How many email flows?', query(filters=[f(CAT, 'eq', MAIL)])),
    ('basic', 'How many database connections?', query(filters=[f(CAT, 'eq', DB)])),
    ('basic', 'Count the UDP flows to DNS', query(filters=[f(PR, 'eq', UDP), f(DST, 'eq', 53)])),
    ('basic', 'How many FTP flows?', query(filters=[f(DST, 'in', [20, 21])])),
    ('basic', 'How many flows with no reply?', query(filters=[f('OUT_PKTS', 'eq', 0)])),
    ('basic', 'How many single-packet flows?', query(filters=[f(TP, 'eq', 1)])),
    ('basic', 'How many TCP flows larger than 1 MB?', query(filters=[f(PR, 'eq', TCP), f(TB, 'gt', MB)])),
    ('basic', 'How many flows under 500 bytes?', query(filters=[f(TB, 'lt', 500)])),
    ('basic', 'How many flows with more than 100 packets?', query(filters=[f(TP, 'gt', 100)])),
    ('basic', 'How many flows longer than 5 seconds?', query(filters=[f(DUR, 'gt', 5000)])),
    ('basic', 'How many UDP flows with no reply?', query(filters=[f(PR, 'eq', UDP), f('OUT_PKTS', 'eq', 0)])),
    ('basic', 'How many flows to port 22 or 23?', query(filters=[f(DST, 'in', [22, 23])])),
    ('basic', 'How many RDP flows?', query(filters=[f(DST, 'eq', 3389)])),
    ('basic', 'How many SMB flows smaller than 128 bytes?', query(filters=[f(DST, 'eq', 445), f(TB, 'lt', 128)])),
    # ---- byte totals
    ('bytes', 'How much traffic went to SSH?', query('sum', TB, [f(DST, 'eq', 22)])),
    ('bytes', 'How much UDP traffic?', query('sum', TB, [f(PR, 'eq', UDP)])),
    ('bytes', 'Total bytes to web servers', query('sum', TB, [f(CAT, 'eq', WEB)])),
    ('bytes', 'How many incoming bytes went to SMTP?', query('sum', 'IN_BYTES', [f(DST, 'eq', 25)])),
    ('bytes', 'How much outgoing traffic did DNS flows send?', query('sum', 'OUT_BYTES', [f(DST, 'eq', 53)])),
    ('bytes', 'Total data volume', query('sum', TB)),
    ('bytes', 'How much traffic was there in total?', query('sum', TB)),
    # ---- packet totals
    ('packets', 'How many packets went to DNS?', query('sum', TP, [f(DST, 'eq', 53)])),
    ('packets', 'Total packets for TCP flows', query('sum', TP, [f(PR, 'eq', TCP)])),
    ('packets', 'How many incoming packets to port 80?', query('sum', 'IN_PKTS', [f(DST, 'eq', 80)])),
    # ---- statistics
    ('stats', 'Average size of UDP flows', query('mean', TB, [f(PR, 'eq', UDP)])),
    ('stats', 'Average duration of TCP flows', query('mean', DUR, [f(PR, 'eq', TCP)])),
    ('stats', 'What is the largest flow?', query('max', TB)),
    ('stats', 'Maximum bytes of a DNS flow', query('max', TB, [f(DST, 'eq', 53)])),
    ('stats', 'Smallest UDP flow', query('min', TB, [f(PR, 'eq', UDP)])),
    ('stats', 'Median size of TCP flows', query('median', TB, [f(PR, 'eq', TCP)])),
    ('stats', '95th percentile of flow duration', query('percentile', DUR, p=95)),
    ('stats', 'What is the longest flow?', query('max', DUR)),
    ('stats', 'How big are DNS flows on average?', query('mean', TB, [f(DST, 'eq', 53)])),
    ('stats', 'Average number of packets per flow', query('mean', TP)),
    ('stats', '90th percentile size of HTTP flows', query('percentile', TB, [f(DST, 'eq', 80)], p=90)),
    # ---- distinct
    ('distinct', 'How many different destination ports are there?', query('distinct', DST)),
    ('distinct', 'How many distinct services are used?', query('distinct', SVC)),
    ('distinct', 'How many unique source ports do UDP flows use?', query('distinct', SRC, [f(PR, 'eq', UDP)])),
    # ---- shares
    ('share', 'What share of flows are UDP?', query('share', filters=[f(PR, 'eq', UDP)], of='flows')),
    ('share', 'What percent of traffic is web?', query('share', filters=[f(CAT, 'eq', WEB)], of='bytes')),
    ('share', 'What fraction of flows have no reply?', query('share', filters=[f('OUT_PKTS', 'eq', 0)], of='flows')),
    ('share', 'Percentage of bytes going to SSH', query('share', filters=[f(DST, 'eq', 22)], of='bytes')),
    # ---- logic: not / or / between / units
    ('logic', 'How many flows not on port 53?', query(filters=[f(DST, 'ne', 53)])),
    ('logic', 'How many non-DNS UDP flows?', query(filters=[f(PR, 'eq', UDP), f(DST, 'ne', 53)])),
    ('logic', 'How many flows between 1 KB and 10 KB?', query(filters=[f(TB, 'between', [KB, 10 * KB])])),
    ('logic', 'How many flows over 10 kilobytes?', query(filters=[f(TB, 'gt', 10 * KB)])),
    ('logic', 'How many TCP or UDP flows?', query(filters=[f(PR, 'in', [TCP, UDP])])),
    ('logic', 'How many flows that are not TCP?', query(filters=[f(PR, 'ne', TCP)])),
    ('logic', 'How many flows except web?', query(filters=[f(CAT, 'ne', WEB)])),
    ('logic', 'How many flows with at least 2 packets and at most 10 packets?',
     query(filters=[f(TP, 'ge', 2), f(TP, 'le', 10)])),
    ('logic', 'How many flows bigger than 2 megabytes?', query(filters=[f(TB, 'gt', 2 * MB)])),
    ('logic', 'UDP flows to DNS or NTP', query(filters=[f(PR, 'eq', UDP), f(DST, 'in', [53, 123])])),
    # ---- group by
    ('group', 'Traffic per protocol', query('sum', TB, group_by=PR)),
    ('group', 'Flows by service', query(group_by=SVC)),
    ('group', 'Break down flows by protocol', query(group_by=PR)),
    ('group', 'Number of flows per destination port', query(group_by=DST)),
    ('group', 'Average flow size for each protocol', query('mean', TB, group_by=PR)),
    ('group', 'How many flows per category?', query(group_by=CAT)),
    ('group', 'Bytes per service for TCP', query('sum', TB, [f(PR, 'eq', TCP)], group_by=SVC)),
    # ---- top N / which / compare / ratio
    ('top', 'Top 5 ports by number of flows', query(group_by=DST, order='desc', limit=5)),
    ('top', 'Which port gets the most traffic?', query('sum', TB, group_by=DST, order='desc', limit=1)),
    ('top', 'Which service has the most flows?', query(group_by=SVC, order='desc', limit=1)),
    ('top', 'Top 3 services by traffic', query('sum', TB, group_by=SVC, order='desc', limit=3)),
    ('top', 'Which protocol is used the least?', query(group_by=PR, order='asc', limit=1)),
    ('top', 'Are there more TCP or UDP flows?',
     query(filters=[f(PR, 'in', [TCP, UDP])], group_by=PR, order='desc', limit=1)),
    ('top', 'What is the ratio of TCP to UDP flows?',
     query(filters=[f(PR, 'in', [TCP, UDP])], group_by=PR, shape='ratio')),
    ('top', 'Top 10 source ports', query(group_by=SRC, order='desc', limit=10)),
    ('top', 'Which service has the longest flows on average?',
     query('mean', DUR, group_by=SVC, order='desc', limit=1)),
    ('top', 'Does DNS or HTTP have more traffic?',
     query('sum', TB, [f(DST, 'in', [53, 80])], group_by=SVC, order='desc', limit=1)),
    # ---- the data cannot answer these
    ('unsupported', 'How many flows in the last 5 hours?', unsupported('no timestamps in the data')),
    ('unsupported', 'Traffic from 10.0.0.5', unsupported('no IP addresses in the data')),
    ('unsupported', 'Flows on November 3', unsupported('no dates in the data')),
    ('unsupported', 'Which host sends the most traffic?', unsupported('no hosts in the data')),
    ('unsupported', 'How much YouTube traffic?', unsupported('no application names, only ports')),
    ('unsupported', 'What is the average latency?', unsupported('no latency in the data')),
    ('unsupported', 'How many flows per hour?', unsupported('no timestamps in the data')),
    # ---- not a data question
    ('nonsense', 'Is the network healthy?', not_understood('not a measurable question')),
    ('nonsense', 'Tell me something interesting', not_understood('not a measurable question')),
    ('nonsense', 'How many purple flows?', not_understood('unknown word: purple')),
    # ---- firewall what-if
    ('whatif', 'What if we block SSH?', whatif([f(DST, 'eq', 22)])),
    ('whatif', 'What if we block port 23 and 3389?', whatif([f(DST, 'in', [23, 3389])])),
    ('whatif', 'What happens if the firewall denies UDP?', whatif([f(PR, 'eq', UDP)])),
    ('whatif', 'What if we block SMB and RDP?', whatif([f(DST, 'in', [445, 3389])])),
]

TEST = [
    ('basic', 'Give me the total number of flows', query()),
    ('basic', 'How many connections used TCP?', query(filters=[f(PR, 'eq', TCP)])),
    ('basic', 'count of udp', query(filters=[f(PR, 'eq', UDP)])),
    ('basic', 'How many sessions hit port 8080?', query(filters=[f(DST, 'eq', 8080)])),
    ('basic', 'How many flows went to the SSH service?', query(filters=[f(DST, 'eq', 22)])),
    ('basic', 'How many lookups went to DNS over UDP?', query(filters=[f(PR, 'eq', UDP), f(DST, 'eq', 53)])),
    ('basic', 'How many mail flows?', query(filters=[f(CAT, 'eq', MAIL)])),
    ('basic', 'How many unanswered flows are there?', query(filters=[f('OUT_PKTS', 'eq', 0)])),
    ('basic', 'How many flows above 5 MB?', query(filters=[f(TB, 'gt', 5 * MB)])),
    ('basic', 'How many flows shorter than 1 second?', query(filters=[f(DUR, 'lt', 1000)])),
    ('basic', 'How many TCP connections from source port 80?', query(filters=[f(PR, 'eq', TCP), f(SRC, 'eq', 80)])),
    ('basic', 'How many telnet sessions?', query(filters=[f(DST, 'eq', 23)])),
    ('bytes', 'How many bytes did FTP transfer?', query('sum', TB, [f(DST, 'in', [20, 21])])),
    ('bytes', 'What is the total incoming volume for HTTPS?', query('sum', 'IN_BYTES', [f(DST, 'eq', 443)])),
    ('packets', 'Sum of packets sent to port 25', query('sum', TP, [f(DST, 'eq', 25)])),
    ('bytes', 'How much data did ICMP use?', query('sum', TB, [f(PR, 'eq', ICMP)])),
    ('stats', "What's the mean size of a TCP flow?", query('mean', TB, [f(PR, 'eq', TCP)])),
    ('stats', 'Biggest DNS flow', query('max', TB, [f(DST, 'eq', 53)])),
    ('stats', 'What is the minimum duration of UDP flows?', query('min', DUR, [f(PR, 'eq', UDP)])),
    ('stats', 'Median duration of web flows', query('median', DUR, [f(CAT, 'eq', WEB)])),
    ('stats', '99th percentile of flow size', query('percentile', TB, p=99)),
    ('stats', 'How long do SSH flows last on average?', query('mean', DUR, [f(DST, 'eq', 22)])),
    ('distinct', 'How many different services appear?', query('distinct', SVC)),
    ('distinct', 'Number of unique destination ports for TCP', query('distinct', DST, [f(PR, 'eq', TCP)])),
    ('share', 'What proportion of flows are TCP?', query('share', filters=[f(PR, 'eq', TCP)], of='flows')),
    ('share', 'How much of the traffic, in percent, goes to email?',
     query('share', filters=[f(CAT, 'eq', MAIL)], of='bytes')),
    ('share', 'What percentage of flows are single-packet?', query('share', filters=[f(TP, 'eq', 1)], of='flows')),
    ('logic', "How many flows that aren't DNS?", query(filters=[f(DST, 'ne', 53)])),
    ('logic', 'UDP flows excluding port 53', query(filters=[f(PR, 'eq', UDP), f(DST, 'ne', 53)])),
    ('logic', 'How many flows from 100 bytes to 1 KB?', query(filters=[f(TB, 'between', [100, KB])])),
    ('logic', 'How many flows over 64 kilobytes?', query(filters=[f(TB, 'gt', 64 * KB)])),
    ('logic', 'How many ICMP or UDP flows?', query(filters=[f(PR, 'in', [ICMP, UDP])])),
    ('logic', 'Flows with fewer than 3 packets', query(filters=[f(TP, 'lt', 3)])),
    ('group', 'Show traffic for each service', query('sum', TB, group_by=SVC)),
    ('group', 'Count flows grouped by protocol', query(group_by=PR)),
    ('group', 'Average size per category', query('mean', TB, group_by=CAT)),
    ('group', 'Packets per protocol', query('sum', TP, group_by=PR)),
    ('top', 'What are the 5 busiest ports?', query(group_by=DST, order='desc', limit=5)),
    ('top', 'Which destination port receives the most bytes?', query('sum', TB, group_by=DST, order='desc', limit=1)),
    ('top', 'List the top 3 protocols by traffic', query('sum', TB, group_by=PR, order='desc', limit=3)),
    ('top', 'Which category has the fewest flows?', query(group_by=CAT, order='asc', limit=1)),
    ('top', 'Is there more UDP or ICMP traffic?',
     query('sum', TB, [f(PR, 'in', [UDP, ICMP])], group_by=PR, order='desc', limit=1)),
    ('top', 'TCP to UDP ratio', query(filters=[f(PR, 'in', [TCP, UDP])], group_by=PR, shape='ratio')),
    ('unsupported', 'How much traffic did 192.168.1.10 send?', unsupported('no IP addresses in the data')),
    ('unsupported', 'How many flows yesterday?', unsupported('no dates in the data')),
    ('unsupported', 'Which user downloaded the most?', unsupported('no users in the data')),
    ('unsupported', 'How many Netflix flows?', unsupported('no application names, only ports')),
    ('nonsense', 'Make it better', not_understood('not a measurable question')),
    ('nonsense', 'How many blue flows?', not_understood('unknown word: blue')),
    ('whatif', 'What if the firewall blocks telnet?', whatif([f(DST, 'eq', 23)])),
    ('whatif', 'Simulate blocking port 445', whatif([f(DST, 'eq', 445)])),
]


def main():
    out = {'conventions': 'see ir.py docstring',
           'dev': [{'id': f'd{i:03d}', 'type': t, 'text': q, 'expect': ir} for i, (t, q, ir) in enumerate(DEV, 1)],
           'test': [{'id': f't{i:03d}', 'type': t, 'text': q, 'expect': ir} for i, (t, q, ir) in enumerate(TEST, 1)]}
    p = Path(__file__).resolve().parent / 'parse_tests.json'
    p.write_text(json.dumps(out, indent=1))
    print(f"dev {len(out['dev'])}  test {len(out['test'])}  -> {p}")


if __name__ == '__main__':
    main()
