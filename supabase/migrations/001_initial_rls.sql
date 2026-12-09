-- Infinity Phase 4 optional cloud sync schema for Supabase PostgreSQL.
-- Run this in your Supabase project's SQL Editor before enabling sync in Settings.

create table if not exists public.tasks (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  description text not null default '',
  status text not null check (status in ('todo', 'in_progress', 'done')),
  priority text not null check (priority in ('low', 'medium', 'high', 'urgent')),
  category text not null default 'other',
  due_at timestamptz,
  estimated_minutes integer,
  completed_at timestamptz,
  created_at timestamptz not null,
  updated_at timestamptz not null,
  deleted_at timestamptz,
  sync_version integer not null default 1
);

create index if not exists idx_tasks_user_updated
  on public.tasks (user_id, updated_at);

alter table public.tasks enable row level security;

drop policy if exists "Users manage their own tasks" on public.tasks;
create policy "Users manage their own tasks"
  on public.tasks
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);
