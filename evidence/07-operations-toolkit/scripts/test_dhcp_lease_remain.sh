#!/usr/bin/env bash
# Synthetic data only. The clock is rounded down to the current minute.
set -euo pipefail
cd "$(dirname "$0")"
tool=./dhcp_lease_remain.sh
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
now=$(( $(date +%s) / 60 * 60 ))
kst_at() { TZ=KST-9 date -d "@$((now+$1))" '+%Y-%m-%d %H:%M'; }
lease() {
  printf 'lease 192.0.2.%s {\n starts epoch %s;\n ends epoch %s;\n binding state %s;\n client-hostname "Demo-%s";\n}\n' "$1" "$((now+$2))" "$((now+$3))" "$4" "$1" >>"$tmp"
}
lease 1 -300 3300 active
lease 2 -1200 2400 active
lease 3 -1200 9600 active
lease 4 -2400 1200 active
lease 5 -600 600 active
lease 5 -600 600 free
lease 6 -3600 -60 active
printf 'lease 192.0.2.7 {\n ends never;\n binding state active;\n}\n' >>"$tmp"
printf 'lease 192.0.2.8 {\n starts %s;\n ends %s;\n binding state active;\n}\n' "$(date -u -d "@$((now-300))" '+%w %Y/%m/%d %T')" "$(date -u -d "@$((now+7200))" '+%w %Y/%m/%d %T')" >>"$tmp"
args=(-f "$tmp" -c "$(kst_at -600)" -t "$(kst_at 1800)")
out=$(bash "$tool" "${args[@]}")
echo "$out"
for pair in 1:DONE 2:AUTO 3:FORCE 4:PAST 8:DONE; do
  awk -v ip="192.0.2.${pair%:*}" -v expected="${pair#*:}" '$1==ip && $NF==expected {ok=1} END{exit !ok}' <<<"$out"
done
[[ "$out" != *192.0.2.5* && "$out" != *192.0.2.6* && "$out" == *unlimited* ]]
[[ "$(bash "$tool" -f "$tmp" -i 192.0.2.8)" == *"$(kst_at 7200)"* ]]
[[ "$(bash "$tool" -f "$tmp" -i 192.0.2.2 -c "$(kst_at 900)" -t "$(kst_at 2400)")" == *AUTO* ]]
if bash "$tool" -f "$tmp" -t "$(kst_at 300)" 2>/dev/null; then exit 1; fi
if bash "$tool" -f "$tmp" -c "$(kst_at 900)" -t "$(kst_at 300)" 2>/dev/null; then exit 1; fi
[[ "$(bash "$tool" -f "$tmp" -n demo-2)" == *Demo-2* ]]
echo 'PASS'
