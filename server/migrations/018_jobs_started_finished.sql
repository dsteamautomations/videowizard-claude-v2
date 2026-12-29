-- 29 Dec 2026 (SK): when a job started and when it finished, so the wait in the queue can be told from the running time.
-- Before: only created_at and updated_at; updated_at is rewritten each time a worker renews its hold, so it is not a finish time.
-- Set by the database itself on every change of status, so each of the places that write a job's state is covered and no worker code changes.
-- started_at: the first time the job is being worked on (kept on a later claim). finished_at: when it reaches a state no worker picks up again
-- (ready, failed, retained, rejected, and submission_unknown, which waits for a person); cleared when it is queued or worked on again, so a recovered job gets its real finish.
alter table vw2_jobs add column if not exists started_at timestamptz, add column if not exists finished_at timestamptz;

create or replace function vw2_jobs_times() returns trigger language plpgsql as $$
begin
  if new.status in ('running', 'submitted') and new.started_at is null then
    new.started_at := now();
  end if;
  if new.status in ('queued', 'running', 'submitted', 'storage_pending') then
    new.finished_at := null;
  elsif new.finished_at is null then
    new.finished_at := now();
  end if;
  return new;
end $$;

drop trigger if exists vw2_jobs_times on vw2_jobs;
create trigger vw2_jobs_times before insert or update of status on vw2_jobs for each row execute function vw2_jobs_times();
