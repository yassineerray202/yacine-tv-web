create table if not exists public.categories (
  id text primary key,
  name text not null,
  icon_url text,
  updated_at timestamptz not null default now()
);
create table if not exists public.channels (
  id text primary key,
  category_id text references public.categories(id) on delete set null,
  name text not null,
  logo_url text,
  status text not null default 'unknown' check (status in ('online','offline','unknown')),
  updated_at timestamptz not null default now()
);
create table if not exists public.user_channel_preferences (
  user_id uuid not null references auth.users(id) on delete cascade,
  channel_id text not null references public.channels(id) on delete cascade,
  is_favorite boolean not null default false,
  last_watched_at timestamptz,
  primary key (user_id, channel_id)
);
alter table public.categories enable row level security;
alter table public.channels enable row level security;
alter table public.user_channel_preferences enable row level security;
create policy "Public can read categories" on public.categories for select using (true);
create policy "Public can read channels" on public.channels for select using (true);
create policy "Users manage own preferences" on public.user_channel_preferences
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
