from .network import Network

network = Network()

print("Agents:")
for p in network.registry.profiles():
    print(f"  {p.name}: owner={p.owner} skills={','.join(p.skills)} "
          f"allowed={','.join(p.permissions)}")

result = network.quiz()

print("\nWhat happened:")
for entry in network.log.entries():
    print(f"  {entry}")

if result.accepted:
    print("\nFinished quiz:")
    for item in result.questions:
        print(f"  {item['question']}  ({item['answer']})")
