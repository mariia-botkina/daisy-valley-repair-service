# Pin’s Repair Bureau — Practical Work 6

A small repair-ticket service with a Smeshariki theme. The test customers are two independent organisations: Pin Repair (A) and Kopatych Repair (B). Krosh and Hedgehog appear only in synthetic ticket titles; they are not tenants. A workshop creates a repair request, reads it and closes it when the repair is finished. Both workshops use the same Python application and SQLite database.

This is a local coursework demo. All records and tokens are synthetic. AI was used to implement and test Practical Work 6, as allowed by the assignment.

## Run with Docker

You need Docker and Python 3 on the host (Python is only needed for the test script). No pip packages are required.

```sh
docker build -t cloud-work6-tickets:local .
docker run -d --name cloud-work6-tickets -p 127.0.0.1:8080:8080 --mount source=cloud-work6-data,target=/app/data cloud-work6-tickets:local
curl http://127.0.0.1:8080/health
```

On its first start the application creates the tables and two tenants. Tickets start empty. Restarting the container keeps the data in the Docker volume. Seeding is idempotent and does not overwrite existing tenants.

| Organisation | Plan | Maximum stored tickets | Test token |
| --- | --- | --- | --- |
| Pin Repair (A) | basic | 3 | `demo-token-a` |
| Kopatych Repair (B) | plus | 10 | `demo-token-b` |

The limit counts all stored tickets, including closed ones. It is not a monthly limit. There is no delete operation or payment integration in this prototype.

## Try the workflow

```sh
curl -i -H 'Authorization: Bearer demo-token-a' -H 'Content-Type: application/json' -d '{"title":"Krosh: broken scooter"}' http://127.0.0.1:8080/tickets
curl -i -H 'Authorization: Bearer demo-token-a' http://127.0.0.1:8080/tickets
curl -i -H 'Authorization: Bearer demo-token-b' -H 'Content-Type: application/json' -d '{"title":"Hedgehog: broken torch"}' http://127.0.0.1:8080/tickets
curl -i -H 'Authorization: Bearer demo-token-b' http://127.0.0.1:8080/me
```

Copy an ID from the create response and replace `TICKET_ID` below:

```sh
curl -i -H 'Authorization: Bearer demo-token-a' http://127.0.0.1:8080/tickets/TICKET_ID
curl -i -X PATCH -H 'Authorization: Bearer demo-token-a' -H 'Content-Type: application/json' -d '{"status":"closed"}' http://127.0.0.1:8080/tickets/TICKET_ID
```

| Method and path | Result |
| --- | --- |
| `GET /health` | Public health check |
| `GET /me` | Current organisation, plan, allowance and usage |
| `POST /tickets` | Create ticket with a `title`; returns 201 |
| `GET /tickets` | List own tickets |
| `GET /tickets/{id}` | Read own ticket |
| `PATCH /tickets/{id}` | Set own ticket status to `open` or `closed` |

A missing or unknown token returns 401. An unknown ticket and another organisation's ticket both return 404 with the same body. Invalid input returns 400. Creating a ticket after the allowance is used returns 409, for example:

```json
{"error":"plan_limit_reached","limit":3,"used":3}
```

The token is looked up on the server; the request cannot choose a tenant ID. All ticket queries include the verified tenant ID. The count and insert run in one `BEGIN IMMEDIATE` transaction so concurrent requests cannot overrun the allowance.

## Repeat the checks

The checks require an empty ticket database. Use a separate temporary container so existing demo records are kept:

```sh
docker run -d --name cloud-work6-check -p 127.0.0.1:18080:8080 cloud-work6-tickets:local
curl http://127.0.0.1:18080/health
BASE_URL=http://127.0.0.1:18080 python3 tests/checks.py
docker rm -f cloud-work6-check
```

Wait for the health endpoint to return `{"status":"ok"}` before running the script. Every assertion must pass for the command to exit successfully. Running it again requires a fresh check container.

The saved run is in [evidence/results.md](evidence/results.md). Full requests and responses, including the synthetic credentials, are in [evidence/http-transcript.json](evidence/http-transcript.json). Checks cover both workflows, rejected cross-tenant reads and updates, an unchanged B record, the plan boundary, invalid credentials, tenant spoofing and concurrent creates.

Before the theme rename, a separate [persistence check](evidence/persistence.json) created a ticket, removed the container, and started a new container using the same named volume. The ticket and usage count were preserved. The temporary container and volume were removed after that check.

## Practical Work 5 and changes

The independently written design brief for Practical Work 5 has not been supplied yet. It is not generated or included here. The user selected the repair-bureau topic. The implemented limits still need to be compared with the independently written brief. A final comparison of design and implementation still needs to be added after the brief is available.

For this prototype, the implementation choices are a JSON API, SQLite, two preconfigured tokens and a limit on stored tickets. There is no frontend: the assignment permits an HTTP API. Demo tokens are hard-coded only for local coursework; this is not an authentication setup for a public service.

Task: [Cloud Computing, Practical Works 5–6](https://github.com/KOLBEEV/CloudComputing/blob/main/Practical%20Work%205-6/Task.md).
