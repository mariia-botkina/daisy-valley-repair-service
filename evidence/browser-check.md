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

## Visual update

On 28 November 2026 the demo was rebuilt with an inline SVG illustration of Pin, a workshop header, paper-style request cards, plan badges and an allowance bar. The browser check confirmed workshop switching, list refresh and the existing returned scooter request. The API and repair workflow were unchanged. [Updated screenshot](browser-redesign.jpg).

## Populated demo

The sample-data command was run on the existing demo volume. It kept the previous returned scooter, added two A cases and eight B cases, and skipped a third new A case to respect the 3-ticket allowance. The browser showed B’s eight cases, generated item illustrations, descriptions, last repair notes and different statuses. [Screenshot](browser-demo-data.jpg). Counts and isolation were also checked through the API: [demo-data.json](demo-data.json). The seed was separately checked for fresh and already-used databases and repeated runs: [seed-check.json](seed-check.json).

## English service and workshop names

The service is now **Daisy Valley Repair**, with **Pin’s Workshop** and **Kopatych’s Workshop** as separate tenants. The current interface, including errors, file-picker text and date formatting, is English. Existing demo tickets, customer details, notes and picture names were translated without resetting workflow state. A browser DOM check reported `language: en` and no Cyrillic text. List refresh still worked. Current screenshots: [service](browser-english.jpg), [cases](browser-english-cases.jpg). Earlier screenshots above are historical records from the Russian prototype, not the current interface.

## Separate customer and staff workflow

The current `/` page is a customer site, and `/staff` is the separate workshop desk. A browser test chose Kopatych’s Workshop, submitted a fictional watering-can repair with a generated PNG via the file picker and received a private tracking key. In a second tab, staff signed in with B’s token, found the request and accepted it with a pickup note. The customer refreshed tracking and saw “Accepted” and the same note. The customer view had zero “Accept repair” buttons. Screenshots: [submission](browser-customer-submit.jpg), [staff](browser-staff-desk.jpg), [tracking](browser-customer-tracking.jpg). Earlier combined-interface screenshots are historical.

## Account-based customer dashboard

The current site replaces guest tracking keys with customer accounts. In the browser, a synthetic Nyusha account was registered. The prior watering-can request in that tab was automatically linked, retaining its image and acceptance history. A new alarm-clock request with a generated PNG was submitted; its receipt showed a short reference and a My requests button, with no secret key. Signing out cleared the displayed requests. After signing back in, both owned requests and their pictures were present. Screenshots: [receipt](browser-account-receipt.jpg), [dashboard](browser-account-dashboard.jpg). A synthetic account was created only in the local demo; its password is not included in published evidence. Fresh databases do not pre-create it. Earlier key-based screenshots are historical.

## Warm workshop redesign

The latest interface separates home, intake, receipt and account screens and uses the selected warm workshop style. See [the current visual check](browser-warm-check.md) and its screenshots. Earlier screenshots show previous iterations.

## Smeshariki references in the warm interface

Small fixed SVG portraits of Pin and Kopatych replaced the workshop initials. The home eyebrow now explicitly says Smeshariki / Daisy Valley and mentions Krosh’s scooter and Nyusha’s clock. Workshop portraits also appear beside workshop names in customer requests and in the staff overview. The browser confirmed both named portraits on the home page, Kopatych in the customer account and Kopatych in `/staff`. Screenshots: [home](browser-smeshariki-home.jpg), [account](browser-smeshariki-account.jpg). The warm layout and data access were unchanged.
