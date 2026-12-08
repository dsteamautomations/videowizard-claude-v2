-- The approvals page on the server (SK, 8 Dec 2026; design/_work/approvals-page-on-server-requirement.md): each answer the operator gives on the
-- page of the visuals step is saved here at the click, one row per film and line (the last click wins), until "Send my answers" records them in one
-- call (app/approvals.py). A draft records nothing and makes nothing. A table of its own, not a part of the film's session: the session is one file
-- in storage saved under the film's lock, and a click must never wait for it. Before: the answers were drafts in the Claude artifact's own store.
create table if not exists vw2_page_drafts (
  run_id uuid not null references vw2_runs(id) on delete cascade,
  key text not null,
  item text not null default '',
  answer jsonb not null,
  user_id text not null,
  user_name text not null default '',
  at timestamptz not null default now(),
  primary key (run_id, key)
);
