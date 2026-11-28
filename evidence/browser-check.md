# Browser workflow check

Checked on 28 November 2026 against the Docker demo at `http://127.0.0.1:18082`.

1. Opened Pin's workshop using `demo-token-a`.
2. Submitted a remote request for Krosh's scooter with a fictional contact and address.
3. Attached a synthetic 1×1 PNG through the file picker. The page confirmed the upload and displayed the image.
4. Accepted the request, marked pickup, started repair, marked it ready and returned it.
5. Expanded the history and confirmed all six stages. The ticket showed “Возвращена”.
6. The visit counter stayed at one through form submission, photo upload and status changes.

Result: PASS. [Screenshot](browser-workflow.jpg).

This was a separate demo database, not the database used by the automated HTTP checks. The 1×1 photo is intentionally blank and is not a real customer image.
