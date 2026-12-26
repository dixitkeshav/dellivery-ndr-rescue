# Free database cutover

The database provisioned December 23 is expected to expire around January 22. Confirm the actual expiry in Render. Do a dry run by January 10 and arrange a target with coverage through January 31 before January 15. The free service may sleep. The ten-minute first reminder reduces the risk of a missed first reminder, but neither a second timer nor continuous operation is guaranteed.

## Operator runbook

1. Reserve a maintenance window. Quiesce requests and the worker. Keep the original database intact. Use a private shell with the existing DATA_KEY and source DATABASE_URL supplied by the operator. Never put either in Git, chat, logs, or command arguments. For SQLite use DB instead of DATABASE_URL and the existing companion key as DATA_KEY.
2. Run `python migrate.py export /private/path/desk.rescue` with a new path on encrypted storage. This creates a protected snapshot of records, lookup index, job times, settings and suppression entries. Keep the separate encryption key available. Run `python migrate.py verify /private/path/desk.rescue` and retain the counts.
3. In another shell set the same DATA_KEY and a new empty destination DATABASE_URL. Run `python migrate.py restore /private/path/desk.rescue`. Compare counts. The tool rejects a populated target. Use the same credentials and source app version for the cutover.
4. Update the web service database binding and the Blueprint source together. Verify /health, a prior chat, an opt-out and a pending job before reopening traffic. Run the evaluator checks with a disposable tenant. Do not run two writers against the same TMS tenant. Roll back to the original binding before accepting new writes if verification fails.

SQLite round-trip, nonempty-target refusal and wrong-key rejection are automated. No migration of the live Render database has been performed. An export contains encrypted personal information and must stay private.
