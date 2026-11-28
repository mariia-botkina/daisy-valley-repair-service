# Capacity and plan check — 2026-11-28

The updated Docker service runs at http://127.0.0.1:18082 with the existing volume.

- Pin: 2 active / 3 allowed, 3 saved requests. The returned scooter remains in the queue history.
- Kopatych: 7 active / 10 allowed, 10 saved requests. Returned and rejected records remain visible.
- In the staff UI, changing Kopatych to Basic is refused with an explanation: 7 active requests exceed the limit of 3. Its plan remains Plus.
- Pin switches Basic → Plus (2 / 10) → Basic (2 / 3). The original plan is restored. Its 3 saved requests remain visible.
- Automated checks cover returned/rejected capacity release, successful replacement requests, server-side limits, plan changes, customer permissions, tenant isolation, retained pictures/history and visit retention.
- Restarting the test container preserves Pin’s selected Plus plan.

![Staff overview with active capacity and plan selector](capacity-plan.jpg)
