"""Dependency-free integration demo. It replays non-private synthetic rows; it does not train or load a VAE."""
import csv
import hashlib
import json
import math
import operator
from pathlib import Path
import random


OPERATORS = {'eq': operator.eq, 'ne': operator.ne, 'lt': operator.lt,
             'le': operator.le, 'gt': operator.gt, 'ge': operator.ge}


class CsvReplayGenerator:
    """Temporary team interface: sample(seed, n_rows) -> list of numeric rows.

    The bundled CSV comes from a completed non-private model. Sampling replays
    that fixed CSV with replacement; it is not fresh neural-model inference.
    """

    def __init__(self, directory):
        directory = Path(directory)
        self.manifest = json.loads((directory / 'manifest.json').read_text())
        path = directory / 'synthetic_preview.csv'
        if hashlib.sha256(path.read_bytes()).hexdigest() != self.manifest['csv_sha256']:
            raise ValueError('Synthetic demo fixture checksum mismatch.')
        with path.open(newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != self.manifest['columns']:
                raise ValueError('Synthetic demo fixture schema mismatch.')
            self.rows = [{k: int(v) for k, v in row.items()} for row in reader]
        if len(self.rows) != self.manifest['rows'] or not self.rows:
            raise ValueError('Synthetic demo fixture row count mismatch.')
        if any(v < 0 for row in self.rows for v in row.values()):
            raise ValueError('Synthetic fixture contains invalid values.')
        self.artifact_version = self.manifest['csv_sha256']

    def sample(self, seed, n_rows):
        if type(n_rows) is not int or n_rows <= 0:
            raise ValueError('n_rows must be a positive integer.')
        return [dict(row) for row in random.Random(seed).choices(self.rows, k=n_rows)]


def execute_query(rows, query, archive_rows):
    """Minimal shared QuerySpec executor; true answers belong in a separate evaluator.

    COUNT/SUM estimates scale by archive_rows / sample_rows. Empty MEAN is
    undefined. This function provides no risk score, gate or privacy guarantee.
    """
    if not rows or type(archive_rows) is not int or archive_rows <= 0:
        raise ValueError('Nonempty rows and a positive integer archive_rows are required.')
    columns = set(rows[0])
    aggregate = query['aggregate']
    function, column = aggregate['function'], aggregate.get('column')
    if function not in ('count', 'sum', 'mean'):
        raise ValueError('Supported aggregates are count, sum and mean.')
    if function == 'count' and column is not None:
        raise ValueError('COUNT uses column=null (COUNT(*)).')
    if function != 'count' and column not in columns:
        raise ValueError('Unknown aggregate column.')
    predicates = query.get('predicates', [])
    for predicate in predicates:
        value = predicate['value']
        if (predicate['column'] not in columns or predicate['operator'] not in OPERATORS
                or type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError('Invalid predicate column, operator or numeric value.')
    selected = [row for row in rows if all(
        OPERATORS[p['operator']](row[p['column']], p['value']) for p in predicates)]
    scale = archive_rows / len(rows)
    if function == 'count':
        estimate = len(selected) * scale
    elif function == 'sum':
        estimate = sum(row[column] for row in selected) * scale
    else:
        estimate = sum(row[column] for row in selected) / len(selected) if selected else None
    return dict(query_id=query['id'], aggregate=function, estimate=estimate,
                defined=estimate is not None, synthetic_support=len(selected),
                sample_rows=len(rows), archive_rows=archive_rows)
