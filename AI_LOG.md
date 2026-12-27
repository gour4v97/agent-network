# AI log

| When (IST) | Used AI for | What it got wrong | What I changed or rejected |
|---|---|---|---|
| 27 Dec, ~7 PM | Reading the problem and drafting a roadmap | | Rejected a compressed 4-hour plan; kept the 24-hour plan |
| 27 Dec, evening | Project skeleton, agent profiles, draft design | | |
| 27 Dec, evening | Signing keys, signed messages, registry and tests | | |
| 27 Dec, evening | Discovery, quiz writer and checker, three-agent task and tests | | |
| 27 Dec, evening | Reputation score, signed receipts and reviews, tests | Its draft rule "new accounts carry no weight" meant nobody could ever earn trust, because everyone starts new | The AI fixed it by adding founders as the starting point of trust |
| 27 Dec, evening | The three attacks and their reports | The reputation design it wrote can be beaten by an account that earns trust first | Not fixed. It is shown as its own attack report |
| 27 Dec, evening | Activity log, stop switch, web page and tests | Its first version let a stopped coordinator still choose partners | The AI found it while reviewing its own change, and added a check and a test |
| 27 Dec, night | Testing the setup from a new clone, first draft of the one page | | |
| 27 Dec, night | Stop & Recall: saved reviews and tasks, recall button, tests | The plan expected review and task tables in SQLite, but both were only in memory. It also needed a healthy agent to take over, and there was no spare one | We chose this bonus. The AI built the tables first and added two spare agents to the web page |
