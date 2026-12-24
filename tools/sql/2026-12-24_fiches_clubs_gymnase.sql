-- Fiches clubs : gymnase donné par le club, et infos jointes dès la demande de gestion.
-- Les infos jointes (proposal) restent privées ; elles sont publiées quand un administrateur valide.

alter table public.club_details
  add column gym_name text check (char_length(gym_name) <= 120),
  add column gym_address text check (char_length(gym_address) <= 200),
  add column gym_postcode text check (char_length(gym_postcode) <= 10),
  add column gym_city text check (char_length(gym_city) <= 80),
  add column gym_lat double precision check (gym_lat between -90 and 90),
  add column gym_lon double precision check (gym_lon between -180 and 180),
  add constraint club_details_gym_complet check (
    (gym_lat is null and gym_lon is null and gym_name is null)
    or (gym_lat is not null and gym_lon is not null and gym_name is not null)),
  -- Le logo est affiché tel quel : seule une vraie image encodée est acceptée.
  add constraint club_details_logo_image check (logo is null or logo ~ '^data:image/(webp|jpeg|png);base64,[A-Za-z0-9+/]+=*$');

alter table public.club_claims add column proposal jsonb;

-- Ne garde que les champs prévus, sous une forme que club_details acceptera à la validation.
create or replace function public.clean_club_proposal(p jsonb) returns jsonb
language plpgsql immutable set search_path to '' as $$
declare r jsonb := '{}'; f record; v text; la float8; lo float8;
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
  if jsonb_typeof(p -> 'gym_lat') = 'number' and jsonb_typeof(p -> 'gym_lon') = 'number' and r ? 'gym_name' then
    la := (p ->> 'gym_lat')::float8; lo := (p ->> 'gym_lon')::float8;
    if la not between -90 and 90 or lo not between -180 and 180 then raise exception 'Position invalide.'; end if;
    r := r || jsonb_build_object('gym_lat', la, 'gym_lon', lo);
  else
    r := r - array['gym_name','gym_address','gym_postcode','gym_city'];
  end if;
  return nullif(r, '{}'::jsonb);
end $$;

create or replace function public.club_claim_defaults() returns trigger
language plpgsql security definer set search_path to 'public' as $$
begin
  new.user_id := auth.uid();
  new.contact_email := auth.jwt() ->> 'email';
  new.status := 'pending';
  new.proposal := public.clean_club_proposal(new.proposal);
  return new;
end $$;

-- L'auteur d'une fiche publiée par validation est le club, pas l'administrateur.
create or replace function public.club_details_stamp() returns trigger
language plpgsql security definer set search_path to 'public' as $$
begin
  new.updated_by := coalesce(nullif(current_setting('bs.claimant', true), '')::uuid, auth.uid());
  new.updated_at := now();
  return new;
end $$;

-- Décision de l'administrateur : publie les infos jointes (sans écraser une fiche déjà remplie), puis les efface.
create or replace function public.club_claim_decide() returns trigger
language plpgsql security definer set search_path to 'public' as $$
declare p jsonb := old.proposal;
begin
  if new.status = old.status or new.status = 'pending' then return new; end if;
  if new.status = 'approved' and p is not null then
    perform set_config('bs.claimant', new.user_id::text, true);
    insert into club_details as d (club_id, logo, contact_email, contact_phone, website, instagram,
        gym_name, gym_address, gym_postcode, gym_city, gym_lat, gym_lon)
      values (new.club_id, p->>'logo', p->>'contact_email', p->>'contact_phone', p->>'website', p->>'instagram',
        p->>'gym_name', p->>'gym_address', p->>'gym_postcode', p->>'gym_city', (p->>'gym_lat')::float8, (p->>'gym_lon')::float8)
    on conflict (club_id) do update set
      logo = coalesce(d.logo, excluded.logo),
      contact_email = coalesce(d.contact_email, excluded.contact_email),
      contact_phone = coalesce(d.contact_phone, excluded.contact_phone),
      website = coalesce(d.website, excluded.website),
      instagram = coalesce(d.instagram, excluded.instagram),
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

create trigger club_claim_decide before update on public.club_claims
  for each row execute function public.club_claim_decide();

revoke execute on function public.clean_club_proposal(jsonb), public.club_claim_decide() from public, anon, authenticated;
