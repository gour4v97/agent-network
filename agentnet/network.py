"""Puts the parts together: one registry, one reputation ledger, the agents."""
import random
from collections.abc import Callable

from .identity import Agent
from .profiles import AGENTS, AgentProfile
from .registry import Registry
from .reputation import Reputation
from .task import TaskResult, run_quiz


class Network:
    """Starts with the three honest agents. Others can join later."""

    def __init__(self, seed: int | None = None):
        self.registry = Registry()
        self.reputation = Reputation(self.registry, founders={"coordinator"})
        self.agents: dict[str, Agent] = {}
        self._rng = random.Random(seed)
        for profile in AGENTS:
            self.join(profile)

    def join(self, profile: AgentProfile,
             behaviour: Callable | None = None) -> Agent:
        agent = Agent(profile, behaviour)
        self.registry.register(profile, agent.public_key)
        self.agents[profile.name] = agent
        return agent

    def quiz(self) -> TaskResult:
        return run_quiz(self.registry, self.reputation, self.agents,
                        "coordinator", rng=self._rng)
