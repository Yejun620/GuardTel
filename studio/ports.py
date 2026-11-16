"""Port taxonomy: what kind of service a port number usually means.

Data-independent: the list comes from IANA well-known/registered assignments and common
operator practice, NOT from the dataset. Using it to define model categories therefore
spends no privacy budget.

Caveat shown to users: a port is a convention, not proof of the application
(any app can use any port; 443 carries many different apps).

Pure Python (no third-party imports) so both serving code and offline tools can use it.
"""
from collections import Counter
from dataclasses import asdict, dataclass
import random


@dataclass(frozen=True)
class PortInfo:
    port: int
    service: str
    category: str
    protocol: str          # transport protocol(s) the service normally uses
    description: str
    operator_note: str = ''


WEB = 'Web'
INFRA = 'Name & network infrastructure'
REMOTE = 'Remote access & management'
MAIL = 'Email'
FILE = 'File transfer & sharing'
DB = 'Database'
AUTH_VPN = 'Directory, auth & VPN'
REALTIME = 'Real-time communication'
P2P_LEGACY = 'P2P, chat & discovery'
TELEMETRY = 'Telemetry & logging'
SPECIAL = 'Special'
UNLISTED = 'Unlisted'

CATEGORY_ORDER = [WEB, INFRA, REMOTE, MAIL, FILE, DB, AUTH_VPN, REALTIME, P2P_LEGACY, TELEMETRY,
                  SPECIAL, UNLISTED]

KNOWN_PORTS = [
    # Web
    PortInfo(80, 'HTTP', WEB, 'TCP', 'Unencrypted web', 'Web volume; most sites moved to 443'),
    PortInfo(443, 'HTTPS / QUIC', WEB, 'TCP/UDP', 'Encrypted web (QUIC uses UDP)',
             'Usually the largest share of traffic; content is encrypted'),
    PortInfo(8080, 'HTTP alternate', WEB, 'TCP', 'Proxies, development web servers', 'Unexpected exposure risk'),
    PortInfo(8443, 'HTTPS alternate', WEB, 'TCP', 'Alternate encrypted web / admin consoles', ''),
    # Name & infrastructure
    PortInfo(53, 'DNS', INFRA, 'UDP/TCP', 'Domain name lookup (name -> IP)',
             'Every connection starts here; also abused for amplification DDoS'),
    PortInfo(67, 'DHCP server', INFRA, 'UDP', 'Automatic IP address assignment', ''),
    PortInfo(68, 'DHCP client', INFRA, 'UDP', 'Automatic IP address assignment', ''),
    PortInfo(123, 'NTP', INFRA, 'UDP', 'Time synchronisation', 'Needed for correct logs; amplification vector'),
    PortInfo(853, 'DNS over TLS', INFRA, 'TCP', 'Encrypted DNS', ''),
    # Remote access & management
    PortInfo(22, 'SSH', REMOTE, 'TCP', 'Encrypted remote login / file copy', 'Main brute-force target'),
    PortInfo(23, 'Telnet', REMOTE, 'TCP', 'Unencrypted remote login', 'Should normally be closed'),
    PortInfo(3389, 'RDP', REMOTE, 'TCP', 'Windows remote desktop', 'Common ransomware entry point'),
    PortInfo(5900, 'VNC', REMOTE, 'TCP', 'Remote screen sharing', 'Risky if exposed'),
    PortInfo(161, 'SNMP', REMOTE, 'UDP', 'Device status queries', 'Used by network monitoring itself'),
    PortInfo(162, 'SNMP trap', REMOTE, 'UDP', 'Device alerts', ''),
    # Email
    PortInfo(25, 'SMTP', MAIL, 'TCP', 'Mail transfer between servers', 'Watch for spam / infected senders'),
    PortInfo(465, 'SMTPS', MAIL, 'TCP', 'Encrypted mail submission', ''),
    PortInfo(587, 'Mail submission', MAIL, 'TCP', 'Client -> mail server', ''),
    PortInfo(110, 'POP3', MAIL, 'TCP', 'Download mail', ''),
    PortInfo(995, 'POP3S', MAIL, 'TCP', 'Download mail (encrypted)', ''),
    PortInfo(143, 'IMAP', MAIL, 'TCP', 'Read mail on server', ''),
    PortInfo(993, 'IMAPS', MAIL, 'TCP', 'Read mail on server (encrypted)', ''),
    # File transfer & sharing
    PortInfo(20, 'FTP data', FILE, 'TCP', 'File transfer (data channel)', 'Unencrypted; possible exfiltration path'),
    PortInfo(21, 'FTP control', FILE, 'TCP', 'File transfer (commands)', 'Unencrypted; possible exfiltration path'),
    PortInfo(69, 'TFTP', FILE, 'UDP', 'Simple file transfer (device configs)', 'Should not be exposed'),
    PortInfo(445, 'SMB', FILE, 'TCP', 'Windows file sharing', 'Known worm path; block from outside'),
    PortInfo(137, 'NetBIOS name', FILE, 'UDP', 'Legacy Windows naming', ''),
    PortInfo(138, 'NetBIOS datagram', FILE, 'UDP', 'Legacy Windows sharing', ''),
    PortInfo(139, 'NetBIOS session', FILE, 'TCP', 'Legacy Windows sharing', ''),
    PortInfo(111, 'RPC portmapper', FILE, 'TCP/UDP', 'Unix service directory (NFS etc.)', 'Frequent scan target'),
    PortInfo(2049, 'NFS', FILE, 'TCP/UDP', 'Unix network file system', ''),
    # Database
    PortInfo(3306, 'MySQL', DB, 'TCP', 'Database', 'Should not be reachable from outside'),
    PortInfo(5432, 'PostgreSQL', DB, 'TCP', 'Database', 'Should not be reachable from outside'),
    PortInfo(1433, 'MS SQL Server', DB, 'TCP', 'Database', 'Should not be reachable from outside'),
    PortInfo(27017, 'MongoDB', DB, 'TCP', 'Database', 'Should not be reachable from outside'),
    PortInfo(6379, 'Redis', DB, 'TCP', 'In-memory database', 'Should not be reachable from outside'),
    # Directory, auth & VPN
    PortInfo(88, 'Kerberos', AUTH_VPN, 'TCP/UDP', 'Windows domain login', ''),
    PortInfo(389, 'LDAP', AUTH_VPN, 'TCP', 'User directory', ''),
    PortInfo(636, 'LDAPS', AUTH_VPN, 'TCP', 'User directory (encrypted)', ''),
    PortInfo(1812, 'RADIUS auth', AUTH_VPN, 'UDP', 'Network login (e.g. Wi-Fi)', ''),
    PortInfo(1813, 'RADIUS accounting', AUTH_VPN, 'UDP', 'Network login accounting', ''),
    PortInfo(500, 'IPsec IKE', AUTH_VPN, 'UDP', 'VPN key exchange', ''),
    PortInfo(4500, 'IPsec NAT-T', AUTH_VPN, 'UDP', 'VPN through NAT', ''),
    PortInfo(1194, 'OpenVPN', AUTH_VPN, 'UDP', 'VPN', ''),
    PortInfo(51820, 'WireGuard', AUTH_VPN, 'UDP', 'VPN', ''),
    # Real-time communication
    PortInfo(5060, 'SIP', REALTIME, 'UDP/TCP', 'Internet telephony signalling', ''),
    PortInfo(5061, 'SIP over TLS', REALTIME, 'TCP', 'Internet telephony signalling (encrypted)', ''),
    PortInfo(3478, 'STUN/TURN', REALTIME, 'UDP', 'Video-call connection setup', ''),
    # P2P, chat & discovery
    PortInfo(6881, 'BitTorrent', P2P_LEGACY, 'TCP/UDP', 'Peer-to-peer file sharing', 'Bandwidth / copyright concerns'),
    PortInfo(5190, 'AIM / ICQ', P2P_LEGACY, 'TCP', 'Legacy instant messaging', 'Rare today'),
    PortInfo(1900, 'SSDP', P2P_LEGACY, 'UDP', 'Device discovery (UPnP)', 'Amplification vector'),
    PortInfo(5353, 'mDNS', P2P_LEGACY, 'UDP', 'Local device discovery', 'Should stay inside the LAN'),
    PortInfo(11211, 'Memcached', P2P_LEGACY, 'UDP/TCP', 'Cache server', 'Large amplification attacks'),
    # Telemetry & logging
    PortInfo(514, 'Syslog', TELEMETRY, 'UDP', 'Device logs', ''),
    PortInfo(2055, 'NetFlow', TELEMETRY, 'UDP', 'Flow records (like this dataset)', ''),
    PortInfo(4739, 'IPFIX', TELEMETRY, 'UDP', 'Flow records (standard format)', ''),
]
_BY_PORT = {p.port: p for p in KNOWN_PORTS}
assert len(_BY_PORT) == len(KNOWN_PORTS), 'duplicate port in KNOWN_PORTS'

# Buckets for everything not listed. Labels double as model category names.
PORT_ZERO = 'PORT_0'
SYSTEM_OTHER = 'SYSTEM_OTHER'           # 1-1023, unlisted
REGISTERED_OTHER = 'REGISTERED_OTHER'   # 1024-49151, unlisted
EPHEMERAL = 'EPHEMERAL'                 # 49152-65535 (IANA dynamic range)
BUCKETS = {
    PORT_ZERO: (0, 0, 'Port 0',
                'No port number; NetFlow uses 0 for protocols without ports (e.g. ICMP) or malformed traffic'),
    SYSTEM_OTHER: (1, 1023, 'Other system port', 'Well-known range, service not in our list'),
    REGISTERED_OTHER: (1024, 49151, 'Registered / client port',
                       'Unlisted registered service, or a temporary client port '
                       '(Linux picks client ports from 32768-60999)'),
    EPHEMERAL: (49152, 65535, 'Dynamic (ephemeral) port',
                'Temporary port picked by a client for one connection; the number itself has no meaning'),
}
CLASS_LABELS = [str(p.port) for p in KNOWN_PORTS] + list(BUCKETS)   # fixed order, data-independent


def port_class(port):
    """Model category label for a port: the port itself if listed, else a bucket name."""
    port = int(port)
    if port in _BY_PORT:
        return str(port)
    for label, (lo, hi, _, _) in BUCKETS.items():
        if lo <= port <= hi:
            return label
    raise ValueError(f'port out of range 0-65535: {port}')


def class_index(port):
    return CLASS_LABELS.index(port_class(port))


def class_to_port(label, rng=None):
    """Inverse of port_class. Listed ports map back exactly; buckets get a random unlisted
    port from their range (only the bucket is meaningful there)."""
    label = str(label)
    if label.isdigit():
        return int(label)
    lo, hi, _, _ = BUCKETS[label]
    rng = rng or random
    while True:
        port = rng.randint(lo, hi)
        if port not in _BY_PORT:
            return port


def describe(port):
    """Human-readable info for any port number."""
    port = int(port)
    label = port_class(port)
    if label.isdigit():
        info = asdict(_BY_PORT[port])
    else:
        _, _, name, text = BUCKETS[label]
        info = dict(port=port, service=name, category=SPECIAL if label == PORT_ZERO else UNLISTED,
                    protocol='-', description=text, operator_note='')
    info['class'] = label
    return info


def short_label(port):
    """e.g. '21 FTP control (File transfer & sharing)'."""
    d = describe(port)
    return f"{d['port']} {d['service']} ({d['category']})"


def category_shares(ports):
    """Share of flows per service category, in CATEGORY_ORDER."""
    counts = Counter(describe(p)['category'] for p in ports)
    n = sum(counts.values()) or 1
    return {c: counts.get(c, 0) / n for c in CATEGORY_ORDER}


def encode_rows(rows, columns=('L4_SRC_PORT', 'L4_DST_PORT'), suffix='_CLASS'):
    """Replace port columns with category indices (for training input)."""
    out = []
    for r in rows:
        r = dict(r)
        for c in columns:
            r[c + suffix] = class_index(r.pop(c))
        out.append(r)
    return out


def decode_rows(rows, columns=('L4_SRC_PORT', 'L4_DST_PORT'), suffix='_CLASS', seed=0):
    """Turn generated category indices back into port numbers."""
    rng = random.Random(seed)
    out = []
    for r in rows:
        r = dict(r)
        for c in columns:
            r[c] = class_to_port(CLASS_LABELS[int(r.pop(c + suffix))], rng)
        out.append(r)
    return out


# ---- studio helpers ---------------------------------------------------------
SERVICE_BY_PORT = {p.port: p.service for p in KNOWN_PORTS}
CATEGORY_BY_PORT = {p.port: p.category for p in KNOWN_PORTS}


def ports_in_category(category):
    """Listed ports of one category (buckets are handled by range, not by list)."""
    return sorted(p.port for p in KNOWN_PORTS if p.category == category)


def category_of(port):
    port = int(port)
    if port in CATEGORY_BY_PORT:
        return CATEGORY_BY_PORT[port]
    return SPECIAL if port == 0 else UNLISTED


def service_of(port):
    port = int(port)
    if port in SERVICE_BY_PORT:
        return SERVICE_BY_PORT[port]
    return BUCKETS[port_class(port)][2]
