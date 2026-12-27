from .profiles import AGENTS

for agent in AGENTS:
    print(f"{agent.name}: owner={agent.owner} skills={','.join(agent.skills)} "
          f"allowed={','.join(agent.permissions)}")
