-- 우리 동네 문화센터: 카카오 로그인 사용자의 '등록한 강좌'
-- Supabase(Rido 조직, chgodrjjalsrgyxuwjyq) SQL Editor 에서 한 번 실행한다.
create table if not exists public.culture_regs (
  user_id    uuid        not null default auth.uid() references auth.users(id) on delete cascade,
  k          text        not null,          -- 지점id|강좌id
  data       jsonb       not null,          -- 강좌 요약(이름·요일·기간·수강료·상세 링크)
  created_at timestamptz not null default now(),
  primary key (user_id, k)
);
alter table public.culture_regs enable row level security;

drop policy if exists "own rows select" on public.culture_regs;
drop policy if exists "own rows insert" on public.culture_regs;
drop policy if exists "own rows update" on public.culture_regs;
drop policy if exists "own rows delete" on public.culture_regs;
create policy "own rows select" on public.culture_regs for select to authenticated using (user_id = auth.uid());
create policy "own rows insert" on public.culture_regs for insert to authenticated with check (user_id = auth.uid());
create policy "own rows update" on public.culture_regs for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "own rows delete" on public.culture_regs for delete to authenticated using (user_id = auth.uid());
