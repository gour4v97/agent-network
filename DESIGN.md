# Design (draft)

## Agents
| Agent | Skill | Allowed to |
|---|---|---|
| Coordinator | plan tasks | find partners, assign and review work |
| Question writer | write maths questions | submit questions |
| Checker | solve maths questions | accept or reject answers |

## Reputation (planned)
Score = (good + 1) / (good + bad + 2), starting at 0.5.
Only verified results of real tasks change it.

## Attacks and defences (planned unless marked built)
- Impersonation: every message is signed and carries a one-time number (signing and registry built; attack script not yet).
- Fake reviews: only the task's requester can review; same-owner and new accounts carry no weight.
- Bad work: the checker and code verify answers before any credit is given.

## Known limit
Different owners who do real tasks for each other could still raise their scores.

## Left out
No real AI model (no API key needed), unless added later.
Keys and used message numbers are kept in memory, so they last for one run.

## Task flow
1. The coordinator finds a writer and a checker by skill, highest score first.
2. The writer returns questions with answers.
3. The checker solves each question again and accepts or rejects the work.
Every request and reply is signed and verified. All agents run in one program.
