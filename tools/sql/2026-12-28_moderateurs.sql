-- Modérateurs, messages avec l'auteur d'un terrain proposé, signalements et alertes.
-- À appliquer avant de mettre en ligne la page qui s'en sert, puis déployer tools/supabase/alertes.

-- 1. Rôles : owner = administrateur (nomme les modérateurs, voit les e-mails), sinon modérateur.
alter table public.admins add column owner boolean not null default false;
update public.admins set owner = true;

create or replace function public.auto_admin() returns trigger
language plpgsql security definer set search_path to 'public' as $$
begin
  if lower(new.email) in ('amenallahfathallah75@gmail.com','amenflash@hotmail.fr') then
    insert into public.admins(user_id, owner) values (new.id, true) on conflict (user_id) do update set owner = true;
  end if;
  return new;
end $$;

create function public.is_owner() returns boolean
language sql stable security definer set search_path to 'public' as $$
  select exists(select 1 from public.admins where user_id = auth.uid() and owner);
$$;

create function public.set_moderator(p_user uuid, p_on boolean) returns void
language plpgsql security definer set search_path to 'public' as $$
begin
  if not public.is_owner() then raise exception 'forbidden'; end if;
  if p_on then
    insert into public.admins(user_id) values (p_user) on conflict do nothing;
  else
    delete from public.admins where user_id = p_user and not owner;
  end if;
end $$;

-- Inscrits. Un modérateur ne reçoit ni les e-mails complets, ni les favoris, ni les identifiants.
create function public.admin_members() returns jsonb
language plpgsql stable security definer set search_path to '' as $$
declare own boolean;
begin
  select owner into own from public.admins where user_id = auth.uid();
  if not found then raise exception 'forbidden'; end if;
  return jsonb_build_object('full', own, 'members', coalesce((
    select jsonb_agg(jsonb_build_object(
      'id', case when own then u.id end,
      'name', p.display_name,
      'avatar', p.avatar_url,
      'email', case when own or u.email is null then u.email
        else left(split_part(u.email, '@', 1), case when length(split_part(u.email, '@', 1)) > 3 then 2 else 1 end) || '•••@' || split_part(u.email, '@', 2) end,
      'joined', u.created_at,
      'seen', greatest(u.last_sign_in_at, s.seen),
      'google', coalesce(u.raw_app_meta_data->'providers' ? 'google', false),
      'role', (select case when a.owner then 'owner' else 'mod' end from public.admins a where a.user_id = u.id),
      'favs', case when own then coalesce((select f.items from public.user_favorites f where f.user_id = u.id), '[]'::jsonb) else '[]'::jsonb end,
      'spots', (select count(*) from public.user_spots t where t.created_by = u.id)
    ) order by u.created_at desc)
    from auth.users u
    left join public.profiles p on p.id = u.id
    left join lateral (select max(updated_at) seen from auth.sessions x where x.user_id = u.id) s on true), '[]'::jsonb));
end $$;

-- 2. Messages au sujet d'un terrain proposé. Le compte de l'équipe n'est jamais enregistré.
create table public.spot_messages (
  id uuid primary key default gen_random_uuid(),
  spot_id bigint not null references public.user_spots(id) on delete cascade,
  from_admin boolean not null default false,
  sender_id uuid references auth.users(id) on delete cascade,
  body text not null check (char_length(btrim(body)) between 2 and 1000),
  created_at timestamptz not null default now(),
  read_at timestamptz,
  pushed_at timestamptz,
  check (from_admin = (sender_id is null))
);
create index spot_messages_spot_idx on public.spot_messages (spot_id, created_at);
create index spot_messages_sender_idx on public.spot_messages (sender_id);
alter table public.spot_messages enable row level security;

create function public.spot_message_can_reply(p_spot bigint) returns boolean
language sql stable security definer set search_path to 'public' as $$
  select exists (select 1 from user_spots s where s.id = p_spot and s.created_by = auth.uid())
     and exists (select 1 from spot_messages m where m.spot_id = p_spot and m.from_admin);
$$;
create function public.spot_messages_read(p_spot bigint, p_as_admin boolean) returns void
language sql security definer set search_path to 'public' as $$
  update spot_messages m set read_at = now()
  where m.spot_id = p_spot and m.read_at is null and m.from_admin = not p_as_admin
    and case when p_as_admin then is_admin()
        else exists (select 1 from user_spots s where s.id = p_spot and s.created_by = auth.uid()) end;
$$;
create policy "messages terrain: lecture" on public.spot_messages for select to authenticated
  using (is_admin() or exists (select 1 from user_spots s where s.id = spot_id and s.created_by = (select auth.uid())));
create policy "messages terrain: envoi" on public.spot_messages for insert to authenticated
  with check ((from_admin and is_admin()) or (not from_admin and sender_id = (select auth.uid()) and spot_message_can_reply(spot_id)));
-- Seuls ces champs peuvent être envoyés : ni date, ni état « lu » choisis par l'expéditeur.
revoke all on public.spot_messages from anon, authenticated;
grant select on public.spot_messages to authenticated;
grant insert (spot_id, from_admin, sender_id, body) on public.spot_messages to authenticated;
create trigger rl_spot_messages before insert on public.spot_messages
  for each row execute function public.rate_limit_user('sender_id', '20', '1 day');

-- 3. Signalements : un modérateur les classe une fois traités.
create policy "signalements: classer" on public.reports for delete to public using (is_admin());

-- 4. Prénoms : lisibles seulement pour les personnes visibles dans l'appli (sessions, chat) et par la modération.
drop policy "profils: lecture publique" on public.profiles;
create policy "profils: lecture des personnes visibles" on public.profiles for select to public using (
  id = auth.uid() or is_admin()
  or exists (select 1 from sessions s where s.user_id = profiles.id)
  or exists (select 1 from session_participants sp where sp.user_id = profiles.id)
  or exists (select 1 from chat_messages m where m.user_id = profiles.id and not m.hidden));

-- 5. Notifications : user_id = messages reçus par cet auteur, admin_uid = alertes de modération.
alter table public.push_subs
  add column user_id uuid references auth.users(id) on delete set null,
  add column admin_uid uuid references auth.users(id) on delete set null;

create or replace function public.push_admin(p_endpoint text, p_p256dh text, p_auth text, p_on boolean) returns void
language plpgsql security definer set search_path to 'public' as $$
begin
  if not public.is_admin() then raise exception 'forbidden'; end if;
  if p_endpoint !~ '^https://' or length(p_endpoint) > 1000 or length(p_p256dh) > 200 or length(p_auth) > 100 then raise exception 'invalid'; end if;
  insert into push_subs(endpoint, p256dh, auth, admin, admin_uid) values (p_endpoint, p_p256dh, p_auth, p_on, case when p_on then auth.uid() end)
  on conflict (endpoint) do update set p256dh = excluded.p256dh, auth = excluded.auth, admin = excluded.admin, admin_uid = excluded.admin_uid, updated_at = now();
  delete from push_subs where endpoint = p_endpoint and user_id is null and not admin and follows = '[]'::jsonb;
end $$;
create function public.push_link(p_endpoint text, p_p256dh text, p_auth text, p_on boolean) returns void
language plpgsql security definer set search_path to 'public' as $$
begin
  if auth.uid() is null then raise exception 'not authenticated'; end if;
  if p_on then
    if p_endpoint !~ '^https://' or length(p_endpoint) > 1000 or length(p_p256dh) > 200 or length(p_auth) > 100 then raise exception 'invalid'; end if;
    insert into push_subs(endpoint, p256dh, auth, user_id) values (p_endpoint, p_p256dh, p_auth, auth.uid())
    on conflict (endpoint) do update set p256dh = excluded.p256dh, auth = excluded.auth, user_id = excluded.user_id, updated_at = now();
  else
    update push_subs set user_id = null, updated_at = now() where endpoint = p_endpoint and user_id = auth.uid();
    delete from push_subs where endpoint = p_endpoint and user_id is null and not admin and follows = '[]'::jsonb;
  end if;
end $$;
create or replace function public.push_delete(p_endpoint text) returns void
language sql security definer set search_path to 'public' as $$
  update push_subs set follows = '[]'::jsonb, updated_at = now() where endpoint = p_endpoint and (admin or user_id is not null);
  delete from push_subs where endpoint = p_endpoint and not admin and user_id is null;
$$;

-- 6. Déclencheur commun : prévient la fonction « alertes ». Un échec ne bloque jamais l'envoi du joueur.
insert into public.app_secrets(k, v) values ('cron', encode(extensions.gen_random_bytes(32), 'hex')) on conflict (k) do nothing;
create or replace function public.notify_admin_new() returns trigger
language plpgsql security definer set search_path to 'public', 'extensions' as $$
begin
  if coalesce(to_jsonb(new)->>'status', 'pending') <> 'pending' then return new; end if;
  perform net.http_post(
    url := 'https://zpqtlegvjewhuuceiyfk.supabase.co/functions/v1/alertes',
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-cron', (select v from public.app_secrets where k = 'cron')),
    body := jsonb_build_object('table', tg_table_name, 'id', new.id));
  return new;
exception when others then return new;
end $$;
create trigger notify_admin_ins after insert on public.spot_messages for each row execute function public.notify_admin_new();
create trigger notify_admin_ins after insert on public.reports for each row execute function public.notify_admin_new();

-- 7. Droits d'appel.
revoke execute on function public.set_moderator(uuid, boolean), public.admin_members(), public.spot_message_can_reply(bigint),
  public.spot_messages_read(bigint, boolean), public.push_link(text, text, text, boolean), public.is_owner() from public, anon;
grant execute on function public.set_moderator(uuid, boolean), public.admin_members(), public.spot_message_can_reply(bigint),
  public.spot_messages_read(bigint, boolean), public.push_link(text, text, text, boolean), public.is_owner() to authenticated;
