from __future__ import annotations

import json
import subprocess
from pathlib import Path


def render(expression: str) -> object:
    module = Path("app/static/js/components/cook-rating.js").resolve().as_uri()
    script = f'import * as rating from {json.dumps(module)}; {expression}'
    result = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def test_unrated_live_and_finished_cooks_render_three_rating_buttons() -> None:
    result = render(
        "console.log(JSON.stringify(["
        "rating.cookRatingMarkup({id:1,result:null,status:'cook'}),"
        "rating.cookRatingMarkup({id:2,result:null,status:'complete'})]));"
    )
    assert all(markup.count('data-result=') == 3 for markup in result)
    assert all("How did it turn out?" in markup for markup in result)
    assert all(
        "LEATHER" in markup and "OPTIMAL" in markup and "JELLO" in markup
        for markup in result
    )


def test_rated_and_no_profile_cooks_render_summary_and_reserved_spot() -> None:
    result = render(
        "console.log(JSON.stringify(["
        "rating.cookRatingMarkup({id:1,result:'optimal',result_doneness_pct:103,result_target:100}),"
        "rating.cookRatingMarkup({id:2,result:'leather',result_doneness_pct:null,result_target:null})]));"
    )
    assert "Rated OPTIMAL at 103% (target 100%)" in result[0]
    assert "data-result=" not in result[0]
    assert "next-cook-placeholder" in result[0]
    assert "Rated LEATHER" in result[1]
    assert " at " not in result[1]


def test_result_badge_is_small_and_uses_colour_cues() -> None:
    result = render(
        "console.log(JSON.stringify(["
        "rating.resultBadgeMarkup({result:'leather'}),"
        "rating.resultBadgeMarkup({result:'optimal'}),"
        "rating.resultBadgeMarkup({result:'jello'}),"
        "rating.resultBadgeMarkup({})]));"
    )
    assert "result-leather" in result[0]
    assert "result-optimal" in result[1]
    assert "result-jello" in result[2]
    assert result[3] == ""
