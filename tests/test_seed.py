from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app.models import Profile
from app.seed import seed_profiles


def test_spare_ribs_seed_defaults_and_preserves_edits(
    sessions: sessionmaker[Session],
) -> None:
    with sessions() as session:
        session.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        session.commit()

    seed_profiles(sessions)

    with sessions() as session:
        profile = session.scalar(select(Profile).where(Profile.name == "Spare ribs"))
        assert profile is not None
        assert profile.model_params["pre"] == 250
        assert profile.model_params["post"] == 350
        assert profile.model_params["hold"] == 160
        profile.model_params = {**profile.model_params, "pre": 275}
        session.commit()

    seed_profiles(sessions)

    with sessions() as session:
        profile = session.scalar(select(Profile).where(Profile.name == "Spare ribs"))
        assert profile is not None
        assert profile.model_params["pre"] == 275
        assert profile.model_params["post"] == 350
        assert profile.model_params["hold"] == 160
