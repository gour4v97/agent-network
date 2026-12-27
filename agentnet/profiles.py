"""Who each agent is, who owns it and what it may do."""
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentProfile:
    name: str
    owner: str
    skills: tuple[str, ...]
    permissions: tuple[str, ...]

    def can(self, action: str) -> bool:
        return action in self.permissions


AGENTS = (
    AgentProfile("coordinator", "owner-asha", ("plan",), ("discover", "assign", "review")),
    AgentProfile("writer", "owner-ben", ("write_questions",), ("submit_work",)),
    AgentProfile("checker", "owner-chen", ("check_answers",), ("submit_work",)),
)
