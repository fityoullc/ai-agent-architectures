"""Every architecture runs end to end against the fake client and produces a well-formed decision."""
import pytest

from patterns import PATTERNS
from support import world
from support.llm import LLM, Meter
from support.resolution import validate
from tests.fake import FakeClient

EMAIL = next(e for e in world.emails() if e["id"] == "E-001")


@pytest.mark.parametrize("pid", list(PATTERNS))
def test_pattern_runs(pid):
    client = FakeClient()
    llm = LLM(client, Meter())
    out = PATTERNS[pid].run(EMAIL, llm)
    assert out["resolution"] is not None
    assert validate(out["resolution"]) == []
    assert llm.meter.calls == len(client.calls) > 0
    assert llm.meter.usd > 0


def test_agents_use_tools_and_workflows_force_them():
    c = FakeClient()
    PATTERNS["P5"].run(EMAIL, LLM(c, Meter()))
    assert len(c.calls) == 2                     # one tool call, then submit
    c = FakeClient()
    PATTERNS["P3"].run(EMAIL, LLM(c, Meter()))
    assert len(c.calls) == 5                     # four parallel sections + reply


def test_p8_loads_skills_on_demand():
    out = PATTERNS["P8"].run(EMAIL, LLM(FakeClient(), Meter()))
    assert out["skills_loaded"] == ["how-to"]
