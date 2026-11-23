#!/usr/bin/env bash
# 권리금(서울시 2023 실태조사) → Supabase. 조사 자료가 고정이라 주간 작업에는 넣지 않고 손으로 한 번 돌린다.
# 필요: data/out/area.csv(build.py). 좌표는 data/keymoney/seoul_2023_points.csv 캐시를 쓰므로 키 없이도 돈다.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/tmp
python -I -X utf8 pipeline/build_keymoney.py
cat > data/tmp/load_keymoney.sql <<'SQL'
set statement_timeout = 0;
begin;
create temp table s_km (gu text, name text, total int, deposit int, keymoney int, facility int) on commit drop;
\copy s_km from 'data/keymoney/seoul_2023_survey.csv' with (format csv, header true)
create temp table s_akm (code text, area_name text, name text, gu text, keymoney int, deposit int, facility int, dist int) on commit drop;
\copy s_akm from 'data/out/area_keymoney.csv' with (format csv, header true)
do $$ begin if (select count(*) from s_km) <> 145 then raise exception 'keymoney rows must be 145'; end if; end $$;
delete from area_keymoney; delete from keymoney;
insert into keymoney select name, gu, keymoney, deposit, facility from s_km;
insert into area_keymoney select code, name, dist from s_akm;
commit;
SQL
bash ./db.sh -q -f data/tmp/load_keymoney.sql
bash ./db.sh -tAc "select 'keymoney '||count(*)||' / area_keymoney '||(select count(*) from area_keymoney) from keymoney"
