import pytest

from app.doneness_model import predict_curve

PARAMS = {
    "pre": 225,
    "post": 350,
    "hold": 150,
    "drop": 40,
}


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        (
            {
                "kPre": 0.42,
                "kWrap": 0.22,
                "kHold": 0.35,
                "ev": 9.1,
                "m0": 14,
                "table": "ribs",
                "fb": 165,
            },
            {"wrap": (2.93, 165), "milestones": (3.90, 4.38, 5.01, 6.24)},
        ),
        (
            {
                "kPre": 0.17,
                "kWrap": 0.09,
                "kHold": 0.25,
                "ev": 9.1,
                "m0": 45,
                "table": "brisket",
                "fb": 175,
            },
            {"wrap": (7.56, 159), "milestones": (10.35, 11.70, 16.76, 29.06)},
        ),
        (
            {
                "kPre": 0.14,
                "kWrap": 0.085,
                "kHold": 0.22,
                "ev": 9.1,
                "m0": 55,
                "table": "brisket",
                "fb": 175,
            },
            {"wrap": (8.58, 156), "milestones": (11.69, 13.13, 17.81, 29.56)},
        ),
    ],
)
def test_profile_predictions(profile: dict[str, object], expected: dict[str, object]) -> None:
    result = predict_curve({**PARAMS, **profile}, 40)
    wrap = result["wrap"]
    assert wrap["t_hours"] == pytest.approx(expected["wrap"][0], abs=0.05)
    assert wrap["probe_f"] == pytest.approx(expected["wrap"][1], abs=1)
    assert [result["milestones"][str(value)] for value in (25, 50, 75, 100)] == pytest.approx(
        expected["milestones"], abs=0.05
    )


def test_ribs_post_temperature_and_target() -> None:
    profile = {
        "kPre": 0.42,
        "kWrap": 0.22,
        "kHold": 0.35,
        "ev": 9.1,
        "m0": 14,
        "table": "ribs",
        "fb": 165,
    }
    normal = predict_curve({**PARAMS, **profile}, 40)
    hot = predict_curve({**PARAMS, **profile, "post": 450}, 40)
    later = predict_curve({**PARAMS, **profile}, 40, target=110)
    assert normal["done"]["t_hours"] == pytest.approx(6.24, abs=0.05)
    assert hot["done"]["t_hours"] == pytest.approx(5.07, abs=0.05)
    assert later["done"]["t_hours"] > normal["done"]["t_hours"]
    assert "100" in later["milestones"]


def test_target_not_reached_within_max_hours() -> None:
    result = predict_curve({"max_hours": 0.01}, 40)
    assert result["done"] is None
