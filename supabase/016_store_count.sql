-- 점포당 매출(가게 손익 계산): 서울시 상권분석 점포-상권(VwsmTrdarStorQq)의 유사업종 점포 수(프랜차이즈 포함)
alter table area_sales add column if not exists stor double precision;

-- 상권 × 업종의 점포당 월 매출(최근 4개 분기, 점포 수가 있는 분기만): 매출 합 ÷ 점포 수 합 ÷ 3(분기→월)
-- 서울 같은 업종 전체와 비교하고, 점포가 분기 평균 3곳 이상인 상권 중 몇 번째인지 함께 준다.
create or replace function shop_sales(p_code text, p_svc text) returns json language sql stable security definer set search_path = public as $$
  with qs as (select distinct q from area_sales where stor > 0 order by q desc limit 4),
  per as (
    select code, sum(amt) amt, sum(stor) stor, count(*) nq
    from area_sales where svc = p_svc and stor > 0 and q in (select q from qs) group by code
  ),
  ok as (select code, amt / stor / 3 pm from per where stor >= 3 * nq)
  select json_build_object(
    'q_from', (select min(q) from qs), 'q_to', (select max(q) from qs),
    'per_month', (select amt / stor / 3 from per where code = p_code),
    'stor', (select stor / nq from per where code = p_code),
    'nq', (select nq from per where code = p_code),
    'seoul', (select sum(amt) / sum(stor) / 3 from per),
    'rank', (select count(*) + 1 from ok where pm > (select pm from ok where code = p_code)),
    'n', (select count(*) from ok),
    'ok', exists (select 1 from ok where code = p_code))
$$;
grant execute on function shop_sales(text, text) to anon, authenticated;
