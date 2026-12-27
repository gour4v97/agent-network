# Design (draft)

## Agents
| Agent | Skill | Allowed to |
|---|---|---|
| Coordinator | plan tasks | find partners, assign and review work |
| Question writer | write maths questions | submit questions |
| Checker | solve maths questions | accept or reject answers |

## Reputation
Score = (good + 1) / (good + bad + 2), starting at 0.5. Discovery prefers high scores.

Why it is hard to cheat:
- The worker signs a receipt before it starts. Only that task's requester can review it, once.
- Reviews from the same owner, or from accounts scoring under 0.6, count for nothing.
- Trust starts from a founder (the coordinator), whose reviews count fully.
- Only the last 5 reviews from one owner count, so one friend can't lift a score past 0.86.
- The coordinator solves the quiz itself before reviewing, so a lying checker loses score too.

## Attacks and defences (planned unless marked built)
- Impersonation: every message is signed and carries a one-time number (signing and registry built; attack script not yet).
- Fake reviews: the rules above (built; attack script not yet).
- Bad work: the checker and coordinator verify answers before any credit is given (built; attack script not yet).

## Known limits
- An account that first does honest work for the founder can then lift its friends' scores.
- Owner names are not verified, so one person can use several.
- The founder must be honest: all trust starts there.
- Best score always wins, so a newcomer gets work only when the others drop.
- Solving the quiz again works because maths is cheap to check. Essays would need another way.

## Left out
No real AI model (no API key needed), unless added later.
Keys and used message numbers are kept in memory, so they last for one run.

## Task flow
1. The coordinator finds a writer and a checker by skill, highest score first.
2. The writer returns questions with answers.
3. The checker solves each question again and accepts or rejects the work.
4. The coordinator checks both and reviews them, which changes their scores.
Every request and reply is signed and verified. All agents run in one program.
