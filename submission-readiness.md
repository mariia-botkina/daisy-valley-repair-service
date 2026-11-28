# Submission readiness

Checked against [Practical Works 5–6](https://github.com/KOLBEEV/CloudComputing/blob/main/Practical%20Work%205-6/Task.md) on 28 November 2026.

The implementation covers the technical scope of Practical Work 6. The combined submission is still missing the independently written Practical Work 5 brief and a final comparison with that brief.

| Requirement | Current implementation and evidence | Status |
| --- | --- | --- |
| 6.1: workflow, two tenants, different plans, verified credentials | Remote request, pictures, review, pickup, repair, return or explained rejection. A and B use different configured tokens and plans. The server maps the token to the organisation. Both complete the workflow in the container checks. | Implemented; final alignment with the Work 5 brief pending |
| 6.2: all tenant records scoped; reject A access to B data | Tickets, photo reads/uploads, status changes, history, usage and visit analytics are scoped to the verified tenant. Customer access is further restricted to records owned by the verified account, including when customers share a workshop. Staff-only operations are denied to customer accounts. The tests reject A’s read/update/photo attempts for B’s ticket and then confirm B’s complete record is unchanged. | Verified |
| 6.3: server-side plan allowance | Ticket limits are 3 and 10. The fourth A request fails with 409 and its list stays unchanged; the fourth B request succeeds. Concurrent creates are checked. Photo allowances and visit-history retention also differ. | Verified |
| 6.4: Docker build/run and documentation | Dockerfile builds from source, the app runs locally, README provides build/run commands, demo tokens, request examples and optional sample-data initialisation. SQLite volume persistence has been checked. | Verified |
| 6.5: normal use, isolation and limit checks with evidence | `evidence/results.md` records expected and actual results. Full HTTP requests/responses and container identity are saved alongside browser evidence. | Verified |
| GitHub deliverable | The repository contains source, Dockerfile, README and test evidence. It is private; the recipient needs repository access. | Files prepared; recipient access still needs arranging |
| Work 5 design brief and diagram | Rough notes have been supplied. They are not a complete independently authored 1–2 page brief, diagram and three acceptance checks. | Missing |
| Changes from the final design | README explains the implemented extensions, but a final comparison requires the completed Work 5 brief. | Pending |

## Service and workshop names

**Daisy Valley Repair** is the shared service. **Pin’s Workshop** (A) and **Kopatych’s Workshop** (B) are separate customer organisations within it. Each has its own records, token and plan. This is a service/workshop relationship, not a parent account with access to both organisations’ data.

## Scope of the prototype

The assignment explicitly allows an HTTP API, preconfigured test tokens and fixed plans, and excludes payment integration. A local SQLite database and the small standard-library server are adequate for this demonstration. Customer and staff permissions are now separate. The customer site supports registration, sign-in/sign-out, workshop selection, remote submissions, pictures and My requests for all account-owned repairs. Only staff tokens can list queues, see analytics or update repair stages. Ten additional container checks verify account isolation, authentication, logout, workflow access and browser write restrictions. Payment handling and production hosting are not implemented. Customer login sessions expire after seven days and are revoked on logout. Password recovery and verification emails are not implemented in this local prototype.

The final Work 5 brief should only promise a workflow the submitted prototype actually supports. Features promised there beyond the supplied rough notes would need to be implemented or recorded as changes before submission.

The customer-to-staff browser flow has also been checked: the earlier request was imported into a newly registered account, another request with a picture was submitted, and both remained in My requests after signing out and signing back in. No user-facing tracking key remains. See `evidence/browser-check.md`.
