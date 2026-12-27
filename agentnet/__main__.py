from .identity import Agent
from .profiles import AGENTS
from .registry import Registry
from .reputation import Reputation
from .task import run_quiz

registry = Registry()
reputation = Reputation(registry, founders={"coordinator"})
agents = {profile.name: Agent(profile) for profile in AGENTS}
for agent in agents.values():
    registry.register(agent.profile, agent.public_key)

print("Agents:")
for p in registry.profiles():
    print(f"  {p.name}: owner={p.owner} skills={','.join(p.skills)} "
          f"allowed={','.join(p.permissions)}")

result = run_quiz(registry, reputation, agents, "coordinator")

print("\nWhat happened:")
for step in result.steps:
    print(f"  {step}")

if result.accepted:
    print("\nFinished quiz:")
    for item in result.questions:
        print(f"  {item['question']}  ({item['answer']})")
