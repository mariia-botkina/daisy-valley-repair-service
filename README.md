# Daisy Valley Repair — Practical Work 6

A small repair service with a Smeshariki theme. A customer sends a description and photos before bringing anything to the workshop. The workshop reviews the request, accepts or rejects it, picks up the item, repairs it and returns it.

Daisy Valley Repair is the shared service name. Its two independent customer organisations use the same Python application and SQLite database: Pin’s Workshop (A) and Kopatych’s Workshop (B). Krosh and Hedgehog are fictional customers in the test data, not tenants. Pin’s Workshop is one workshop within the service, not the name of the whole service. Workshops do not share request data or inherit access to each other’s records.

This is a local coursework demo. All credentials and records are synthetic. AI was used to implement and test Practical Work 6, as allowed by the assignment.

## Build and run

You need Docker. Python 3 on the host is only needed to run the checks. No pip packages are required.

```sh
docker build -t cloud-work6-tickets:local .
docker run -d --name cloud-work6-tickets -p 127.0.0.1:8080:8080 --mount source=cloud-work6-data,target=/app/data cloud-work6-tickets:local
curl http://127.0.0.1:8080/health
```

Open [http://127.0.0.1:8080](http://127.0.0.1:8080) in a browser. Select a workshop and open it using the displayed demo token. Submit a request, optionally attach photos, then use the buttons in its card to move it through repair or reject it with a reason. The status filter helps separate new, active, returned and rejected requests.

On its first start the service creates tables and the two tenants; tickets and visits start empty. No separate seed command is needed. The Docker volume keeps tickets, photos, status history and analytics between starts. Starting again does not erase records. Databases from the earlier title-only prototype are migrated on startup; old `open` records become `submitted` and old `closed` records become `returned`. Historical fields that did not exist remain empty.

To update an existing demo container, rebuild the image, remove only the old container with `docker rm -f cloud-work6-tickets`, then repeat the run command with the same volume.

## Fill the demo with fictional cases

To populate an existing demo without resetting its data:

```sh
docker exec cloud-work6-tickets python seed_demo.py
```

On a fresh database this adds 3 requests to Pin’s workshop and 8 to Kopatych’s. The cases include a scooter, a torch, a watering can, radios and clocks. There are requests awaiting review, accepted, picked up, in repair, ready, returned and rejected, with customer details and timestamped notes. Each seeded case has a small generated PNG illustration of the item; these are synthetic fixtures, not real photographs.

The script respects each plan’s ticket allowance and keeps existing records and edits. If some allowance is already used, it reports which samples were skipped. Running it again does not duplicate cases or add more visits. Basic can be full after seeding; use Plus to try adding a new request, or use an empty temporary container. No reset or delete command runs as part of seeding.

The script also adds 12 fictional visits for A and 37 for B to demonstrate the 5/20 history retention difference. Existing totals are kept, and retained history is sorted by timestamp. Do not run this command on the fresh container used by the automated acceptance checks.

The interface, seed data and dates are in English. For an existing database populated by the earlier Russian demo, run:

```sh
docker exec cloud-work6-tickets python translate_demo.py
```

This translates the known demo text without changing ticket IDs, statuses, event dates, images or counts. It is safe to repeat. Unrecognised Cyrillic text causes the transaction to stop rather than overwrite it. The legacy translation dictionary is only used for this explicit migration; fresh demo data is already English.

## Plans and demo credentials

| Organisation | Plan | Stored tickets | Photos per ticket | Recent website visits retained | Token |
| --- | --- | --- | --- | --- | --- |
| Pin’s Workshop (A) | basic | 3 | 1 | 5 | `demo-token-a` |
| Kopatych’s Workshop (B) | plus | 10 | 3 | 20 | `demo-token-b` |

Each photo can be up to 1 MiB, in PNG, JPEG or WebP format. Uploads use JSON with base64 data. The server checks the declared type, file signature, size and plan allowance. These are basic demo checks, not a complete image decoder or malware scanner.

The ticket limit counts every stored ticket, including returned and rejected ones. It does not reset each month. The next create request returns HTTP 409 without adding a record. Extra photos also return 409 without adding a photo. There is no delete operation or payment integration.

For website visits, the total counter keeps increasing while only the latest 5 or 20 timestamps are stored. Older timestamps are removed on the next visit. A visit means opening the authenticated demo workspace, including reloading the page with an active session. It does not mean a unique person. Refreshing the ticket list does not add a visit. This is a simple first-party counter called by the page, not a full analytics system.

## Workflow and API

Each new ticket stores a title, customer name, contact, pickup/return address, description, tenant ID and creation time. Photos and timestamped status updates are linked to it.

The accepted route is:

```text
submitted → accepted → picked_up → repairing → ready → returned
```

Alternatively, `submitted → rejected` ends the request before pickup. Rejection requires a reason. Other updates can have a note. Skipping stages or changing a finished request returns 409. Photos can be added while a ticket is still `submitted`; photos are optional so a request can also be reviewed from its description.

| Method and path | Result |
| --- | --- |
| `GET /` | Demo page |
| `GET /health` | Public health check |
| `GET /me` | Own organisation, plan, limits and ticket usage |
| `POST /tickets` | Submit a request; returns 201 |
| `GET /tickets` | List own requests with history and photo metadata |
| `GET /tickets/{id}` | Read own request |
| `PATCH /tickets/{id}` | Update status, with optional `note` |
| `POST /tickets/{id}/photos` | Attach a photo; returns 201 |
| `GET /tickets/{id}/photos/{photo_id}` | Read own photo as base64 JSON |
| `POST /visits` | Record one visit to own workshop page; returns 201 |
| `GET /visits` | Own total visits and retained timestamps |

All API routes other than health and the static page require `Authorization: Bearer <token>`.

Create a request as A:

```sh
curl -i -H 'Authorization: Bearer demo-token-a' -H 'Content-Type: application/json' -d '{"title":"Krosh scooter","customer":"Krosh","contact":"krosh@example.test","address":"Synthetic address: Daisy Valley 1","description":"The wheel is stuck. Please review before pickup."}' http://127.0.0.1:8080/tickets
```

List B’s requests and check A’s usage:

```sh
curl -i -H 'Authorization: Bearer demo-token-b' http://127.0.0.1:8080/tickets
curl -i -H 'Authorization: Bearer demo-token-a' http://127.0.0.1:8080/me
```

Copy the ID from a create response and replace `TICKET_ID`. Accept the request:

```sh
curl -i -X PATCH -H 'Authorization: Bearer demo-token-a' -H 'Content-Type: application/json' -d '{"status":"accepted","note":"Can fix this; pickup agreed"}' http://127.0.0.1:8080/tickets/TICKET_ID
```

Then use `picked_up`, `repairing`, `ready` and `returned` in that order. To decline a new request instead, use `{"status":"rejected","note":"No suitable tools for this repair"}`.

To upload a synthetic test photo, save its JSON body to a file:

```sh
python3 - <<'PY'
import json, runpy
from pathlib import Path
sample = runpy.run_path('tests/checks.py')['PHOTO']
Path('/tmp/pin-photo.json').write_text(json.dumps(sample))
PY
curl -i -H 'Authorization: Bearer demo-token-a' -H 'Content-Type: application/json' --data-binary @/tmp/pin-photo.json http://127.0.0.1:8080/tickets/TICKET_ID/photos
```

Do this while the ticket is still `submitted`. The test photo is a synthetic 1×1 PNG. To use your own demo image, replace its name, MIME type and base64 data; use fictional data only.

A missing or unknown token returns 401. A ticket owned by another tenant returns the same 404 as an unknown ID. Photo endpoints check both the ticket owner and photo owner. The token selects the tenant on the server; sending a tenant ID cannot switch it. Database reads and writes are scoped to that tenant. Count-and-insert operations and status transitions use a SQLite write transaction so concurrent requests cannot exceed allowances or skip stages.

## Repeat the checks

The script requires a fresh database. Use a separate temporary container to keep your demo data:

```sh
docker run -d --name cloud-work6-check -p 127.0.0.1:18080:8080 cloud-work6-tickets:local
curl http://127.0.0.1:18080/health
BASE_URL=http://127.0.0.1:18080 python3 tests/checks.py
docker rm -f cloud-work6-check
```

Wait for health to return `{"status":"ok"}` before running the script. A failed assertion exits with an error. Running the checks again requires a fresh container.

Translation can be checked with `python3 tests/translation_check.py`. It uses a temporary legacy database and verifies state preservation.

The seed can be checked independently without touching your demo database: `python3 tests/seed_check.py`. It uses temporary databases.

Saved evidence:

- [Results with expected and actual outcomes](evidence/results.md).
- [Full HTTP requests and responses](evidence/http-transcript.json), including the synthetic tokens and test PNG.
- [Test container and image identifiers](evidence/container.json).
- [Demo seeding checks](evidence/seed-check.json), [populated cases](evidence/demo-data.json) and [screenshot](evidence/browser-demo-data.jpg).
- [Persistence check](evidence/persistence.json).
- [Browser check](evidence/browser-check.md), [current English service](evidence/browser-english.jpg) and [English cases](evidence/browser-english-cases.jpg).
- [English migration check](evidence/translation-check.json). Earlier screenshots are retained as historical evidence of the Russian prototype.

See [submission-readiness.md](submission-readiness.md) for the requirement-by-requirement check and remaining submission items.

## Implementation changes and remaining submission item

The first prototype only created and closed title-only tickets. After the user described the remote repair workflow, it was extended with customer/contact/address fields, descriptions, photo uploads, acceptance or rejection, pickup and return stages, status history, a browser page and visit statistics. Plans now differ in photo storage and retained visit history as well as the number of stored requests. The selected implementation limits are listed above.

The independently authored Practical Work 5 brief is still needed for the combined submission. The user has supplied rough notes, but the repository does not claim they are a finished 1–2 page design brief with its diagram and acceptance checks. A comparison with that final brief remains to be done.

This demo uses the same workshop token for customer and workshop actions. It does not implement separate customer accounts or staff roles. Test tokens are visible in the demo and hard-coded for local coursework. The page is served by Python’s standard HTTP server. It is meant to run locally, not as a public production service.

Assignment: [Cloud Computing, Practical Works 5–6](https://github.com/KOLBEEV/CloudComputing/blob/main/Practical%20Work%205-6/Task.md).
