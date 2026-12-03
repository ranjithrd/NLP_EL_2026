"""Interval and test helpers shared by the analyses."""

import math

from scipy.stats import fisher_exact


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def holm(ps):
    """Holm-adjusted p-values, with the monotonicity step."""
    order, adj, running = sorted(range(len(ps)), key=lambda i: ps[i]), [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, ps[i] * (len(ps) - rank)))
        adj[i] = running
    return adj


def fisher(k1, n1, k2, n2):
    odds, p = fisher_exact([[k1, n1 - k1], [k2, n2 - k2]])
    return float(odds), float(p)
