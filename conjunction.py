"""SGP4 propagation and closest approach search for a specified event."""
from math import sqrt

import numpy as np
import pandas as pd


def relative_motion(a, b, times):
    # Match the Julian date conversion used in the historical experiment.
    dates = times.as_unit("ns").asi8.astype(float) / 1e9 / 86400 + 2440587.5
    days = np.floor(dates)
    fractions = dates - days
    ea, ra, va = a.sgp4_array(days, fractions)
    eb, rb, vb = b.sgp4_array(days, fractions)
    if ea.any() or eb.any():
        raise ValueError("SGP4 propagation failed")
    return np.linalg.norm(ra - rb, axis=1), np.linalg.norm(va - vb, axis=1)


def closest_approach(a, b, reference, prediction_time):
    half_window = pd.Timedelta(hours=6)
    start = max(reference - half_window, prediction_time)
    times = pd.date_range(start, reference + half_window, freq="10s")
    distance, _ = relative_motion(a, b, times)
    minima = np.flatnonzero((distance[1:-1] < distance[:-2]) &
                            (distance[1:-1] <= distance[2:])) + 1
    k = min(minima, key=lambda i: abs(times[i] - reference))
    left = times[k - 1]

    def evaluate(seconds):
        t = left + pd.to_timedelta(seconds, unit="s")
        d, v = relative_motion(a, b, pd.DatetimeIndex([t]))
        return t, d[0], v[0]

    # Minimize squared separation between the two neighboring samples.
    lo, hi = 0.0, (times[k + 1] - left).total_seconds()
    ratio = 2 / (1 + sqrt(5))
    for _ in range(100):
        if hi - lo <= 1e-4:
            break
        x = hi - ratio * (hi - lo)
        y = lo + ratio * (hi - lo)
        if evaluate(x)[1] ** 2 <= evaluate(y)[1] ** 2:
            hi = y
        else:
            lo = x
    return evaluate((lo + hi) / 2)
