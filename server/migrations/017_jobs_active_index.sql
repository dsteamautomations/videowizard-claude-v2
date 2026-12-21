-- Active jobs partial index covering every claimable and cap-checked status (SK, 21 Dec 2026; release 0.150.0, row 622),
-- replacing vw2_jobs_open (which covered only queued and running), plus run_id index for /runs/<code>/approvals/news.
-- Plain CREATE INDEX (db.migrate() runs inside a transaction).
create index if not exists vw2_jobs_active
  on vw2_jobs (provider, created_at)
  include (status, lease_until)
  where status in ('queued', 'running', 'storage_pending', 'submitted');

drop index if exists vw2_jobs_open;

create index if not exists vw2_jobs_run
  on vw2_jobs (run_id, updated_at desc);
