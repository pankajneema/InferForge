create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  avatar_url text,
  created_at timestamptz default now()
);

create table if not exists public.projects (
  id uuid default gen_random_uuid() primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  description text,
  status text default 'active',
  created_at timestamptz default now()
);

create table if not exists public.data_sources (
  id uuid default gen_random_uuid() primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  project_id uuid references public.projects(id) on delete cascade,
  name text not null,
  source_type text not null,
  config_encrypted jsonb default '{}'::jsonb,
  test_status text default 'untested',
  last_tested_at timestamptz,
  created_at timestamptz default now()
);

create table if not exists public.models (
  id uuid default gen_random_uuid() primary key,
  project_id uuid not null references public.projects(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  data_source_id uuid references public.data_sources(id) on delete set null,
  name text not null,
  description text,
  learning_type text not null,
  algorithm text not null,
  status text default 'pending',
  metrics jsonb default '{}'::jsonb,
  config jsonb default '{}'::jsonb,
  quality_gate jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists public.training_runs (
  id uuid default gen_random_uuid() primary key,
  model_id uuid not null references public.models(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  status text default 'queued',
  trigger_type text default 'manual',
  config jsonb default '{}'::jsonb,
  metrics jsonb default '{}'::jsonb,
  logs text,
  progress integer default 0,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz default now()
);

create table if not exists public.flows (
  id uuid default gen_random_uuid() primary key,
  project_id uuid not null references public.projects(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  canvas_json jsonb default '{}'::jsonb,
  schedule_config jsonb default '{}'::jsonb,
  status text default 'draft',
  last_run_at timestamptz,
  next_run_at timestamptz,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists public.flow_runs (
  id uuid default gen_random_uuid() primary key,
  flow_id uuid not null references public.flows(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  status text default 'running',
  trigger_type text default 'manual',
  node_states jsonb default '{}'::jsonb,
  started_at timestamptz default now(),
  completed_at timestamptz
);

create table if not exists public.deployments (
  id uuid default gen_random_uuid() primary key,
  model_id uuid not null references public.models(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  deployment_type text not null,
  endpoint_url text,
  api_key text default gen_random_uuid()::text,
  config jsonb default '{}'::jsonb,
  status text default 'active',
  request_count integer default 0,
  created_at timestamptz default now()
);

create table if not exists public.drift_reports (
  id uuid default gen_random_uuid() primary key,
  deployment_id uuid not null references public.deployments(id) on delete cascade,
  drift_score double precision,
  report_data jsonb default '{}'::jsonb,
  threshold_breached boolean default false,
  detected_at timestamptz default now()
);

create table if not exists public.notifications (
  id uuid default gen_random_uuid() primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  message text,
  type text default 'info',
  read boolean default false,
  created_at timestamptz default now()
);

create table if not exists public.audit_logs (
  id uuid default gen_random_uuid() primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  action text not null,
  resource_type text,
  resource_id uuid,
  detail jsonb default '{}'::jsonb,
  timestamp timestamptz default now()
);

create table if not exists public.team_members (
  id uuid default gen_random_uuid() primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  email text not null,
  role text not null default 'Viewer',
  status text not null default 'pending',
  created_at timestamptz default now(),
  unique (user_id, email)
);

create table if not exists public.notification_settings (
  user_id uuid primary key references auth.users(id) on delete cascade,
  destinations jsonb default '{}'::jsonb,
  matrix jsonb default '{}'::jsonb,
  updated_at timestamptz default now()
);

create or replace function public.set_updated_at()
returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

drop trigger if exists set_models_updated_at on public.models;
create trigger set_models_updated_at
before update on public.models
for each row execute procedure public.set_updated_at();

drop trigger if exists set_flows_updated_at on public.flows;
create trigger set_flows_updated_at
before update on public.flows
for each row execute procedure public.set_updated_at();

alter table public.profiles enable row level security;
alter table public.projects enable row level security;
alter table public.models enable row level security;
alter table public.data_sources enable row level security;
alter table public.training_runs enable row level security;
alter table public.flows enable row level security;
alter table public.flow_runs enable row level security;
alter table public.deployments enable row level security;
alter table public.drift_reports enable row level security;
alter table public.notifications enable row level security;
alter table public.audit_logs enable row level security;
alter table public.team_members enable row level security;
alter table public.notification_settings enable row level security;

drop policy if exists "Users manage own profile" on public.profiles;
create policy "Users manage own profile"
on public.profiles for all
using (auth.uid() = id)
with check (auth.uid() = id);

drop policy if exists "Users manage own projects" on public.projects;
create policy "Users manage own projects"
on public.projects for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own models" on public.models;
create policy "Users manage own models"
on public.models for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own data sources" on public.data_sources;
create policy "Users manage own data sources"
on public.data_sources for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own training runs" on public.training_runs;
create policy "Users manage own training runs"
on public.training_runs for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own flows" on public.flows;
create policy "Users manage own flows"
on public.flows for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own flow runs" on public.flow_runs;
create policy "Users manage own flow runs"
on public.flow_runs for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own deployments" on public.deployments;
create policy "Users manage own deployments"
on public.deployments for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own drift reports" on public.drift_reports;
create policy "Users manage own drift reports"
on public.drift_reports for select
using (
  exists (
    select 1
    from public.deployments d
    where d.id = deployment_id and d.user_id = auth.uid()
  )
);

drop policy if exists "Users manage own notifications" on public.notifications;
create policy "Users manage own notifications"
on public.notifications for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own audit logs" on public.audit_logs;
create policy "Users manage own audit logs"
on public.audit_logs for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own team members" on public.team_members;
create policy "Users manage own team members"
on public.team_members for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "Users manage own notification settings" on public.notification_settings;
create policy "Users manage own notification settings"
on public.notification_settings for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, full_name, avatar_url)
  values (
    new.id,
    coalesce(new.raw_user_meta_data->>'full_name', split_part(new.email, '@', 1)),
    new.raw_user_meta_data->>'avatar_url'
  )
  on conflict (id) do nothing;
  return new;
end;
$$ language plpgsql security definer;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute procedure public.handle_new_user();

insert into storage.buckets (id, name, public)
values ('model-files', 'model-files', false)
on conflict (id) do nothing;

insert into storage.buckets (id, name, public)
values ('datasets', 'datasets', false)
on conflict (id) do nothing;
