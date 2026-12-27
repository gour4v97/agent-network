"""How an agent picks a partner, with no person choosing for it."""
from collections.abc import Callable

from .profiles import AgentProfile
from .registry import Registry, Stopped


def find_partner(registry: Registry, seeker: AgentProfile, skill: str,
                 score: Callable[[str], float]) -> AgentProfile:
    """Best-scoring agent that has the skill and may submit work.

    Agents with the seeker's owner are skipped, so nobody hires themselves.
    Agents stopped by a human are skipped too.
    Ties go to the name that sorts first, so the choice is repeatable.
    """
    if not seeker.can("discover"):
        raise PermissionError(f"{seeker.name} may not discover partners")
    if registry.control.is_stopped(seeker.name):
        registry.reject(seeker.name, "was stopped by a human", Stopped)
    candidates = [p for p in registry.profiles()
                  if skill in p.skills
                  and p.can("submit_work")
                  and p.owner != seeker.owner
                  and not registry.control.is_stopped(p.name)]
    if not candidates:
        raise LookupError(f"no partner found for skill '{skill}'")
    return min(candidates, key=lambda p: (-score(p.name), p.name))
