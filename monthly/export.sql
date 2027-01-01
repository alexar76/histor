-- One issue's readings, read-only:  psql -At -v from=… -v until=… -v still=…  (histor-monthly.sh runs it and compresses the output).
-- The log it runs on must have read a server before :from, so that what was served at :from is in this log.
-- Servers read with HISTOR's own account are left out. The first log (December 2026 and earlier) has no such column: it had none.
select count(*) > 0 as has_access from information_schema.columns where table_name='observations' and column_name='access' \gset
\if :has_access
  \set open 'and not exists (select 1 from observations o where o.target_id=t.id and o.access is not null)'
\else
  \set open ''
\endif
\echo T
select t.id, case when t.endpoint like 'http%' then 'remote' else 'package' end, split_part(split_part(t.endpoint,'://',2),'/',1), t.endpoint from targets t where t.endpoint like 'http%' and t.first_pinned < :'from' and t.last_ok >= :'still' and t.delisted=0 :open;
\echo H
select split_part(split_part(endpoint,'://',2),'/',1), count(*) from targets where endpoint like 'http%' group by 1 having count(*)>1000;
\echo C
with f as (select distinct on (target_id) target_id, id from changes where observed_at >= :'from' and observed_at < :'until' order by target_id, id)
select c.target_id, c.from_toolset, c.observed_at, coalesce(c.from_package_version,'')||'>'||coalesce(c.to_package_version,''), coalesce(c.from_server_version,'')||'>'||coalesce(c.to_server_version,''), replace(c.summary, E'\n', ' ') from f join changes c on c.id=f.id;
\echo L
select distinct on (target_id) target_id, to_toolset from changes where observed_at >= :'from' and observed_at < :'until' order by target_id, id desc;
\echo A
