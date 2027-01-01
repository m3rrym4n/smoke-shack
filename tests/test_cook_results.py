from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api import create_app
from app.config import Settings
from app.models import Cook, Profile, Sample


START = datetime(2026, 10, 16, 16, 0, tzinfo=UTC)


def _make_cook(
    sessions: sessionmaker[Session], *, profile: bool = True, live: bool = False
) -> int:
    with sessions() as session:
        cook_profile = (
            Profile(name="Brisket", rate_table="brisket", done_target=100.0)
            if profile
            else None
        )
        cook = Cook(
            started_at=START,
            ended_at=None if live else START + timedelta(hours=2),
            status="cook" if live else "complete",
        )
        if cook_profile is not None:
            session.add(cook_profile)
            session.flush()
            cook.profile_id = cook_profile.id
        session.add(cook)
        session.flush()
        session.add_all(
            [
                Sample(cook_id=cook.id, ts=START, probe1=190),
                Sample(cook_id=cook.id, ts=START + timedelta(minutes=10), probe1=200),
            ]
        )
        session.commit()
        return cook.id


def test_rating_stores_snapshot_for_all_result_values(sessions: sessionmaker[Session]) -> None:
    cook_ids = [_make_cook(sessions) for _ in ("leather", "optimal", "jello")]

    with TestClient(create_app(Settings(), sessions)) as client:
        responses = [
            client.patch(f"/api/cooks/{cook_id}", json={"result": result})
            for cook_id, result in zip(cook_ids, ("leather", "optimal", "jello"), strict=True)
        ]

    assert [response.status_code for response in responses] == [200, 200, 200]
    for response, result in zip(responses, ("leather", "optimal", "jello"), strict=True):
        body = response.json()
        assert body["result"] == result
        assert body["result_rated_at"].endswith("Z")
        assert body["result_doneness_pct"] == 5.833333333333333
        assert body["result_target"] == 100.0


def test_rating_rejects_invalid_and_second_rating(sessions: sessionmaker[Session]) -> None:
    cook_id = _make_cook(sessions)
    with TestClient(create_app(Settings(), sessions)) as client:
        invalid = client.patch(f"/api/cooks/{cook_id}", json={"result": "raw"})
        first = client.patch(f"/api/cooks/{cook_id}", json={"result": "optimal"})
        second = client.patch(f"/api/cooks/{cook_id}", json={"result": "jello"})

    assert invalid.status_code == 422
    assert first.status_code == 200
    assert second.status_code == 409


def test_rating_live_cook_keeps_status_and_no_profile_has_no_snapshot(
    sessions: sessionmaker[Session],
) -> None:
    live_id = _make_cook(sessions, live=True)
    no_profile_id = _make_cook(sessions, profile=False)

    with TestClient(create_app(Settings(), sessions)) as client:
        live = client.patch(f"/api/cooks/{live_id}", json={"result": "optimal"})
        no_profile = client.patch(f"/api/cooks/{no_profile_id}", json={"result": "leather"})

    assert live.status_code == 200
    assert live.json()["status"] == "cook"
    assert live.json()["result_doneness_pct"] == 5.833333333333333
    assert no_profile.status_code == 200
    assert no_profile.json()["result"] == "leather"
    assert no_profile.json()["result_rated_at"].endswith("Z")
    assert no_profile.json()["result_doneness_pct"] is None
    assert no_profile.json()["result_target"] is None
