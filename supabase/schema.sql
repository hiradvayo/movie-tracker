-- Movie Tracker: cloud accounts.
-- Paste this whole file into Supabase > SQL Editor > New query > Run. It is safe to run twice.
--
-- Accounts (email + password) are handled by Supabase itself. This file only creates
-- the table that holds each person's movies, and the rules that keep everybody's
-- movies private: a signed-in person can read and change ONLY rows with their own
-- user id. Without these rules the table would be open to anyone who has the
-- project's public key, so do not skip the "enable row level security" line.

create table if not exists public.movies (
  user_id    uuid        not null references auth.users (id) on delete cascade,
  title_key  text        not null,                 -- the title, lower-cased and trimmed
  movie      jsonb       not null,                 -- the movie exactly as the app stores it
  updated_at timestamptz not null default now(),
  primary key (user_id, title_key)
);

alter table public.movies enable row level security;

drop policy if exists "movies: read own"   on public.movies;
drop policy if exists "movies: insert own" on public.movies;
drop policy if exists "movies: update own" on public.movies;
drop policy if exists "movies: delete own" on public.movies;

create policy "movies: read own"   on public.movies for select to authenticated using (auth.uid() = user_id);
create policy "movies: insert own" on public.movies for insert to authenticated with check (auth.uid() = user_id);
create policy "movies: update own" on public.movies for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "movies: delete own" on public.movies for delete to authenticated using (auth.uid() = user_id);

-- Anonymous visitors (people who are not signed in) get nothing at all.
revoke all on public.movies from anon;
grant select, insert, update, delete on public.movies to authenticated;
