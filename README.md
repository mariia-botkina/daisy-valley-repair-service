# Daisy Valley Repair — Practical Work 6

A small repair service with a Smeshariki theme. A customer creates an account, sends a repair request with pictures and follows the workshop’s replies in **My requests**. Workshop staff use a separate desk to review requests, collect items, repair them and return them.

**Daisy Valley Repair** is the shared service. **Pin’s Workshop** (A) and **Kopatych’s Workshop** (B) are two independent customer organisations with separate records, plans and staff tokens. Individual repair customers have personal accounts; they are not tenants. One person can send requests to different workshops, but can only see requests belonging to their own account.

This is local coursework. All sample records and test credentials are synthetic. AI was used for implementation and testing of Practical Work 6, as allowed by the assignment.

## Build and start

You need Docker. Python 3 on the host is only needed for the check scripts. There are no pip dependencies.

```sh
docker build -t cloud-work6-tickets:local .
docker run -d --name cloud-work6-tickets -p 127.0.0.1:8080:8080 --mount source=cloud-work6-data,target=/app/data cloud-work6-tickets:local
curl http://127.0.0.1:8080/health
```

Open [the customer site](http://127.0.0.1:8080/) or [the staff desk](http://127.0.0.1:8080/staff). The customer navigation switches between Workshops, the new-request form and My requests as separate screens. The interface uses a warm cream, green and terracotta palette.

Startup creates the database and two configured workshops. A fresh database has no customer accounts or requests. Register through the customer page. The Docker volume keeps accounts, sessions, requests, pictures, status history and visit statistics. Startup does not reset data.

To update, rebuild the image, remove only the old container with `docker rm -f cloud-work6-tickets` and repeat the run command with the same volume. Existing tables are migrated. Requests from the early title-only prototype keep their IDs; `open` becomes `submitted` and `closed` becomes `returned`.

## Customer and staff workflow

1. On `/`, create an account with a name, email and password of 10–128 characters, or sign in to an existing account.
2. Choose a workshop which is accepting requests. Name and contact are prefilled from the account. Describe the problem, enter a pickup address and optionally attach pictures.
3. Submit. The receipt gives a short reference and a **Go to My requests** button. There is no tracking key to copy or save.
4. On `/staff`, select the receiving workshop and use its test token below. Review the request, accept it or reject it with a reason, then move accepted repairs through the stages.
5. In the customer account, use **Refresh updates**. Its own requests, pictures, workshop notes and repair history are visible. Requests can be filtered by stage. Customers can add pictures while awaiting review but cannot change repair status.
6. Sign out and sign in again: requests remain linked to the account. Staff access stays separate from customer login.

The workflow is:

```text
submitted → accepted → picked_up → repairing → ready → returned
```

Or `submitted → rejected` with a required reason. Notes are customer-visible. There is no separate private staff-note field.

## Plans and staff test credentials

| Workshop | Plan | Active requests | Pictures per request | Recent visits retained | Staff token |
| --- | --- | --- | --- | --- | --- |
| Pin’s Workshop (A) | basic | 3 | 1 | 5 | `demo-token-a` |
| Kopatych’s Workshop (B) | plus | 10 | 3 | 20 | `demo-token-b` |

The request limit counts active requests, including submitted ones. Returned and rejected requests free capacity immediately; their pictures and repair history remain available. It does not reset monthly. The next create returns 409 without adding a record. A full workshop stops accepting requests in the public directory. The server checks the same allowance for staff and customer submissions.

Staff can change their own plan from the workshop overview (`PATCH /plan`, body `{"plan":"basic"}` or `{"plan":"plus"}`). Changes persist across restarts. A downgrade returns 409 if active requests exceed the new limit. Existing pictures and request history are preserved; future uploads follow the new picture limit. Visit timestamps are trimmed to the new retention limit, while the total visit count stays unchanged. This demo has no billing.

Pictures can be PNG, JPEG or WebP, up to 1 MiB each. The server checks the size, file signature, status and allowance. Extra uploads or uploads after review are rejected. Payment integration and deleting requests are outside this prototype.

A customer visit is recorded when a signed-in customer opens a request form for a workshop. The total counter is kept, but only the last 5 or 20 timestamps remain. Staff sign-in and queue refresh do not add visits. The staff-only `POST /visits` endpoint is retained for the coursework checks. These are demo page/form visits, not unique visitors.

## Accounts and data access

Customer passwords are stored as salted PBKDF2-HMAC-SHA256 hashes with 600,000 iterations. Each login creates a random session; only its SHA-256 hash is stored in SQLite. The browser receives an HttpOnly, SameSite=Strict cookie with a seven-day lifetime. Expired or signed-out sessions are rejected server-side. Cookies use local HTTP for this localhost exercise.

Account requests are scoped to the verified account. A customer cannot read another customer’s requests or pictures, including within the same workshop. Staff requests derive their tenant from the verified configured token, and staff cannot access the other organisation’s data.

Selecting a workshop creates an internal intake nonce bound to the signed-in account and the server’s workshop directory. The frontend uses it once when submitting; it is not displayed as a customer-facing credential. It cannot be used without the matching account cookie or reused for duplicate submission. Ticket ownership and tenant association are assigned by the server, not accepted from form fields.

The public customer page contains no staff tokens or staff queue. Only staff credentials can change repair stages, list an organisation’s queue or inspect plans and analytics. JSON write requests with a mismatched Origin are rejected. Browser UI and seed data are in English.

## Fill the demo

```sh
docker exec cloud-work6-tickets python seed_demo.py
```

A fresh database gets 3 A requests and 8 B requests in different repair stages, with fictional contact/address details, notes and generated PNG illustrations. The images are sample fixtures, not real photographs. Existing records and edits are kept; requests which would exceed an allowance are skipped. Repeating the command does not duplicate records or visits.

Basic may be full after seeding; Plus normally has four free places for customer submissions. Use an empty test container for repeatable checks. Historical seed cases remain staff demonstration records; registering an account with a matching name or email does not give access to them.

The script adds 12 sample visits for A and 37 for B, preserving existing totals and applying the plan’s history retention.

To translate the older Russian fixture database without resetting its records:

```sh
docker exec cloud-work6-tickets python translate_demo.py
```

### Existing requests from the former key-based demo

If this browser tab still has its previous demo key in session storage, signing in or registering automatically links that request to the account. IDs, dates, pictures and repair history are preserved. The old key is consumed, and no new tracking-key screen is shown.

For an earlier key held outside the browser, a signed-in account can explicitly import it through `POST /account/claim` with `{"tracking_key":"OLD_KEY"}`. A request already owned by another account cannot be claimed. Old keys alone no longer grant access to request data.

## API

| Route | Access |
| --- | --- |
| `GET /`, `GET /staff`, `GET /health` | Public pages and health |
| `PATCH /plan` | Staff changes its own Basic/Plus plan; active-count downgrade guard |
| `GET /workshops` | Public names, picture limits and availability |
| `POST /account/register` | Create a customer account and set its session cookie |
| `POST /account/login` | Verify email/password and set a new session cookie |
| `POST /account/logout` | Revoke current session and clear cookie |
| `GET /account` | Current signed-in customer profile |
| `GET /account/requests` | All requests owned by the signed-in customer |
| `POST /account/claim` | Signed-in migration of one known old demo key |
| `POST /customer/session` | Signed-in customer selects a listed workshop; returns internal intake nonce |
| `GET /me` | Staff only: own organisation, plan and usage |
| `POST /tickets` | Staff for own workshop, or customer with account cookie and its intake nonce |
| `GET /tickets` | Staff only: own organisation’s queue |
| `GET /tickets/{id}` | Owning account or receiving workshop staff |
| `PATCH /tickets/{id}` | Receiving workshop staff only |
| `POST /tickets/{id}/photos` | Owning account or staff, before review and within allowance |
| `GET /tickets/{id}/photos/{photo_id}` | Owning account or receiving workshop staff |
| `GET /visits`, `POST /visits` | Staff only: own analytics or diagnostic visit |

Missing/expired credentials return 401. Disallowed staff operations return 403. Another customer’s or organisation’s request returns 404. Invalid data returns 400. Exhausted allowances, duplicate intake submissions or invalid workflow transitions return 409.

### Example requests

Choose your own demo password in place of `YOUR_DEMO_PASSWORD`, then register a synthetic account and store its cookie locally:

```sh
curl -i -c /tmp/daisy-demo-cookies.txt -H 'Content-Type: application/json' -d '{"name":"Krosh","email":"krosh@example.test","password":"YOUR_DEMO_PASSWORD"}' http://127.0.0.1:8080/account/register
curl -i -b /tmp/daisy-demo-cookies.txt -H 'Content-Type: application/json' -d '{"workshop":"kopatych"}' http://127.0.0.1:8080/customer/session
```

Copy the returned internal `token` into `INTAKE_TOKEN`. It is only needed for creating this request:

```sh
curl -i -b /tmp/daisy-demo-cookies.txt -H 'Authorization: Bearer INTAKE_TOKEN' -H 'Content-Type: application/json' -d '{"title":"Krosh scooter","customer":"Krosh","contact":"krosh@example.test","address":"Sample address: Daisy Valley 1","description":"The wheel is stuck. Please review before pickup."}' http://127.0.0.1:8080/tickets
curl -i -b /tmp/daisy-demo-cookies.txt http://127.0.0.1:8080/account/requests
```

B staff can review it; replace `TICKET_ID` with the created ID:

```sh
curl -i -H 'Authorization: Bearer demo-token-b' http://127.0.0.1:8080/tickets
curl -i -X PATCH -H 'Authorization: Bearer demo-token-b' -H 'Content-Type: application/json' -d '{"status":"accepted","note":"Can fix this. Pickup tomorrow morning."}' http://127.0.0.1:8080/tickets/TICKET_ID
curl -i -b /tmp/daisy-demo-cookies.txt http://127.0.0.1:8080/account/requests
```

For A, staff use `demo-token-a` and intake selects `pin`. Staff can also create requests directly through the API for the acceptance checks. Photo uploads use JSON fields `name`, `mime_type` and `data_base64` with the account cookie or staff token.

## Repeat checks

The tenant and customer suites require separate fresh containers. Run the plan suite after the tenant suite on the same container. Wait for its health endpoint to return `{"status":"ok"}`. Do not seed the check databases.

```sh
docker run -d --name cloud-work6-check -p 127.0.0.1:18080:8080 cloud-work6-tickets:local
curl http://127.0.0.1:18080/health
BASE_URL=http://127.0.0.1:18080 python3 tests/checks.py
BASE_URL=http://127.0.0.1:18080 python3 tests/plan_checks.py
docker rm -f cloud-work6-check

docker run -d --name cloud-work6-account-check -p 127.0.0.1:18081:8080 cloud-work6-tickets:local
curl http://127.0.0.1:18081/health
BASE_URL=http://127.0.0.1:18081 python3 tests/customer_checks.py
docker rm -f cloud-work6-account-check

python3 tests/seed_check.py
python3 tests/translation_check.py
```

Evidence:

- [8 tenant/workflow/allowance checks](evidence/results.md) and [full HTTP transcript](evidence/http-transcript.json).
- [10 account/customer checks](evidence/customer-results.json) and [HTTP transcript](evidence/customer-http-transcript.json), using synthetic accounts, runtime-generated passwords and redacted credential fields.
- [Plan changes and restart persistence](evidence/plan-results.json), [capacity and plan UI check](evidence/capacity-plan-check.md).
- [Account persistence, session expiry, password storage and legacy import](evidence/account-persistence.json).
- [Container identities](evidence/container.json), [seed checks](evidence/seed-check.json), [translation check](evidence/translation-check.json).
- [Browser workflow checks](evidence/browser-check.md) and [current visual/navigation check](evidence/browser-warm-check.md).
- Current character references: [home with Pin and Kopatych](evidence/browser-smeshariki-home.jpg), [account with workshop portraits](evidence/browser-smeshariki-account.jpg). The warm layout is also shown in the earlier [staff desk](evidence/browser-warm-staff.jpg) and [submission receipt](evidence/browser-warm-receipt.jpg).

Earlier screenshots and persistence reports are historical records of the former combined interface or key-based guest prototype.

## Implementation changes and submission status

The title-only API was extended with customer details, pictures, acceptance/rejection, pickup and return, repair history and visit history. The combined page was split into customer and staff sites. Customer accounts with registration, sign-in, sign-out and an owned-request dashboard now replace the former user-facing tracking keys. The old keys are only supported for migration into an account.

The independently authored Practical Work 5 brief, diagram and three acceptance checks are still required, followed by comparison with this implementation. See [submission-readiness.md](submission-readiness.md).

This local prototype does not send verification emails or implement password recovery, payment processing or production hosting. Staff use fixed test credentials. Use fictional account and contact details for this coursework.

Assignment: [Cloud Computing, Practical Works 5–6](https://github.com/KOLBEEV/CloudComputing/blob/main/Practical%20Work%205-6/Task.md).
