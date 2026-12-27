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

## Attack results
| Attack | Result | Bad agent's score |
|---|---|---|
| Impersonation | Blocked: 5 of 5 attempts refused (taken name, wrong key, changed message, repeated message, forged review) | 0.50 -> 0.50 |
| Fake reviews, new accounts | Blocked: 0 of 20 reviews counted | 0.50 -> 0.50 |
| Fake reviews, patient account | **Got through**: score was lifted to 0.83 and won one task, whose bad work was refused | 0.50 -> 0.83 -> 0.71 |
| Bad work | Blocked: one wrong answer in five was caught and the next task went elsewhere | 0.50 -> 0.33 |

- An impersonator's score doesn't drop, because a forged message can't prove who sent it. Punishing the name on it would hurt the victim.
- The patient account does honest work first, so its later praise counts. The network can't tell that two owner names are one person. A real fix needs verified owners.

## Human control
- The web page shows every action with its reason, from an SQLite log.
- Each log entry's hash covers the one before it, so editing old entries is noticed.
- Every signed message passes one check in the registry. A stopped agent fails it, so it can't take, give or review work, even in the middle of a task.
- Being stopped by a human is not a bad review, so it doesn't change the score.

## Stop & Recall
A stop button prevents future damage. Stop & Recall also cleans up what is already out:
1. Stop the agent, so it can't do more.
2. In one database transaction, mark its finished and running tasks `RECALLED` and its reviews `revoked`.
3. Do each recalled task again. Discovery skips the stopped agent, and the new task remembers the one it replaces.
4. Write one `AGENT_RECALLED` entry with the reason and the counts, and return a receipt.

- No row is deleted. Scores are always worked out from the reviews that still count, so nothing is subtracted by hand.
- Pressing it twice is safe, because only tasks and reviews that are not recalled yet are found.
- A running task notices the recall at its next step and is never delivered.
- It cleans up after the patient attack: recalling the friend account takes mallory from 0.83 back to 0.50 (tested).

## Known limits
- Stop & Recall needs a person to notice the problem. It can't undo anything outside the network, such as an email.
- It doesn't lower the recalled agent's own score, and doesn't reach reviews by others who gained trust from it.
- If no healthy agent has the skill, the replacement ends early and the receipt says so. It is not tried again.
- Stop blocks an agent's next message. It can't interrupt code that is already running inside one step.
- The log can't show that its newest entries were cut off, or that the whole file was rewritten.
- The web page has no login, so it only listens on the same computer.
- An account that first does honest work for the founder can then lift its friends' scores.
- Owner names are not verified, so one person can use several.
- The founder must be honest: all trust starts there.
- Best score always wins, so a newcomer gets work only when the others drop.
- Solving the quiz again works because maths is cheap to check. Essays would need another way.

## Left out
No real AI model (no API key needed), unless added later.
Keys, stops and used message numbers are kept in memory, so they last for one run.
Reviews and tasks from earlier runs stay in the database but don't count, because agents get new keys on each run.

## Task flow
1. The coordinator finds a writer and a checker by skill, highest score first.
2. The writer returns questions with answers.
3. The checker solves each question again and accepts or rejects the work.
4. The coordinator checks both and reviews them, which changes their scores.
Every request and reply is signed and verified. All agents run in one program.
