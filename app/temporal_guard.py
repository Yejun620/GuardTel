"""Opt-in historical counts and peaks over retained evidence and generated estimates."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction
import json
import re
from math import isfinite
from pathlib import Path
from statistics import median


SCHEMA = 'guardtel-temporal-v1'
COUNT_FLOOR = 10
COUNT_RELATIVE = Fraction(1, 2)


def utc(text):
    if not isinstance(text, str):
        raise ValueError('Expected an ISO date or timestamp')
    if len(text) == 10:
        text += 'T00:00:00+00:00'
    result = datetime.fromisoformat(text.replace('Z', '+00:00'))
    if result.utcoffset() is None:
        raise ValueError('Timestamps require a timezone and whole seconds')
    result = result.astimezone(timezone.utc)
    if result.microsecond:
        raise ValueError('Timestamps require a timezone and whole seconds')
    return result


def count_interval(value):
    if value is None:
        return None  # uncovered, never a zero
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError('Expected [lower, upper] or null')
    lower, upper = value
    if type(lower) is not int or type(upper) is not int or not 0 <= lower <= upper:
        raise ValueError('Expected ordered nonnegative count bounds')
    return lower, upper


def clean_count(value):
    if value is not None and (type(value) not in (int, float) or not 0 <= value <= 2**63 - 1
                              or not isfinite(value)):
        raise ValueError('Invalid witness estimate')
    return value


def tolerance(value):
    return max(COUNT_FLOOR, COUNT_RELATIVE * abs(value))


def summary_point(lower, upper):
    first = max(lower, upper - int(tolerance(upper)))
    last = min(upper, lower + int(tolerance(lower)))
    if first <= last:
        return min(max((lower + upper) // 2, first), last)
    return None


def peak_hint(counts):
    total = sum(counts)
    if total < 10:
        return None
    order = sorted(range(len(counts)), key=lambda i: (-counts[i], i))
    mass = 0
    bins = []
    for i in order:
        bins.append(i)
        mass += counts[i]
        if 5 * mass >= 4 * total:
            return order[0], tuple(sorted(bins))
    return None


@dataclass(frozen=True)
class Witness:
    ident: str
    family: str
    counts: tuple


def load_witness(item):
    ident, family = item['id'], item['family']
    if not all(isinstance(value, str) and value.strip() == value and value for value in (ident, family)):
        raise ValueError('Witness id and pipeline family must be nonempty')
    return Witness(ident, pipeline_family(family), tuple(map(clean_count, item['counts'])))


def pipeline_family(label):
    """Seed or variant suffixes ('tvae-seed11', 'ctgan_22', 'PrvTel-MMD') stay in one pipeline family."""
    token = re.match(r'[a-z]*', label.lower()).group()
    if token.startswith('prv'):
        return 'prvtel'
    return token or label.lower()


class TemporalArchive:
    """All bounds and candidates in one published bundle describe one archive and time grid."""

    def __init__(self, bundle):
        if bundle['schema'] != SCHEMA or bundle['privacy_guarantee_claimed'] is not False:
            raise ValueError('Unexpected temporal bundle')
        self.archive = bundle['archive']
        self.first = utc(bundle['start'])
        self.seconds, self.bins = bundle['step_seconds'], bundle['bins']
        if (not isinstance(self.archive, str) or not self.archive or type(self.seconds) is not int
                or type(self.bins) is not int or not 0 < self.seconds <= 86400 or not 0 < self.bins <= 100000):
            raise ValueError('Invalid temporal archive metadata')
        self.stamp(self.bins)  # validate that the archive end is a representable timestamp
        self.profiles = {}
        for name, profile in bundle['profiles'].items():
            bounds = tuple(map(count_interval, profile.get('bounds', [None] * self.bins)))
            witnesses = tuple(map(load_witness, profile.get('witnesses', [])))
            if len(bounds) != self.bins or any(len(w.counts) != self.bins for w in witnesses):
                raise ValueError('Temporal evidence and estimates must use the same time grid')
            if len({w.ident for w in witnesses}) != len(witnesses):
                raise ValueError('Witness IDs must be unique within a query profile')
            self.profiles[name] = bounds, witnesses

    @classmethod
    def from_file(cls, path):
        path = Path(path)
        if path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError('Temporal bundle exceeds size limit')
        return cls(json.loads(path.read_text(encoding='utf-8')))

    def stamp(self, i):
        return (self.first + timedelta(seconds=self.seconds * i)).isoformat().replace('+00:00', 'Z')

    def ask(self, kind, profile, start, end):
        base = dict(archive=self.archive, kind=kind, profile=profile, step_seconds=self.seconds,
                    privacy_guarantee_claimed=False, paper_reproduction_claimed=False)

        def result(decision, reason, value=None, **details):
            return dict(base, decision=decision, reason=reason, value=value, **details)

        if kind not in ('count', 'peak') or not isinstance(profile, str) or profile not in self.profiles:
            return result('ABSTAIN', 'unsupported_question')
        try:
            start_seconds = int((utc(start) - self.first).total_seconds())
            end_seconds = int((utc(end) - self.first).total_seconds())
        except (ValueError, OverflowError):
            return result('ABSTAIN', 'invalid_time')
        lo, start_remainder = divmod(start_seconds, self.seconds)
        hi, end_remainder = divmod(end_seconds, self.seconds)
        if not 0 <= lo < hi <= self.bins or start_remainder or end_remainder:
            return result('ABSTAIN', 'outside_archive_or_unaligned_time')
        base.update(start=self.stamp(lo), end=self.stamp(hi))
        bounds, witnesses = self.profiles[profile]
        bounds = bounds[lo:hi]
        covered = all(pair is not None for pair in bounds)
        if covered:
            if kind == 'count':
                lower = sum(pair[0] for pair in bounds)
                upper = sum(pair[1] for pair in bounds)
                if upper == 0:
                    return result('ANSWER', 'retained_exact_zero', 0, interval=[0, 0], source='summary')
                point = summary_point(lower, upper)
                if point is not None and lower > 0:
                    return result('ANSWER', 'retained_count_bound', point, interval=[lower, upper], source='summary')
            else:
                if max(pair[1] for pair in bounds) == 0:
                    return result('ANSWER', 'retained_exact_absence', None, source='summary')
                peak = max(range(len(bounds)), key=lambda i: bounds[i][0])
                if bounds[peak][0] > 0 and bounds[peak][0] >= max(
                        (pair[1] for i, pair in enumerate(bounds) if i != peak), default=0):
                    return result('ANSWER', 'retained_peak_bound', self.stamp(lo + peak), source='summary')

        usable = [(w.family, w.counts[lo:hi]) for w in witnesses if None not in w.counts[lo:hi]]
        if kind == 'count':
            estimates = [(family, sum(counts)) for family, counts in usable]
        else:
            estimates = [(family, hint) for family, counts in usable if (hint := peak_hint(counts)) is not None]
        if len(estimates) < 3:
            return result('ABSTAIN', 'few_models')
        if len({family for family, _ in estimates}) < 2:
            return result('ABSTAIN', 'one_family')
        values = [value for _, value in estimates]
        # Retained bins still bound the estimate when other bins in the window are uncovered.
        known = [pair for pair in bounds if pair is not None]
        known_lower = sum(pair[0] for pair in known)
        if kind == 'count':
            point = median(values)
            if point == 0:
                return result('ABSTAIN', 'zero_without_independent_evidence')
            if any(abs(value - point) > tolerance(point) for value in values):
                return result('ABSTAIN', 'disagree')
            if (point + tolerance(known_lower) < known_lower
                    or covered and point - tolerance(upper) > upper):
                return result('ABSTAIN', 'conflicts_with_retained_count_bound')
            return result('UNCONFIRMED', 'cross_family_consensus', point, source='witness')
        if any(value != values[0] for value in values[1:]):
            return result('ABSTAIN', 'peak_disagreement')
        peak, bins = values[0]
        if bounds[peak] is not None and (bounds[peak][1] == 0 or bounds[peak][1] < max(
                pair[0] for pair in known)):
            return result('ABSTAIN', 'conflicts_with_retained_peak_bound')
        return result('UNCONFIRMED', 'cross_family_peak_hypothesis', self.stamp(lo + peak),
                      time_bins=[self.stamp(lo + i) for i in bins], source='witness')
