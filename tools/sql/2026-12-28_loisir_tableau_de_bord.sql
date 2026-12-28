-- Section loisir des clubs, ouvertures par club et tableau de bord de l'administrateur.
-- À appliquer avant de mettre en ligne la page qui s'en sert. Peut être relancé sans risque.

-- 1. Section loisir, indiquée par le club sur sa fiche.
alter table public.club_details add column if not exists loisir boolean not null default false;
alter table public.club_details add column if not exists loisir_note text check (char_length(loisir_note) <= 150);

-- 2. Ouvertures par club : un total par jour, sans rien sur le visiteur.
create table if not exists public.club_views (
  day date not null, club_id text not null, views integer not null default 0, primary key (day, club_id));
alter table public.club_views enable row level security;
revoke all on public.club_views from anon, authenticated;

create or replace function public.track_club(p_club text) returns void
language sql security definer set search_path to 'public' as $$
  insert into public.club_views(day, club_id, views)
  select (now() at time zone 'Europe/Paris')::date, p_club, 1
  where p_club ~ '^[0-9A-Za-z_-]{3,60}$'
  on conflict (day, club_id) do update set views = public.club_views.views + 1;
$$;

-- 3. Nouvelles actions comptées.
create or replace function public.track_event(p_event text) returns void
language sql security definer set search_path to 'public' as $$
  insert into public.page_views(day, kind, views)
  select (now() at time zone 'Europe/Paris')::date, 'ev:' || p_event, 1
  where p_event in ('search','club_open','spot_open','fav_add','directions','results','share','contact',
                    'claim','club_edit','login','signup','checkin','session_create','session_join','spot_add','install','near_me','transport',
                    'tourn_list','tourn_open','tourn_link','tourn_add','youth_open','youth_search',
                    'club_suggest','gym_open','install_offer','install_help','shortcut','lang_en')
  on conflict (day, kind) do update set views = public.page_views.views + 1;
$$;

-- 4. Tableau de bord, réservé à l'administrateur.
create or replace function public.admin_dashboard(p_days integer) returns jsonb
language plpgsql stable security definer set search_path to 'public' as $$
declare d0 date := (now() at time zone 'Europe/Paris')::date; n int := greatest(1, least(coalesce(p_days, 30), 365));
begin
  if not public.is_owner() then raise exception 'forbidden'; end if;
  return jsonb_build_object(
    'cur', (select coalesce(jsonb_object_agg(kind, v), '{}') from (select kind, sum(views) v from page_views where day > d0 - n group by kind) a),
    'prev', (select coalesce(jsonb_object_agg(kind, v), '{}') from (select kind, sum(views) v from page_views where day > d0 - 2*n and day <= d0 - n group by kind) a),
    'daily', (select jsonb_agg(jsonb_build_array(g::date, coalesce(v, 0)) order by g) from generate_series(d0 - n + 1, d0, interval '1 day') g
              left join (select day, sum(views) v from page_views where kind in ('app', 'install') group by day) x on x.day = g::date),
    'top', (select coalesce(jsonb_agg(jsonb_build_array(club_id, v) order by v desc), '[]') from (select club_id, sum(views) v from club_views where day > d0 - n group by club_id order by v desc limit 10) t),
    'push', (select count(*) from push_subs),
    'accounts', (select count(*) from profiles));
end $$;
revoke all on function public.admin_dashboard(integer) from public, anon;
grant execute on function public.admin_dashboard(integer) to authenticated;
grant execute on function public.track_club(text) to anon, authenticated;
