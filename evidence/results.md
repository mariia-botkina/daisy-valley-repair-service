# Container test results

Run: 2026-11-28T10:59:46.349936+00:00
Target: http://127.0.0.1:18080

| Check | Expected | Actual | Result |
| --- | --- | --- | --- |
| Normal use | A and B create, read, list and close their own ticket | Both workflows completed | PASS |
| Tenant isolation | A cannot read/change B ticket; B retains the original record | A received 404 for GET and PATCH; B record unchanged and readable | PASS |
| Plan limit | A fourth ticket rejected, count stays 3; B fourth ticket succeeds | A: 409, used=3; B: 201, used=4 | PASS |
| Credentials / tenant spoofing | Unknown token rejected; client cannot set tenant_id | 401 for token, 400 for tenant_id, B count unchanged | PASS |
| Concurrent limit | Concurrent requests cannot exceed B allowance of 10 | 6 created, 4 rejected, final count 10 | PASS |

Requests and responses: [http-transcript.json](http-transcript.json).
The script requires a fresh database and uses synthetic data only.
