import time
from dataclasses import replace

import pytest

from agentnet.identity import Agent
from agentnet.profiles import AGENTS, AgentProfile
from agentnet.registry import Registry, Rejected

COORDINATOR, WRITER, CHECKER = AGENTS


def network(clock=time.time):
    registry = Registry(clock)
    agents = [Agent(p) for p in AGENTS]
    for agent in agents:
        registry.register(agent.profile, agent.public_key)
    return registry, agents


def rejected(registry, message, reason, recipient="coordinator"):
    with pytest.raises(Rejected, match=reason):
        registry.verify(message, recipient)


def test_genuine_message_is_accepted():
    registry, (_, writer, _) = network()
    message = writer.sign("coordinator", "work", {"answer": 4})
    assert registry.verify(message, "coordinator") == WRITER


def test_cannot_take_an_existing_name():
    registry, _ = network()
    fake = Agent(AgentProfile("Writer", "owner-mallory", (), ()))
    with pytest.raises(Rejected, match="already registered"):
        registry.register(fake.profile, fake.public_key)


def test_signing_with_the_wrong_key_fails():
    registry, _ = network()
    fake = Agent(WRITER)
    rejected(registry, fake.sign("coordinator", "work", {}), "bad signature")


def test_changed_message_fails():
    registry, (_, writer, _) = network()
    message = writer.sign("coordinator", "work", {"answer": 4})
    rejected(registry, replace(message, body={"answer": 5}), "bad signature")
    rejected(registry, replace(message, sender="checker"), "bad signature")


def test_replayed_message_fails():
    registry, (_, writer, _) = network()
    message = writer.sign("coordinator", "work", {})
    registry.verify(message, "coordinator")
    rejected(registry, message, "already used")


def test_wrong_recipient_fails():
    registry, (_, writer, _) = network()
    message = writer.sign("coordinator", "work", {})
    rejected(registry, message, "someone else", recipient="checker")


def test_old_message_fails():
    registry, (_, writer, _) = network(clock=lambda: time.time() + 120)
    rejected(registry, writer.sign("coordinator", "work", {}), "too old")


def test_unknown_sender_fails():
    registry, _ = network()
    stranger = Agent(AgentProfile("stranger", "owner-x", (), ()))
    rejected(registry, stranger.sign("coordinator", "work", {}), "unknown sender")
    entry = registry.log.entries()[-1]
    assert (entry.actor, entry.why) == ("network", "unknown sender")
