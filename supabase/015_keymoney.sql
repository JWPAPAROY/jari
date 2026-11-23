-- 서울시 2023 상가임대차 실태조사: 145개 상권 핵심 거리 1층 점포당 평균(만 원)
-- 원자료: 서울시 민생경제안심센터 '2023년 서울시 상가임대차 실태조사 결과 용역 최종보고서' p27~28
create table if not exists keymoney (
  name     text primary key,   -- 조사 상권 이름(보고서 표기)
  gu       text not null,
  keymoney int  not null,      -- 권리금
  deposit  int  not null,      -- 보증금
  facility int  not null       -- 시설투자비
);
-- 서울시 상권(jari) → 연결된 조사 상권 (pipeline/build_keymoney.py)
create table if not exists area_keymoney (code text primary key, name text not null references keymoney(name), dist int);
alter table keymoney enable row level security;
alter table area_keymoney enable row level security;
do $$ begin
  create policy "public read" on keymoney for select to anon, authenticated using (true);
  create policy "public read" on area_keymoney for select to anon, authenticated using (true);
exception when duplicate_object then null; end $$;
