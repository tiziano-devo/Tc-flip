-- SunFlip v5.2 — Supabase Postgres Schema & Row-Level Security (RLS)
-- Run this once in your Supabase SQL Editor (https://supabase.com/dashboard -> SQL Editor).

-- 1. User Profiles & Subscription Entitlements
create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email text,
  plan text not null default 'free' check (plan in ('free', 'pro')),
  stripe_customer_id text,
  stripe_subscription_id text,
  metro text not null default 'twincities',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

-- Users can read their own profile
drop policy if exists "Users read own profile" on public.profiles;
create policy "Users read own profile"
  on public.profiles for select
  using (auth.uid() = id);

-- Users can update their own metro preference ONLY (never their own plan or stripe IDs)
drop policy if exists "Users update own metro" on public.profiles;
create policy "Users update own metro"
  on public.profiles for update
  using (auth.uid() = id)
  with check (
    auth.uid() = id
    and plan = (select p.plan from public.profiles p where p.id = auth.uid())
    and coalesce(stripe_customer_id, '') = coalesce((select p.stripe_customer_id from public.profiles p where p.id = auth.uid()), '')
    and coalesce(stripe_subscription_id, '') = coalesce((select p.stripe_subscription_id from public.profiles p where p.id = auth.uid()), '')
  );

-- Auto-create a free profile row whenever a new user signs up
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, plan)
  values (new.id, new.email, 'free')
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- 2. Per-User Cloud Sync State (Watchlist, Realized P&L, Mileage/Supplies, BOLOs, Goal)
create table if not exists public.user_state (
  user_id uuid primary key references auth.users (id) on delete cascade,
  deals jsonb not null default '[]'::jsonb,
  expenses jsonb not null default '[]'::jsonb,
  bolos jsonb not null default '[]'::jsonb,
  monthly_goal integer not null default 5000,
  float_cap integer not null default 2000,
  alert_ntfy_topic text,
  alert_enabled boolean not null default false,
  last_alerted_ids jsonb not null default '[]'::jsonb,
  updated_at timestamptz not null default now()
);

alter table public.user_state enable row level security;

drop policy if exists "Users manage own state" on public.user_state;
create policy "Users manage own state"
  on public.user_state for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

-- 3. Gated Live Pro Auction Feeds (Readable ONLY by active Pro subscribers!)
-- GitHub Actions pushes the full live deals_pro payload here via SUPABASE_SERVICE_ROLE_KEY.
create table if not exists public.feeds (
  id text primary key,
  payload jsonb not null,
  updated_at timestamptz not null default now()
);

alter table public.feeds enable row level security;

drop policy if exists "Pro users read live feeds" on public.feeds;
create policy "Pro users read live feeds"
  on public.feeds for select
  using (
    exists (
      select 1 from public.profiles p
      where p.id = auth.uid() and p.plan = 'pro'
    )
  );

-- 4. Public Waitlist / City Requests (Insert-only from client; readable only by owner in dashboard)
create table if not exists public.waitlist_requests (
  id bigint generated always as identity primary key,
  city text,
  email text,
  metro text,
  created_at timestamptz not null default now()
);

alter table public.waitlist_requests enable row level security;

drop policy if exists "Anyone can submit waitlist request" on public.waitlist_requests;
create policy "Anyone can submit waitlist request"
  on public.waitlist_requests for insert
  with check (
    coalesce(nullif(trim(city), ''), nullif(trim(email), '')) is not null
  );

-- 5. Explicit Table Privileges (required on newer Supabase projects with sb_publishable_/sb_secret_ keys)
grant usage on schema public to anon, authenticated, service_role;
grant select, insert, update on public.profiles to authenticated, service_role;
grant select, insert, update, delete on public.user_state to authenticated, service_role;
grant select on public.feeds to authenticated;
grant select, insert, update, delete on public.feeds to service_role;
grant insert on public.waitlist_requests to anon, authenticated;
grant select, insert, update, delete on public.waitlist_requests to service_role;
