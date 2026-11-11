"""Record-disjoint reference utilities for a separately frozen transfer study.

This module never fits a model or chooses a cutoff. Call the source reader only
after synthetic features and decisions have been sealed. Distinct row indices
do not imply distinct values, traffic entities, timestamps or independent draws.
"""
import ast
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import os
from pathlib import Path
import random
import struct

from .query_spec import FIELDS, validate_rows


def _digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            sha.update(block)
    return sha.hexdigest()


def _indices(values, total_rows=None):
    values = list(values)
    if (any(type(i) is not int or i < 0 for i in values)
            or len(set(values)) != len(values)
            or (total_rows is not None and any(i >= total_rows for i in values))):
        raise ValueError('Source indices must be unique nonnegative integer row IDs in range')
    return sorted(values)


def reserve_indices(total_rows, excluded_indices, count, seed=2026111101):
    """Uniform fixed-seed rejection sampling, without reading record values."""
    if (type(total_rows) is not int or total_rows <= 0 or type(count) is not int
            or count <= 0 or type(seed) is not int):
        raise ValueError('Positive integer source/count and integer seed required')
    excluded = set(_indices(excluded_indices, total_rows))
    if count > total_rows - len(excluded):
        raise ValueError('Insufficient unused source rows')
    rng = random.Random(seed)
    chosen = set()
    while len(chosen) < count:
        index = rng.randrange(total_rows)
        if index not in excluded:
            chosen.add(index)
    return sorted(chosen)


def load_source_indices(path, expected_sha256, expected_count):
    """Read a pinned one-dimensional signed-int64 NPY without NumPy/pickle."""
    if type(expected_count) is not int or expected_count <= 0:
        raise ValueError('Positive expected source-index count required')
    path = Path(path)
    if _digest(path) != expected_sha256:
        raise ValueError('Training source-index hash mismatch')
    with path.open('rb') as stream:
        if stream.read(6) != b'\x93NUMPY':
            raise ValueError('NPY source indices required')
        version = stream.read(2)
        if version == b'\x01\x00':
            length_bytes, fmt, encoding = 2, '<H', 'latin1'
        elif version in (b'\x02\x00', b'\x03\x00'):
            length_bytes, fmt, encoding = 4, '<I', 'utf8' if version[0] == 3 else 'latin1'
        else:
            raise ValueError('Unsupported NPY source-index version')
        raw_length = stream.read(length_bytes)
        if len(raw_length) != length_bytes:
            raise ValueError('Truncated NPY header length')
        length = struct.unpack(fmt, raw_length)[0]
        if not 1 <= length <= 65536:
            raise ValueError('Unexpected NPY header length')
        try:
            header = ast.literal_eval(stream.read(length).decode(encoding).strip())
        except (ValueError, SyntaxError, UnicodeError):
            raise ValueError('Malformed NPY source-index header') from None
        if (type(header) is not dict or set(header) != {'descr', 'fortran_order', 'shape'}
                or header['descr'] not in ('<i8', '>i8') or header['fortran_order'] is not False
                or type(header['shape']) is not tuple or header['shape'] != (expected_count,)
                or type(header['shape'][0]) is not int):
            raise ValueError('Source indices require a one-dimensional signed-int64 NPY')
        payload = stream.read(expected_count * 8 + 1)
        if len(payload) != expected_count * 8:
            raise ValueError('NPY source-index payload length mismatch')
        endian = '<' if header['descr'] == '<i8' else '>'
        indices = [value[0] for value in struct.iter_unpack(endian + 'q', payload)]
    if _digest(path) != expected_sha256:
        raise ValueError('Training source indices changed while reading')
    ordered = _indices(indices)
    if indices != ordered:
        raise ValueError('Training source indices must preserve increasing source order')
    return ordered


def _project(row):
    converted = {}
    try:
        for field in FIELDS:
            value = Decimal(row[field])
            if (not value.is_finite() or value < 0 or value > 2**63 - 1
                    or value != value.to_integral_value()):
                raise ValueError('Invalid projected integer')
            converted[field] = int(value)
    except (InvalidOperation, ValueError, TypeError, KeyError):
        raise ValueError('Reserved/training row has invalid selected integer fields') from None
    validate_rows([converted])
    return converted


def read_projected_reference(path, indices, *, expected_sha256,
                             expected_total_rows, expected_columns,
                             training_indices, expected_training_selected_sha256):
    """Validate a pinned source and project only training/reserved records.

    Training rows are reconstructed solely to bind source IDs to the already
    selected training CSV. Value overlaps are counted and never filtered out.
    Returned rows and index lists belong in private run files, not public docs.
    """
    if type(expected_total_rows) is not int or expected_total_rows <= 0:
        raise ValueError('Positive source row count required')
    indices = _indices(indices, expected_total_rows)
    training = _indices(training_indices, expected_total_rows)
    if not indices or not training or set(indices) & set(training):
        raise ValueError('Nonempty disjoint training and reference row IDs required')
    columns = list(expected_columns)
    if (not columns or any(type(c) is not str for c in columns)
            or len(set(columns)) != len(columns) or not set(FIELDS) <= set(columns)):
        raise ValueError('Unique pinned source schema containing selected fields required')
    path = Path(path)
    if _digest(path) != expected_sha256:
        raise ValueError('Raw source hash mismatch before reference access')
    wanted, training_set = set(indices), set(training)
    reference_rows, training_rows = [], []
    reference_full, training_full = [], set()
    count = 0
    with path.open(newline='', encoding='utf8') as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != columns:
            raise ValueError('Raw source schema differs from pinned columns')
        for index, row in enumerate(reader):
            count = index + 1
            if count > expected_total_rows:
                raise ValueError('Raw source contains excess records')
            if index not in wanted and index not in training_set:
                continue
            if None in row or any(value is None for value in row.values()):
                raise ValueError('Malformed reserved/training source row width')
            projected = _project(row)
            full_hash = hashlib.sha256(json.dumps([row[c] for c in columns],
                                       separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
            if index in training_set:
                training_rows.append(projected)
                training_full.add(full_hash)
            else:
                reference_rows.append(projected)
                reference_full.append(full_hash)
    if (count != expected_total_rows or len(reference_rows) != len(indices)
            or len(training_rows) != len(training)):
        raise ValueError('Raw source/reference/training record count mismatch')
    if _digest(path) != expected_sha256:
        raise ValueError('Raw source changed during reference projection')
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(training_rows)
    selected_hash = hashlib.sha256(buffer.getvalue().encode('utf8')).hexdigest()
    if selected_hash != expected_training_selected_sha256:
        raise ValueError('Source indices do not reconstruct the pinned training selection')
    training_values = {tuple(row[c] for c in FIELDS) for row in training_rows}
    provenance = dict(source_sha256=expected_sha256, source_rows=count,
                      reference_rows=len(reference_rows), training_rows=len(training_rows),
                      training_selected_sha256=selected_hash,
                      reference_source_indices_sha256=hashlib.sha256(
                          json.dumps(indices, separators=(',', ':')).encode()).hexdigest(),
                      projected_training_overlap_count=sum(
                          tuple(row[c] for c in FIELDS) in training_values for row in reference_rows),
                      full_row_training_overlap_count=sum(value in training_full for value in reference_full),
                      full_row_overlap_semantics='Exact original text in all pinned source columns; no deduplication')
    return reference_rows, provenance


def require_absent(paths):
    for path in map(Path, paths):
        if path.exists() or path.is_symlink():
            raise FileExistsError('Preserve existing transfer attempt/output: ' + str(path))


def write_private_new(path, value):
    """Exclusive private JSON creation; an interrupted attempt stays reserved."""
    path = Path(path)
    payload = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf8')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(payload)


def _names(names):
    names = list(names)
    if (not names or len(set(names)) != len(names) or any(
            type(name) is not str or Path(name).name != name or name in ('.', '..') for name in names)):
        raise ValueError('Unique local seal filenames required')
    return sorted(names)


def seal_files(directory, names, flag):
    if type(flag) is not str or not flag or flag == 'sha256':
        raise ValueError('Explicit pre-access seal flag required')
    directory = Path(directory)
    names = _names(names)
    if any((directory / name).is_symlink() or not (directory / name).is_file() for name in names):
        raise ValueError('Seal inputs must be existing regular local files')
    return {flag: False, 'sha256': {name: _digest(directory / name) for name in names}}


def verify_seal(directory, seal, names, flag):
    expected = seal_files(directory, names, flag)
    if (type(seal) is not dict or set(seal) != {flag, 'sha256'}
            or seal[flag] is not False or seal['sha256'] != expected['sha256']):
        raise ValueError('Incomplete or changed pre-access transfer seal')
