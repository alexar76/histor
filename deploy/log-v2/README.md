# HISTOR log v2

The successor runs beside the original log on `histor-new` as Compose project
`histor-log-v2`. Its checkpoint origin is `logs.modelmarket.dev/log/v2`.
The public nginx host serves that origin's checkpoint and tiles from the
successor's loopback port 9491.

When a release includes changes to the Research & Adoption page, run the
[static site step](../../docs/research/README.md) on histor-new from the
same revision after the service health check.

- The Compose files and operator credentials live under `/opt/histor-log-v2`.
  PostgreSQL and the issuer files live under `/srv/histor-log-v2`. The
  application refuses to sign without the `histor_log_v2` physical WAL slot and
  its configured independent head witness.
- The standby and the root-only key copies live under
  `/srv/histor-log-v2-standby` on `108.165.236.84`. PostgreSQL reaches the
  primary over the reverse SSH tunnel, with a pinned host key and a dedicated
  account restricted to remote forwarding on port 16432. The standby uses the
  same pinned PostgreSQL image as the primary, a local Unix socket and a
  separate physical seed verified with `pg_verifybackup`.
- The private head witness is on `admin-vps` in
  `/srv/histor-log-v2-guard`. Its HTTPS listener accepts only the primary's IP.
  Its verifier key is pinned in the successor. This witness records the
  successor's proposed tree roots before the issuer signs.
- The application image is the approved HISTOR build at `e4d7fb83` with
  `histor/cosign_cli.py` from this change copied into `/app/histor/`. The
  bootstrap uses one real ModelMarket `tools/list` observation. Automatic
  crawls are disabled during the Witness Network onboarding.
- Install the successor-specific witness service and timer on the primary.
  Keep the timer disabled and `/opt/histor-log-v2/witnesses.json` absent until
  the successor is listed. After listing, use the same service for scheduled
  and manual pushes. Its SQLite request ledger under
  `/srv/histor-log-v2/witness-push` enforces 96 POST attempts per target
  endpoint per rolling 24 hours, including retries, across process restarts.
  The timer runs every 30 minutes. A 409 can trigger one retry and a 429 pauses
  the endpoint according to the retry policy.
- Listed on 2026-12-18 (Witness Network commit `37c08434d`, qpd 96). The
  witness list was written and the timer enabled on 2026-12-19; record in
  `artifacts/histor-log-v2-witness-push-2026-12-19/`.
