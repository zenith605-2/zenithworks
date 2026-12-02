-- 우리 동네 문화센터: "N명이 찜했어요" (로그인 없이, 기기별 임의 번호로 집계)
-- Supabase(Rido 조직, chgodrjjalsrgyxuwjyq) SQL Editor 에서 한 번 실행한다.
-- 표는 아무도 직접 못 읽고 못 쓴다(정책 없음). 아래 함수 두 개로만 올리고 합계를 읽는다.
create table if not exists public.culture_wishes (
  device_id  uuid        not null,          -- 브라우저가 만든 임의 번호 (개인정보 아님)
  k          text        not null,          -- 지점id|강좌id
  created_at timestamptz not null default now(),
  primary key (device_id, k)
);
alter table public.culture_wishes enable row level security;
revoke all on table public.culture_wishes from anon, authenticated;
create index if not exists culture_wishes_store on public.culture_wishes (split_part(k, '|', 1));

-- 찜 켜기/끄기. 한 기기당 300개까지, 키 길이 제한
create or replace function public.culture_wish_set(p_device uuid, p_k text, p_on boolean)
returns void language plpgsql security definer set search_path = public as $$
begin
  if p_k is null or length(p_k) > 80 or position('|' in p_k) = 0 then return; end if;
  if p_on then
    if (select count(*) from culture_wishes where device_id = p_device) >= 300 then return; end if;
    insert into culture_wishes(device_id, k) values (p_device, p_k) on conflict do nothing;
  else
    delete from culture_wishes where device_id = p_device and k = p_k;
  end if;
end $$;

-- 고른 지점들의 강좌별 찜 합계
create or replace function public.culture_wish_counts(p_stores text[])
returns table(k text, n bigint) language sql stable security definer set search_path = public as $$
  select k, count(*) from culture_wishes
  where split_part(k, '|', 1) = any(p_stores) and cardinality(p_stores) <= 60
  group by k
$$;

revoke all on function public.culture_wish_set(uuid, text, boolean) from public;
revoke all on function public.culture_wish_counts(text[]) from public;
grant execute on function public.culture_wish_set(uuid, text, boolean) to anon, authenticated;
grant execute on function public.culture_wish_counts(text[]) to anon, authenticated;
