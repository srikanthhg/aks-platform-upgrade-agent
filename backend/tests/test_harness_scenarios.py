from __future__ import annotations

import json
from pathlib import Path

import pytest

from graph.routing import after_supervisor, after_validation_notification


SCENARIOS = json.loads(
    (Path(__file__).parents[1] / "harness" / "scenarios.json").read_text(encoding="utf-8")
)
ROUTERS = {
    "after_supervisor": after_supervisor,
    "after_validation_notification": after_validation_notification,
}


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda item: item["id"])
def test_harness_scenario(scenario):
    router = ROUTERS[scenario["function"]]
    assert router(scenario["state"]) == scenario["expected"], scenario["description"]
