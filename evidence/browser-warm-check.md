# Warm workshop interface check

Checked on 28 November 2026. The selected direction was a warm, quiet workshop: cream background, forest-green actions, terracotta accents and serif page headings. The former clouds, large character illustration, tape and heavy outlines were removed.

| Check | Expected | Observed |
| --- | --- | --- |
| Workshops screen | Directory is separate from the account and request form | Only the home introduction and workshop cards were visible on `#workshops` |
| Account navigation | My requests opens its own screen with saved data | Two existing requests and their pictures remained visible; the directory was hidden |
| Filter and history | In-progress filter hides the pending request; history opens on demand | Accepted watering-can request remained; its two updates expanded correctly |
| Staff page | Queue is available without the old marketing header | Workshop overview and repair queue appeared directly below navigation |
| New request flow | Choosing a workshop while signed out leads to authentication and then back to the selected form | Verified using a temporary clean container at `localhost:18083`, separate from the main demo database |
| Submission | Filled form saves the request and opens confirmation; My requests shows it | A synthetic desk-lamp request was created, confirmation opened on `#receipt`, and the request appeared on `#account-area` |
| Narrow and wide layout | Readable layout in a narrow browser pane and a wide desktop page | Both were inspected visually; cards and form columns adapted without observed overlap |

The temporary visual-check account used a generated password held only in memory. It was not added to documentation or logs. The temporary tab and container were removed after verification. The main demo’s accounts, requests and allowances were retained.

Screenshots:

- [Main demo home](browser-warm-home.jpg)
- [Main demo account](browser-warm-account.jpg)
- [Main demo staff desk](browser-warm-staff.jpg)
- [Temporary clean-demo submission receipt](browser-warm-receipt.jpg)

The API and access checks were not changed by this visual update. The existing API reports remain evidence for the backend; this report covers the changed page structure and browser interactions.
