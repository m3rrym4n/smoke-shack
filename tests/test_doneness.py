from datetime import UTC, datetime, timedelta

import pytest

from app.doneness import c_to_f, doneness_series, rate_at

START = datetime(2026, 1, 1, tzinfo=UTC)


def test_constant_temperature_for_one_hour() -> None:
    samples = [(START + timedelta(minutes=index), 200.0) for index in range(61)]

    assert doneness_series(samples, "brisket")[-1][1] == pytest.approx(35.0, abs=0.5)
    assert doneness_series(samples, "ribs")[-1][1] == pytest.approx(50.5, abs=0.5)


def test_below_threshold_and_at_threshold() -> None:
    samples = [(START, 139.0), (START + timedelta(hours=5), 139.0)]
    assert doneness_series(samples, "brisket")[-1][1] == 0.0

    one_hour = [(START + timedelta(minutes=index), 140.0) for index in range(61)]
    assert doneness_series(one_hour, "brisket")[-1][1] == pytest.approx(1.0)
    assert doneness_series(one_hour, "ribs")[-1][1] == pytest.approx(3.1)


def test_rate_table_boundaries() -> None:
    assert rate_at(194.9, "brisket") == 18
    assert rate_at(195.0, "brisket") == 25


def test_long_gap_is_capped_at_ten_minutes() -> None:
    samples = [(START, 200.0), (START + timedelta(hours=2), 200.0)]

    assert doneness_series(samples, "brisket")[-1][1] == pytest.approx(35 / 6)


def test_none_temperature_carries_forward_doneness() -> None:
    samples = [
        (START, 200.0),
        (START + timedelta(minutes=1), None),
        (START + timedelta(minutes=2), 200.0),
    ]

    series = doneness_series(samples, "brisket")
    assert series[1][1] == 0.0
    assert series[2][1] == pytest.approx(35 / 60)


def test_empty_and_single_sample() -> None:
    assert doneness_series([], "brisket") == []
    assert doneness_series([(START, 200.0)], "brisket") == [(START, 0.0)]


def test_c_to_f() -> None:
    assert c_to_f(0) == 32
    assert c_to_f(100) == 212
