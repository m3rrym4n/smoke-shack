from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Profile, Spice

PROFILE_SEEDS: tuple[dict[str, object], ...] = (
    {
        "name": "Spare ribs",
        "rate_table": "ribs",
        "model_params": {
            "pre": 225, "post": 350, "hold": 150, "drop": 40,
            "kPre": 0.42, "kWrap": 0.22, "kHold": 0.35, "ev": 9.1, "m0": 14, "fb": 165,
        },
    },
    {
        "name": "Brisket",
        "rate_table": "brisket",
        "model_params": {
            "pre": 225, "post": 350, "hold": 150, "drop": 40,
            "kPre": 0.17, "kWrap": 0.09, "kHold": 0.25, "ev": 9.1, "m0": 45, "fb": 175,
        },
    },
    {
        "name": "Pork butt",
        "rate_table": "brisket",
        "model_params": {
            "pre": 225, "post": 350, "hold": 150, "drop": 40,
            "kPre": 0.14, "kWrap": 0.085, "kHold": 0.22, "ev": 9.1, "m0": 55, "fb": 175,
        },
    },
)


def seed_profiles(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        if (
            session.bind is None
            or not inspect(session.bind).has_table("profiles")
            or not inspect(session.bind).has_table("alembic_version")
        ):
            return
        for entry in PROFILE_SEEDS:
            if session.scalar(select(Profile.id).where(Profile.name == entry["name"])) is None:
                session.add(Profile(**entry))
        session.commit()


def seed_spices(factory: sessionmaker[Session]) -> None:
    seed_path = Path(__file__).with_name("spices.json")
    entries: list[dict[str, object]] = json.loads(seed_path.read_text())
    with factory() as session:
        for entry in entries:
            brand = str(entry["brand"])
            name = str(entry["name"])
            exists = session.scalar(
                select(Spice.id).where(
                    func.lower(Spice.brand) == brand.lower(),
                    func.lower(Spice.name) == name.lower(),
                )
            )
            if exists is None:
                session.add(Spice(**entry))
        session.commit()
