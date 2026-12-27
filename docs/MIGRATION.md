# January 31 evaluation continuity

Render confirmed the free PostgreSQL expiry at 07:38:43 UTC on January 22, 2027. The current database stays primary while reachable. There is no automatic migration. Neon receives no application records.

Only the named public Render service with demo, sandbox feed and evaluator enabled is eligible. After expiry, if the original database fails its startup connection check or the binding is absent, the app starts with an encrypted in-memory SQLite store. A running worker probes database connectivity after expiry. Repeated failures make health checks fail so Render can restart the process. The public URL and evaluator paths do not change. The UI warns about temporary storage and /health reports temporary=true. Private outreach, feed sync, admin access and voice are disabled. A replacement database uses its own binding and is excluded from this switch.

**Limits** — New demo and sandbox sessions work while the process is alive. History, reminders, suppression state and conversations from the suspended database are unavailable. Sleep, redeployment or restart can clear temporary sessions. No production traffic should use this mode. This is an availability strategy, not a guarantee of uptime or durable storage.

**December 27 rehearsal** — Forced the expiry condition and simulated PostgreSQL connection failure locally with no access to production records. Checked temporary health, a fresh demo visitor, 12 operator routes, mobile chat and a calendar download. Using a new disposable sandbox tenant, all five evaluator operations and the confirmed reattempt after an address correction passed independent shipment readback. Unit tests cover private-mode exclusions and retention of a healthy primary.

## Optional future database cutover

No data transfer is authorized. Do a dry run by January 10 and arrange a target with coverage through January 31 before January 15. The free service may sleep. The ten-minute first reminder reduces the risk of a missed first reminder, but neither a second timer nor continuous operation is guaranteed.

## Operator runbook

1. Reserve a maintenance window. Quiesce requests and the worker. Keep the original database intact. Use a private shell with the existing DATA_KEY and source DATABASE_URL supplied by the operator. Never put either in Git, chat, logs, or command arguments. For SQLite use DB instead of DATABASE_URL and the existing companion key as DATA_KEY.
2. Run `python migrate.py export /private/path/desk.rescue` with a new path on encrypted storage. This creates a protected snapshot of records, lookup index, job times, settings and suppression entries. Keep the separate encryption key available. Run `python migrate.py verify /private/path/desk.rescue` and retain the counts.
3. In another shell set the same DATA_KEY and a new empty destination DATABASE_URL. Run `python migrate.py restore /private/path/desk.rescue`. Compare counts. The tool rejects a populated target. Use the same credentials and source app version for the cutover.
4. Update the web service database binding and the Blueprint source together. Verify /health, a prior chat, an opt-out and a pending job before reopening traffic. Run the evaluator checks with a disposable tenant. Do not run two writers against the same TMS tenant. Roll back to the original binding before accepting new writes if verification fails.

SQLite round-trip, nonempty-target refusal and wrong-key rejection are automated. No migration of the live Render database has been performed. An export contains encrypted personal information and must stay private.

## Free fallback readiness

The public GitHub Actions workflow checks the existing worker at minutes 17 and 47 UTC. A sleeping service starts its normal persisted job scan on wake. The workflow only reads health and never receives credentials or customer data. GitHub may delay or skip checks. This is catch-up coverage, with no guaranteed delivery time. The ten-minute reminder and subsequent handoff remain in the application.

Use a direct TLS Neon URL and verify credits, storage, region and actual compute consumption before cutover. Keep autoscaling at the smallest available setting. A half-hour schedule with a five-minute idle tail alone could consume about 31 CU-hours per 31 days at 0.25 CU. Traffic, retries, reminders and long scans increase usage. The worker caches the next job deadline in the single writer process and reloads it on restart. On Neon the poller batches up to six pages and saves its cursor between half-hour cycles. Check the dashboard after a day and do not depend on unlimited free capacity.

NEON_DATABASE_URL is a staging secret only. The running service reads DATABASE_URL. Follow the offline procedure above before changing the live binding. No migration or deletion is triggered by adding a staging secret.
