from agentnet.profiles import AGENTS


def test_three_agents_with_different_owners():
    assert len({a.name for a in AGENTS}) == 3
    assert len({a.owner for a in AGENTS}) == 3


def test_only_coordinator_can_assign():
    assert [a.name for a in AGENTS if a.can("assign")] == ["coordinator"]
