"""Puts the parts together: one registry, one reputation ledger, the agents."""
import random
import time
from collections.abc import Callable

from .activity import ActivityLog
from .identity import Agent
from .profiles import AGENTS, AgentProfile
from .registry import Registry, Rejected
from .reputation import Reputation
from .task import TaskResult, run_quiz


class Network:
    """Starts with the three honest agents. Others can join later."""

    def __init__(self, seed: int | None = None, log: ActivityLog | None = None,
                 step_seconds: float = 0):
        self.registry = Registry(log=log)
        self.log = self.registry.log
        self.control = self.registry.control
        self._step_seconds = step_seconds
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
        try:
            return run_quiz(self.registry, self.reputation, self.agents,
                            "coordinator", rng=self._rng,
                            pause=lambda: time.sleep(self._step_seconds))
        except (Rejected, LookupError) as problem:
            self.log.record("network", "ended the task early", str(problem))
            raise
