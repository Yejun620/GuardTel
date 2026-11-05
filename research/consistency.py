"""Deterministic consistency postprocessing of one signed noisy 4D release.

No original rows, oracle answers or additional noisy measurements are used.
The schema is (protocol, port, byte-bin, packet-bin). Byte bins are half-open
integer intervals [edge_i, edge_{i+1}); their feasible integer means are bounded
by lo=edge_i and hi=edge_{i+1}-1.

Two variants are provided. ``sequential`` projects signed counts onto the
fixed-public-N simplex and clips each signed noisy sum to [lo*c, hi*c].
``joint`` minimizes the convex weighted squared discrepancy
  .5 * sum(((c-c0)/count_noise_scale)**2
           + ((s-s0)/sum_noise_scale)**2)
subject to the same constraints. In normalized coordinates every cell is a
2D wedge. Its projection is closed form; a scalar dual bisection enforces N.
These are postprocessing algorithms, not claims of a validated DP release or
of improved utility. Squared standardized residuals give inverse-noise-variance
weights (up to a shared factor for Laplace noise). This L2 estimator is not the
Laplace maximum-likelihood/L1 estimator. Weights are fixed noise scales, not
tuned truths.
"""
from __future__ import annotations

import numpy as np


def project_simplex(values, total):
    """Euclidean projection onto {x>=0, sum(x)=total}, preserving shape."""
    a = np.asarray(values, dtype=float)
    if a.size == 0 or not np.isfinite(a).all():
        raise ValueError('Require nonempty finite values')
    if not np.isfinite(total) or total < 0:
        raise ValueError('Require finite nonnegative public total')
    if total == 0:
        return np.zeros_like(a)
    flat = a.ravel()
    ordered = np.sort(flat)[::-1]
    partial = np.cumsum(ordered) - total
    active = ordered - partial / np.arange(1, flat.size + 1) > 0
    rho = np.flatnonzero(active)[-1]
    threshold = partial[rho] / (rho + 1)
    projected = np.maximum(flat - threshold, 0)
    # Correct last-bit summation drift without changing the simplex support.
    projected *= total / projected.sum()
    return projected.reshape(a.shape)


def _validate(release, public_n):
    c = np.asarray(release['counts'], dtype=float)
    s = np.asarray(release['sums'], dtype=float)
    if c.ndim != 4 or c.shape != s.shape or c.size == 0:
        raise ValueError('Counts/sums must share a nonempty 4D shape')
    if not np.isfinite(c).all() or not np.isfinite(s).all():
        raise ValueError('Noisy counts and sums must be finite')
    if not np.isfinite(public_n) or public_n < 0:
        raise ValueError('Require finite nonnegative public N')
    byte_edges = np.asarray(release['byte_edges'], dtype=float)
    packet_edges = np.asarray(release['packet_edges'], dtype=float)
    for edges, bins in ((byte_edges, c.shape[2]), (packet_edges, c.shape[3])):
        if (edges.ndim != 1 or len(edges) != bins + 1
                or not np.isfinite(edges).all() or (np.diff(edges) <= 0).any()
                or (edges != np.rint(edges)).any() or edges[0] < 0):
            raise ValueError('Require increasing public integer edges matching shape')
    lo = np.broadcast_to(byte_edges[:-1][None, None, :, None], c.shape)
    hi = np.broadcast_to((byte_edges[1:] - 1)[None, None, :, None], c.shape)
    return c, s, lo, hi


def feasibility(release, public_n):
    """Return numerical constraint residuals, without treating them as privacy proof."""
    c, s, lo, hi = _validate(release, public_n)
    return dict(count_total=float(c.sum()), public_n=float(public_n),
                count_total_error=float(c.sum() - public_n),
                max_negative_count=float(max(0., -c.min())),
                max_lower_sum_violation=float(max(0., np.max(lo*c-s))),
                max_upper_sum_violation=float(max(0., np.max(s-hi*c))))


def _wedge_project(a, b, lower, upper):
    """Euclidean projection of each point (a,b) onto 0<=x, lower*x<=y<=upper*x."""
    low_x = np.maximum(0., (a + lower*b) / (1 + lower*lower))
    low_y = lower * low_x
    high_x = np.maximum(0., (a + upper*b) / (1 + upper*upper))
    high_y = upper * high_x
    low_distance = (low_x-a)**2 + (low_y-b)**2
    high_distance = (high_x-a)**2 + (high_y-b)**2
    take_low = low_distance <= high_distance
    x = np.where(take_low, low_x, high_x)
    y = np.where(take_low, low_y, high_y)
    inside = (a >= 0) & (b >= lower*a) & (b <= upper*a)
    return np.where(inside, a, x), np.where(inside, b, y)


def postprocess_release(release, public_n, method='joint', *,
                        count_noise_scale=2., sum_noise_scale=2097152.,
                        mass_tolerance=1e-8, max_iterations=200):
    """Return ``(consistent_release, diagnostics)`` for one existing noisy release.

    ``release`` must contain SIGNED measurements ``counts``/``sums`` and public
    ``byte_edges``/``packet_edges``. Supplying an already clipped release is
    supported, but cannot reconstruct the discarded signed measurements.
    ``public_n`` is an explicitly public fixed archive size; do not pass a
    confidential raw count without separate privacy treatment.
    Joint weights should be fixed from the count/sum mechanism noise scales.
    No inputs are mutated; all extra metadata in ``release`` is preserved.
    """
    c0, s0, lo, hi = _validate(release, public_n)
    if method not in ('sequential', 'joint'):
        raise ValueError('Unknown consistency method')
    if (not np.isfinite(count_noise_scale) or count_noise_scale <= 0
            or not np.isfinite(sum_noise_scale) or sum_noise_scale <= 0
            or not np.isfinite(mass_tolerance) or mass_tolerance <= 0
            or max_iterations < 1):
        raise ValueError('Require positive finite scales/tolerance and iterations')
    iterations = 0
    # A feasible input must remain unchanged; identity also avoids roundoff on
    # noiseless controls where the joint objective already equals zero.
    already_feasible = (np.all(c0 >= 0) and np.all(s0 >= lo*c0)
                        and np.all(s0 <= hi*c0) and c0.sum() == public_n)
    if already_feasible:
        counts, sums = c0.copy(), s0.copy()
    elif public_n == 0:
        counts, sums = np.zeros_like(c0), np.zeros_like(s0)
    elif method == 'sequential':
        counts = project_simplex(c0, public_n)
        sums = np.clip(s0, lo*counts, hi*counts)
    else:
        # The Lagrange multiplier shifts only normalized count coordinates.
        # Projection count mass is continuous, monotone decreasing in multiplier.
        a, b = c0 / count_noise_scale, s0 / sum_noise_scale
        lower = lo * count_noise_scale / sum_noise_scale
        upper = hi * count_noise_scale / sum_noise_scale
        target = public_n / count_noise_scale
        def at(multiplier):
            return _wedge_project(a - multiplier, b, lower, upper)
        low, high = -1., 1.
        for _ in range(max_iterations):
            if at(low)[0].sum() >= target:
                break
            low *= 2
        else:
            raise RuntimeError('Failed to bracket joint count total from below')
        for _ in range(max_iterations):
            if at(high)[0].sum() <= target:
                break
            high *= 2
        else:
            raise RuntimeError('Failed to bracket joint count total from above')
        for iterations in range(1, max_iterations + 1):
            middle = (low + high) / 2
            x, y = at(middle)
            error = x.sum() * count_noise_scale - public_n
            if abs(error) <= mass_tolerance:
                break
            if error > 0:
                low = middle
            else:
                high = middle
        else:
            raise RuntimeError('Joint projection did not converge to public N')
        counts = x * count_noise_scale
        sums = y * sum_noise_scale
        # Last-bit mass correction scales (c,s) together, preserving each cone.
        correction = public_n / counts.sum()
        counts *= correction
        sums *= correction
        # Remove multiplication roundoff on byte-boundary rays.
        sums = np.clip(sums, lo*counts, hi*counts)
    result = dict(release)
    result['counts'], result['sums'] = counts, sums
    result['byte_edges'] = np.asarray(release['byte_edges']).copy()
    result['packet_edges'] = np.asarray(release['packet_edges']).copy()
    diagnostic = feasibility(result, public_n)
    diagnostic.update(method=method, iterations=iterations,
                      weighted_squared_objective=float(.5*np.sum(
                          ((counts-c0)/count_noise_scale)**2
                          + ((sums-s0)/sum_noise_scale)**2)),
                      count_noise_scale=float(count_noise_scale),
                      sum_noise_scale=float(sum_noise_scale),
                      all_counts_nonnegative=bool(np.all(counts >= 0)),
                      within_bin_bounds=bool(np.all(sums >= lo*counts)
                                             and np.all(sums <= hi*counts)))
    return result, diagnostic
