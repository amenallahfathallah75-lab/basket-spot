-- Équipes et niveaux indiqués par le club : « NM3 », « PRF », « DM2 »… pour les seniors, « U15F-R » pour les jeunes.
-- À appliquer avant de mettre en ligne la page qui envoie ce champ. Les codes sont ceux de LEVELS (index.html).

create or replace function public.club_teams_ok(t text[]) returns boolean
language sql immutable set search_path to '' as $$
  select t is null or (cardinality(t) between 1 and 40 and not exists (
    select 1 from unnest(t) as x
    where x is null or x !~ '^(BE|E2|LFB|LF2|N[MF][123]|P[NR][MF]|R[MF][123]?|D[MF][1234]?|U(11|13|15|18|21)[MFX]-[NRD])$'))
$$;

alter table public.club_details
  add column teams text[] constraint club_details_teams_ok check (public.club_teams_ok(teams));

-- Mêmes fonctions que le 2026-12-24, avec le champ « teams » en plus.
create or replace function public.clean_club_proposal(p jsonb) returns jsonb
language plpgsql immutable set search_path to '' as $$
declare r jsonb := '{}'; f record; v text; t text[]; la float8; lo float8;
begin
  if p is null or jsonb_typeof(p) <> 'object' then return null; end if;
  for f in select * from (values ('contact_email',110),('contact_phone',25),('website',200),('instagram',200),
      ('gym_name',120),('gym_address',200),('gym_postcode',10),('gym_city',80)) as t(k, n) loop
    v := nullif(btrim(p ->> f.k), '');
    if v is not null then r := r || jsonb_build_object(f.k, left(v, f.n)); end if;
  end loop;
  if r ? 'contact_email' and (r ->> 'contact_email') !~ '^[^\s@]+@[^\s@]+\.[^\s@]+$' then
    raise exception 'Adresse email invalide.';
  end if;
  v := p ->> 'logo';
  if v is not null then
    if length(v) >= 120000 or v !~ '^data:image/(webp|jpeg|png);base64,[A-Za-z0-9+/]+=*$' then
      raise exception 'Logo illisible ou trop lourd.';
    end if;
    r := r || jsonb_build_object('logo', v);
  end if;
  if jsonb_typeof(p -> 'teams') = 'array' and jsonb_array_length(p -> 'teams') > 0 then
    t := array(select jsonb_array_elements_text(p -> 'teams'));
    if not public.club_teams_ok(t) then raise exception 'Équipes invalides.'; end if;
    r := r || jsonb_build_object('teams', to_jsonb(t));
  end if;
  if jsonb_typeof(p -> 'gym_lat') = 'number' and jsonb_typeof(p -> 'gym_lon') = 'number' and r ? 'gym_name' then
    la := (p ->> 'gym_lat')::float8; lo := (p ->> 'gym_lon')::float8;
    if la not between -90 and 90 or lo not between -180 and 180 then raise exception 'Position invalide.'; end if;
    r := r || jsonb_build_object('gym_lat', la, 'gym_lon', lo);
  else
    r := r - array['gym_name','gym_address','gym_postcode','gym_city'];
  end if;
  return nullif(r, '{}'::jsonb);
end $$;

create or replace function public.club_claim_decide() returns trigger
language plpgsql security definer set search_path to 'public' as $$
declare p jsonb := old.proposal;
begin
  if new.status = old.status or new.status = 'pending' then return new; end if;
  if new.status = 'approved' and p is not null then
    perform set_config('bs.claimant', new.user_id::text, true);
    insert into club_details as d (club_id, logo, contact_email, contact_phone, website, instagram, teams,
        gym_name, gym_address, gym_postcode, gym_city, gym_lat, gym_lon)
      values (new.club_id, p->>'logo', p->>'contact_email', p->>'contact_phone', p->>'website', p->>'instagram',
        case when p ? 'teams' then array(select jsonb_array_elements_text(p->'teams')) end,
        p->>'gym_name', p->>'gym_address', p->>'gym_postcode', p->>'gym_city', (p->>'gym_lat')::float8, (p->>'gym_lon')::float8)
    on conflict (club_id) do update set
      logo = coalesce(d.logo, excluded.logo),
      contact_email = coalesce(d.contact_email, excluded.contact_email),
      contact_phone = coalesce(d.contact_phone, excluded.contact_phone),
      website = coalesce(d.website, excluded.website),
      instagram = coalesce(d.instagram, excluded.instagram),
      teams = coalesce(d.teams, excluded.teams),
      gym_name = case when d.gym_lat is null then excluded.gym_name else d.gym_name end,
      gym_address = case when d.gym_lat is null then excluded.gym_address else d.gym_address end,
      gym_postcode = case when d.gym_lat is null then excluded.gym_postcode else d.gym_postcode end,
      gym_city = case when d.gym_lat is null then excluded.gym_city else d.gym_city end,
      gym_lat = coalesce(d.gym_lat, excluded.gym_lat),
      gym_lon = coalesce(d.gym_lon, excluded.gym_lon);
    perform set_config('bs.claimant', '', true);
  end if;
  new.proposal := null;
  return new;
end $$;
