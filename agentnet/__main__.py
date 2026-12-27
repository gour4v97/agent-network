from .identity import Agent
from .profiles import AGENTS
from .registry import Registry

registry = Registry()
agents = {profile.name: Agent(profile) for profile in AGENTS}
for agent in agents.values():
    registry.register(agent.profile, agent.public_key)

for p in registry.profiles():
    print(f"{p.name}: owner={p.owner} skills={','.join(p.skills)} "
          f"allowed={','.join(p.permissions)}")

message = agents["writer"].sign("coordinator", "hello", {})
print("verified:", registry.verify(message, "coordinator").name)
