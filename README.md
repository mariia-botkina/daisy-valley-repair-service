# Daisy Valley Repair — Practical Work 6

A small repair service with a Smeshariki theme. Customers submit a description and pictures before bringing anything to a workshop. The workshop reviews the request, accepts or rejects it, collects the item, repairs it and returns it.

**Daisy Valley Repair** is the service. **Pin’s Workshop** (A) and **Kopatych’s Workshop** (B) are its two independent customer organisations. Their requests, pictures, histories and analytics are separate. Krosh, Hedgehog and the other characters are fictional repair customers, not tenants.

The service has two separate interfaces:

- `/` — customer site: choose a workshop, submit a request, keep a private tracking key and check replies. No staff token is needed.
- `/staff` — workshop desk: staff sign in, review their own queue and update repairs. The customer page does not show the staff queue, plan data or repair controls.

This is local coursework using synthetic data and test credentials. AI was used to implement and test Practical Work 6, as allowed by the assignment.

## Build and run

You need Docker. Python 3 on the host is only needed for the check scripts. No pip packages are required.

```sh
docker build -t cloud-work6-tickets:local .
docker run -d --name cloud-work6-tickets -p 127.0.0.1:8080:8080 --mount source=cloud-work6-data,target=/app/data cloud-work6-tickets:local
curl http://127.0.0.1:8080/health
```

Open [the customer site](http://127.0.0.1:8080/) or [the workshop desk](http://127.0.0.1:8080/staff).

First startup creates the tables, two workshops and plans. Tickets start empty. The named Docker volume keeps requests, pictures, status histories, customer tracking sessions and visit history. Startup does not reset the data.

To update an existing demo, rebuild, remove only its container with `docker rm -f cloud-work6-tickets` and repeat the run command with the same volume. The service migrates the earlier title-only database. Its `open`/`closed` states become `submitted`/`returned`; previously absent text fields remain empty.

## Try the customer-to-workshop workflow

1. On `/`, choose a workshop which is accepting requests. Start a request, fill in the item, name, contact, collection address and description, then optionally attach pictures.
2. Submit. The receipt gives a private tracking key. Save it: anyone with it can view this one request and its pictures. It does not allow status changes or access to other customers’ requests.
3. On `/staff`, choose the receiving workshop and sign in with its test token below. Find the request, write a reply and accept it, or reject it with a reason.
4. On the customer page, enter the saved key and select **Find my request**. The workshop’s status and notes are visible. Customers can add pictures while the request is still awaiting review.
5. Staff can progress an accepted request through pickup, repair, readiness and return. The customer can refresh their own tracking view after each change.

There is no customer registration step in this prototype. Customer and staff credentials have separate permissions. A tracking key is scoped to one request, even when another customer uses the same workshop.

## Plans and staff test credentials

| Workshop | Plan | Stored requests | Pictures per request | Recent visits retained | Staff token |
| --- | --- | --- | --- | --- | --- |
| Pin’s Workshop (A) | basic | 3 | 1 | 5 | `demo-token-a` |
| Kopatych’s Workshop (B) | plus | 10 | 3 | 20 | `demo-token-b` |

The request allowance counts all stored tickets, including rejected and returned ones. It does not reset monthly. The next submission returns 409 without creating a record, including through the public customer flow. A full workshop is marked as not accepting requests in the directory.

Pictures can be PNG, JPEG or WebP, up to 1 MiB each. The server checks size, file signature and allowance. Additional pictures are only accepted before review. There is no deletion or payment integration.

The total visit count is retained, while only the latest 5 or 20 timestamps are kept. Opening a customer request form creates a workshop-scoped customer session and records a visit. Staff sign-in and queue refresh do not increment it. The staff-only `POST /visits` endpoint remains available for the repeatable coursework checks. These are demo visits, not unique people or a complete analytics product.

## Fill the demo with fictional cases

```sh
docker exec cloud-work6-tickets python seed_demo.py
```

A fresh database gets 3 A requests and 8 B requests, covering all repair stages and an explained rejection. Each case has fictional contact/address details, timestamped notes and a generated PNG illustration. The pictures are synthetic fixtures, not real customer photographs.

Seeding preserves existing records and edits, respects plan limits and reports skipped samples. Running it again does not duplicate records or visits. Basic may be full afterwards; Plus normally has two free slots for trying customer submissions. No records are deleted or reset.

The script adds 12 sample visits for A and 37 for B, keeping existing totals and the allowed recent history. Do not seed the fresh containers used for acceptance checks.

For an earlier Russian demo database:

```sh
docker exec cloud-work6-tickets python translate_demo.py
```

This explicitly translates known demo text in place while keeping IDs, workflow state, dates, images and counts. It is safe to repeat. Unknown Cyrillic text stops the transaction instead of being overwritten. New seed data and both interfaces are already English.

Seeded historical requests do not have customer tracking keys: they are staff demonstration records. Requests submitted through the new customer site receive their own key.

## API and access checks

| Route | Access and result |
| --- | --- |
| `GET /`, `GET /staff` | Public HTML; API data still requires the relevant credential |
| `GET /health` | Public health check |
| `GET /workshops` | Public names, picture allowances and availability; no staff credentials or customer records |
| `POST /customer/session` | Public selection of a listed workshop; returns a new random customer key |
| `GET /customer/request` | Customer key: read the one linked request |
| `GET /me` | Staff only: own workshop plan and usage |
| `POST /tickets` | Staff: create for own workshop; unbound customer key: submit one request |
| `GET /tickets` | Staff only: own workshop queue |
| `GET /tickets/{id}` | Staff: own workshop; customer: only their one request |
| `PATCH /tickets/{id}` | Staff only: update own request’s status with optional note |
| `POST /tickets/{id}/photos` | Staff or customer with access to this request; before review and within allowance |
| `GET /tickets/{id}/photos/{photo_id}` | Staff or customer with access to both the request and picture |
| `GET /visits`, `POST /visits` | Staff only: own visit history, or record a diagnostic visit |

Requests use `Authorization: Bearer <token>`. The public session endpoint accepts only a named workshop (`pin` or `kopatych`); the server maps it to the organisation. Later customer requests derive the organisation from the verified key, not a client-provided tenant ID. The session is atomically bound to its first created request. Only a SHA-256 hash of the random customer key is stored in SQLite.

Customer keys cannot read plan or analytics data, list the workshop queue, change repair statuses or create a second request. Same-workshop customer isolation is enforced as well as A/B tenant isolation. Incorrect ownership returns 404 without exposing another request. Invalid credentials return 401 and attempts to use staff-only operations with a customer key return 403.

Staff requests derive the tenant from the configured token. Every tenant-data query includes that tenant. Write transactions protect allowance checks, session binding and status transitions against concurrent requests.

The repair route is:

```text
submitted → accepted → picked_up → repairing → ready → returned
```

Or `submitted → rejected`, with a mandatory reason. Skipping stages or changing a finished request returns 409. Notes are customer-visible; there is no separate private staff-note field.

## Example API requests

Open a customer intake session:

```sh
curl -i -H 'Content-Type: application/json' -d '{"workshop":"kopatych"}' http://127.0.0.1:8080/customer/session
```

Copy its `token` into `CUSTOMER_KEY` below. Submit a request:

```sh
curl -i -H 'Authorization: Bearer CUSTOMER_KEY' -H 'Content-Type: application/json' -d '{"title":"Krosh scooter","customer":"Krosh","contact":"krosh@example.test","address":"Sample address: Daisy Valley 1","description":"The wheel is stuck. Please review before pickup."}' http://127.0.0.1:8080/tickets
curl -i -H 'Authorization: Bearer CUSTOMER_KEY' http://127.0.0.1:8080/customer/request
```

Staff can inspect the receiving queue and accept a request. Replace `TICKET_ID` with the returned ID:

```sh
curl -i -H 'Authorization: Bearer demo-token-b' http://127.0.0.1:8080/tickets
curl -i -X PATCH -H 'Authorization: Bearer demo-token-b' -H 'Content-Type: application/json' -d '{"status":"accepted","note":"Can fix this. Pickup tomorrow morning."}' http://127.0.0.1:8080/tickets/TICKET_ID
curl -i -H 'Authorization: Bearer CUSTOMER_KEY' http://127.0.0.1:8080/customer/request
```

For A, staff use `demo-token-a`, and a customer session uses `{"workshop":"pin"}`. Staff can also create requests directly through `POST /tickets` for the coursework API checks.

To attach a synthetic sample image before review:

```sh
python3 - <<'PY'
import json, runpy
from pathlib import Path
Path('/tmp/daisy-photo.json').write_text(json.dumps(runpy.run_path('tests/checks.py')['PHOTO']))
PY
curl -i -H 'Authorization: Bearer CUSTOMER_KEY' -H 'Content-Type: application/json' --data-binary @/tmp/daisy-photo.json http://127.0.0.1:8080/tickets/TICKET_ID/photos
```

## Repeat the checks

Each HTTP check script needs its own fresh container. The scripts save real requests/responses and actual results.

```sh
docker run -d --name cloud-work6-check -p 127.0.0.1:18080:8080 cloud-work6-tickets:local
curl http://127.0.0.1:18080/health
BASE_URL=http://127.0.0.1:18080 python3 tests/checks.py
docker rm -f cloud-work6-check

docker run -d --name cloud-work6-customer-check -p 127.0.0.1:18081:8080 cloud-work6-tickets:local
curl http://127.0.0.1:18081/health
BASE_URL=http://127.0.0.1:18081 python3 tests/customer_checks.py
docker rm -f cloud-work6-customer-check
```

Wait for each health endpoint to return `{"status":"ok"}` before its script. Failed assertions exit with an error. Do not run both scripts on the same populated database.

The temporary-database checks do not touch the demo:

```sh
python3 tests/seed_check.py
python3 tests/translation_check.py
```

Evidence:

- [8 tenant/workflow/allowance checks](evidence/results.md) and [full HTTP transcript](evidence/http-transcript.json).
- [7 customer and permission checks](evidence/customer-results.json) and [customer HTTP transcript](evidence/customer-http-transcript.json).
- [Container identities](evidence/container.json), [seed checks](evidence/seed-check.json) and [translation check](evidence/translation-check.json).
- [Browser check](evidence/browser-check.md): [customer submission](evidence/browser-customer-submit.jpg), [staff desk](evidence/browser-staff-desk.jpg), [customer tracking](evidence/browser-customer-tracking.jpg).
- [Storage persistence](evidence/persistence.json) and [customer tracking-key persistence](evidence/customer-persistence.json). Earlier screenshots in this directory are historical, including the former combined staff/customer prototype.

## Implementation changes and submission status

The initial title-only API was extended after the supplied workflow notes: customer details, pictures, acceptance/rejection, pickup and return, status history and visit history were added. The former combined page has now been replaced by a public customer site and a separate staff desk. Customer keys are scoped to a single request, and only staff can change repair stages. The selected plans differ in requests, pictures and retained visits.

The independently authored 1–2 page Practical Work 5 brief, its diagram and three acceptance checks are still required. Final comparison with that brief remains pending. See [submission-readiness.md](submission-readiness.md).

Staff credentials are preconfigured test credentials and are displayed only on the teaching-demo staff sign-in page and in these instructions. Customer keys are bearer credentials: users need to keep them to track requests. This prototype has no customer accounts, key recovery, expiry or public-production hardening. It runs locally using Python’s standard HTTP server and SQLite. Payment integration is outside the assignment scope.

Assignment: [Cloud Computing, Practical Works 5–6](https://github.com/KOLBEEV/CloudComputing/blob/main/Practical%20Work%205-6/Task.md).
