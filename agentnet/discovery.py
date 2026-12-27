"""How an agent picks a partner, with no person choosing for it."""
from collections.abc import Callable

from .profiles import AgentProfile
from .registry import Registry


def neutral_score(name: str) -> float:
    """Placeholder until reputation is built: everyone is equal."""
    return 0.5


def find_partner(registry: Registry, seeker: AgentProfile, skill: str,
                 score: Callable[[str], float] = neutral_score) -> AgentProfile:
    """Best-scoring agent that has the skill and may submit work.

    Agents with the seeker's owner are skipped, so nobody hires themselves.
    Ties go to the name that sorts first, so the choice is repeatable.
    """
    if not seeker.can("discover"):
        raise PermissionError(f"{seeker.name} may not discover partners")
    candidates = [p for p in registry.profiles()
                  if skill in p.skills
                  and p.can("submit_work")
                  and p.owner != seeker.owner]
    if not candidates:
        raise LookupError(f"no partner found for skill '{skill}'")
    return min(candidates, key=lambda p: (-score(p.name), p.name))
