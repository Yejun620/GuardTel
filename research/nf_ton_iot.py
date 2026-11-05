"""Source inspection and bounded development loading; no query scoring CLI."""
import argparse
from bisect import bisect_right
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import io
from itertools import islice
import json
from pathlib import Path
import zipfile

CONFIG = Path(__file__).with_name('nf_ton_iot_source_config.json')
DEVELOPMENT_ROWS = 50000


def load_config():
    return json.loads(CONFIG.read_text())


def integer(value):
    if isinstance(value, bool):
        raise ValueError('Boolean is not a telemetry amount')
    try:
        number = Decimal(str(value).strip())
    except InvalidOperation as error:
        raise ValueError('Invalid telemetry integer') from error
    if not number.is_finite() or number < 0 or number != number.to_integral_value():
        raise ValueError('Require finite nonnegative integer units')
    return int(number)


def encode_row(row, cfg=None):
    """Return four category codes; never use IPs, attack labels or row statistics."""
    cfg = cfg or load_config()
    protocol = integer(row['PROTOCOL'])
    if protocol > 255:
        raise ValueError('Protocol is not an IP protocol byte')
    port = integer(row[cfg['port_column']])
    if port > 65535:
        raise ValueError('Port outside transport domain')
    p = cfg['protocol_values'].index(protocol) if protocol in cfg['protocol_values'] else 3
    d = cfg['port_values'].index(port) if port in cfg['port_values'] else 5
    amount = min(sum(integer(row[k]) for k in cfg['byte_columns']), cfg['byte_cap'])
    packets = min(sum(integer(row[k]) for k in cfg['packet_columns']), cfg['packet_cap'])
    return p, d, bisect_right(cfg['byte_edges'], amount) - 1, bisect_right(cfg['packet_edges'], packets) - 1


def serving_encoding(cfg=None):
    cfg = cfg or load_config()
    return {key: cfg[key] for key in (
        'fields', 'protocol_values', 'protocol_labels', 'port_column', 'port_values',
        'port_labels', 'byte_columns', 'packet_columns', 'byte_cap', 'packet_cap',
        'byte_edges', 'packet_edges', 'numeric_policy')}


def inspect_archive(path):
    path = Path(path)
    cfg = load_config()
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            sha.update(chunk)
    if sha.hexdigest() != cfg['archive_sha256']:
        raise ValueError('Archive checksum mismatch')
    member_hash = hashlib.sha256()
    publisher_hash = hashlib.sha1()
    with zipfile.ZipFile(path) as archive, archive.open(cfg['member']) as stream:
        header = stream.readline()
        columns = next(csv.reader([header.decode('utf-8-sig').strip()]))
        if columns != cfg['header']:
            raise ValueError('Source schema changed')
        lines = header.count(b'\n')
        last = header[-1:]
        member_hash.update(header)
        publisher_hash.update(header)
        while chunk := stream.read(1024 * 1024):
            member_hash.update(chunk)
            publisher_hash.update(chunk)
            lines += chunk.count(b'\n')
            last = chunk[-1:]
    if member_hash.hexdigest() != cfg['member_sha256'] or publisher_hash.hexdigest() != cfg['publisher_member_sha1']:
        raise ValueError('CSV member checksum mismatch')
    physical_rows = lines + int(last not in (b'', b'\n')) - 1
    if physical_rows != cfg['physical_data_lines']:
        raise ValueError('Physical line count mismatch')
    return dict(archive_sha256=sha.hexdigest(), member_sha256=member_hash.hexdigest(),
                publisher_sha1_verified=True, header=columns, physical_data_lines=physical_rows,
                scope='Only checksums/header/physical lines; no records profiled, encoded or queried')


def _read_development_records(stream, cfg, expected_rows):
    """Parse a hard physical-line bound, including when CSV quoting is malformed.

    Only this internal helper takes a row count, for small fixture tests. No
    public loader offset, split, limit, checksum bypass or final-read option.
    """
    import numpy as np
    # islice prevents even a quoted field from consuming the next block's lines.
    reader = csv.reader(islice(stream, expected_rows + 1), strict=True)
    try:
        header = next(reader)
    except (StopIteration, csv.Error, UnicodeError) as error:
        raise ValueError('Development header is missing or malformed') from error
    if header != cfg['header'] or len(set(header)) != len(header) or reader.line_num != 1:
        raise ValueError('Development header does not match pinned single-line schema')
    encoded = np.empty((expected_rows, 4), dtype=np.uint8)
    for index in range(expected_rows):
        # Never expose raw values, identifiers or labels in error messages.
        try:
            values = next(reader)
        except StopIteration as error:
            raise ValueError(f'Development block is short: expected {expected_rows} records, got {index}') from error
        except (csv.Error, UnicodeError) as error:
            raise ValueError(f'Malformed development CSV at record {index}') from error
        if reader.line_num != index + 2 or len(values) != len(header) or any('\0' in v for v in values):
            raise ValueError(f'Invalid development record structure at record {index}')
        try:
            codes = encode_row(dict(zip(header, values, strict=True)), cfg)
        except (KeyError, ValueError, ArithmeticError, TypeError) as error:
            raise ValueError(f'Invalid development encoding at record {index}') from error
        domain = (4, 6, len(cfg['byte_edges']) - 1, len(cfg['packet_edges']) - 1)
        if any(type(c) is not int or not 0 <= c < bound or c > 255 for c, bound in zip(codes, domain, strict=True)):
            raise ValueError('Development encoding exceeds declared category domain')
        encoded[index] = codes
    # Do not call next(reader) to check EOF: that would touch the next block.
    return encoded


def load_development(archive_path):
    """Validate and encode exactly rows [0,50000), returning (array, provenance).

    Source identity is verified using full opaque-byte hashes. CSV parsing and
    encoding are restricted to the header and development physical lines.
    Nothing is returned if any record fails; no records are skipped or replaced.
    Excluded columns are checked structurally, not interpreted as model features.
    """
    archive_path = Path(archive_path)
    cfg = load_config()
    def identity():
        s = archive_path.stat()
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns
    before = identity()
    inspected = inspect_archive(archive_path)
    with zipfile.ZipFile(archive_path) as archive:
        if archive.namelist().count(cfg['member']) != 1:
            raise ValueError('Expected one unambiguous source CSV member')
        with archive.open(cfg['member']) as binary, io.TextIOWrapper(binary, encoding='utf-8-sig', newline='') as stream:
            encoded = _read_development_records(stream, cfg, DEVELOPMENT_ROWS)
    if identity() != before:
        raise ValueError('Source archive changed during development loading')
    encoding = serving_encoding(cfg)
    encoding_blob = json.dumps(encoding, sort_keys=True, separators=(',', ':')).encode()
    provenance = dict(dataset=cfg['dataset'], role='development', start_row=0,
                      stop_row=DEVELOPMENT_ROWS, rows=len(encoded),
                      archive_sha256=inspected['archive_sha256'],
                      member_sha256=inspected['member_sha256'], member=cfg['member'],
                      source_config_sha256=hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
                      loader_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      encoding_sha256=hashlib.sha256(encoding_blob).hexdigest(),
                      encoded_sha256=hashlib.sha256(encoded.tobytes(order='C')).hexdigest(),
                      fields=cfg['fields'], domain=[4, 6, len(cfg['byte_edges']) - 1, len(cfg['packet_edges']) - 1],
                      dtype=encoded.dtype.str, shape=list(encoded.shape),
                      dropped_records=0, replaced_records=0,
                      scope='Development encoding validation only; no query scoring/model fitting',
                      parsing_boundary='header plus exactly 50000 physical data lines; no later records parsed')
    return encoded, provenance


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--development', action='store_true', help='Validate/encode only the first 50000 rows; print provenance only')
    args = parser.parse_args()
    if args.development:
        _, provenance = load_development(args.archive)
        print(json.dumps(provenance, indent=2))
    else:
        print(json.dumps(inspect_archive(args.archive), indent=2))
