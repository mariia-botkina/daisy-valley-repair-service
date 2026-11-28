# Container test results

Run: 2026-11-28T12:02:48.383274+00:00
Target: http://127.0.0.1:18080

| Check | Expected | Actual | Result |
| --- | --- | --- | --- |
| Tenant isolation | A cannot list/read/change B tickets or read/add photos; B stays intact | All 4 direct attempts: 404; B ticket, photo metadata and history unchanged | PASS |
| Photo allowance | Basic keeps 1 photo per ticket, Plus keeps 3; next upload rejected | 1 and 3 photos stored; extra uploads: 409 | PASS |
| Normal use | A and B submit remotely, attach photo, review, pick up, repair and return; history preserved | Both workflows completed with 6 history entries each | PASS |
| Reject before pickup | Workshop can decline with a reason, without pickup; reason required | Empty reason: 400; explained rejection saved; pickup after rejection: 409 | PASS |
| Ticket allowance | A fourth ticket fails without changing count=3; B fourth succeeds | A: 409 and unchanged list; B: 201, used=4 | PASS |
| Visit history | A retains last 5 of 7 visits; B last 20 of 22; totals preserved and isolated | A: total 7 / saved 5; B: total 22 / saved 20 | PASS |
| Validation | Unknown/missing tokens, forged tenant and malformed image rejected | 401 / 401 / 400 / 400; B count unchanged | PASS |
| Concurrent allowance | 6 remaining B slots cannot admit more than 6 of 10 simultaneous requests | 6 created, 4 rejected; final count 10 | PASS |

Requests and responses: [http-transcript.json](http-transcript.json).
Only synthetic records, demo tokens and a 1x1 test PNG were used. A fresh database is required.
