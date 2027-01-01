from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api import create_app
from app.config import Settings
from app.models import Channel, ChannelReading, Cook, Equipment, Profile, Sample

START = datetime(2027, 1, 1, 16, 0, tzinfo=UTC)


def _make_cook(
    sessions: sessionmaker[Session],
    *,
    rate_table: str | None,
    units: str = "F",
    readings: bool = True,
) -> int:
    with sessions() as session:
        equipment = session.query(Equipment).one()
        equipment.units = units
        profile = Profile(name=f"{rate_table or 'No'} profile", rate_table=rate_table)
        session.add(profile)
        session.flush()
        cook = Cook(
            started_at=START,
            status="cook",
            profile_id=profile.id,
            equipment_id=equipment.id,
        )
        session.add(cook)
        session.flush()
        if readings:
            channel = Channel(
                equipment_id=equipment.id,
                key="food-1",
                role="food",
                label="Meat probe",
                source_entity="sensor.food",
                position=0,
                calibration_offset=2,
            )
            session.add(channel)
            session.flush()
        first = Sample(cook_id=cook.id, ts=START, probe1=200)
        second = Sample(cook_id=cook.id, ts=START + timedelta(minutes=10), probe1=200)
        session.add_all([first, second])
        session.flush()
        if readings:
            session.add_all(
                [
                    ChannelReading(sample_id=first.id, channel_id=channel.id, value=190),
                    ChannelReading(sample_id=second.id, channel_id=channel.id, value=200),
                ]
            )
        session.commit()
        return cook.id


def test_doneness_uses_first_food_channel_and_returns_absolute_prediction_points(
    sessions: sessionmaker[Session],
) -> None:
    cook_id = _make_cook(sessions, rate_table="brisket")

    with TestClient(create_app(Settings(), sessions)) as client:
        response = client.get(f"/api/cooks/{cook_id}/doneness")

    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["rate_table"] == "brisket"
    assert body["meat_probe"]["label"] == "Meat probe"
    assert body["actual"] == [
        {"ts": "2027-01-01T16:00:00Z", "pct": 0.0},
        {"ts": "2027-01-01T16:10:00Z", "pct": 5.833333333333333},
    ]
    assert body["current_pct"] == 5.833333333333333
    assert body["predicted"]["start_ts"] == "2027-01-01T16:00:00Z"
    assert body["predicted"]["points"][0]["ts"].endswith("Z")
    assert "t_hours" in body["predicted"]["points"][0]


def test_doneness_converts_celsius_and_uses_legacy_probe1_without_channel_readings(
    sessions: sessionmaker[Session],
) -> None:
    cook_id = _make_cook(sessions, rate_table="ribs", units="C", readings=False)

    with TestClient(create_app(Settings(), sessions)) as client:
        body = client.get(f"/api/cooks/{cook_id}/doneness").json()

    # 200 C becomes 392 F, which is the highest ribs rate for ten minutes.
    assert body["actual"][1]["pct"] == 10.666666666666666


def test_doneness_null_profile_and_missing_probe_data(sessions: sessionmaker[Session]) -> None:
    no_profile = _make_cook(sessions, rate_table=None)
    with sessions() as session:
        profile = Profile(name="Empty samples", rate_table="brisket")
        session.add(profile)
        session.flush()
        cook = Cook(started_at=START, status="cook", profile_id=profile.id)
        session.add(cook)
        session.commit()
        no_samples = cook.id

    with TestClient(create_app(Settings(), sessions)) as client:
        null_profile = client.get(f"/api/cooks/{no_profile}/doneness").json()
        empty = client.get(f"/api/cooks/{no_samples}/doneness").json()

    assert null_profile == {
        "profile": None,
        "meat_probe": None,
        "actual": None,
        "current_pct": 0,
        "predicted": None,
    }
    assert empty["actual"] == []
    assert empty["current_pct"] == 0
    assert empty["predicted"] is None


def test_doneness_supports_live_cook_and_returns_404(sessions: sessionmaker[Session]) -> None:
    cook_id = _make_cook(sessions, rate_table="brisket")
    with sessions() as session:
        session.get(Cook, cook_id).ended_at = None
        session.commit()

    with TestClient(create_app(Settings(), sessions)) as client:
        live = client.get(f"/api/cooks/{cook_id}/doneness")
        missing = client.get("/api/cooks/99999/doneness")

    assert live.status_code == 200
    assert missing.status_code == 404
