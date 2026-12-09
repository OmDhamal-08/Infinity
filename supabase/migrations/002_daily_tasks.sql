-- Infinity daily recurring tasks migration for optional Supabase PostgreSQL sync.
-- Run this in your Supabase project's SQL Editor after 001_initial_rls.sql.

alter table public.tasks
  add column if not exists recurrence text not null default 'none'
    check (recurrence in ('none', 'daily')),
  add column if not exists recurrence_date text;
