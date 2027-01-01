"""Pure calculations for meat doneness from probe temperature samples."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

RATE_TABLES: dict[str, list[tuple[float, float]]] = {
    "brisket": [
        (210, 75),
        (205, 55),
        (200, 35),
        (195, 25),
        (190, 18),
        (180, 9),
        (170, 5),
        (160, 3),
        (150, 2),
        (140, 1),
    ],
    "ribs": [
        (210, 64),
        (205, 59),
        (200, 50.5),
        (195, 40.5),
        (190, 29.5),
        (180, 20.6),
        (170, 12.7),
        (160, 7.4),
        (150, 4.6),
        (140, 3.1),
    ],
}

Sample = tuple[datetime, float | None]


def rate_at(temp_f: float, table: str) -> float:
    """Return the estimated doneness gained per hour at ``temp_f``."""
    for threshold, rate in RATE_TABLES[table]:
        if temp_f >= threshold:
            return rate
    return 0.0


def doneness_series(
    samples: Sequence[Sample], table: str
) -> list[tuple[datetime, float]]:
    """Return cumulative doneness after each recorded probe sample.

    Progress between samples uses the current sample's temperature and is capped
    at ten minutes to avoid treating long recording gaps as continuous cooking.
    """
    if not samples:
        return []

    total = 0.0
    result: list[tuple[datetime, float]] = [(samples[0][0], total)]
    max_interval = timedelta(minutes=10)

    for previous, current in zip(samples, samples[1:], strict=False):
        elapsed = min(current[0] - previous[0], max_interval)
        if current[1] is not None:
            total += rate_at(current[1], table) * elapsed.total_seconds() / 3600
        result.append((current[0], total))

    return result


def c_to_f(temp_c: float) -> float:
    """Convert a temperature from Celsius to Fahrenheit."""
    return temp_c * 9 / 5 + 32
