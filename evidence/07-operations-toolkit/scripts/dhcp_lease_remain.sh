#!/usr/bin/env bash
# ISC DHCP active lease 잔여 시간 조회 (RHEL, gawk 불필요: awk + GNU date 사용)
# 사용법: dhcp_lease_remain.sh [-n 호스트명단어] [-i IP] [-f leases파일] [-c "YYYY-MM-DD HH:MM" -t "YYYY-MM-DD HH:MM"]
#   -n WORD  client-hostname에 WORD가 포함된 항목만 (대소문자 무시)
#   -i IP    특정 IP만
#   -f FILE  leases 파일 (기본 /var/lib/dhcpd/dhcpd.leases)
#   -t TIME  작업 시작 시각(KST). -c 와 함께 사용. 노드별 갱신 시점을 추정한다.
#   -c TIME  DHCP Option 6를 변경(dhcpd 재시작)한 시각(KST). 아직 변경 전이면 "변경 예정 시각"을
#            넣어 사전 시뮬레이션할 수 있다(변경 전에 T1이 오는 노드는 다음 T1로 계산).
#            판정(BY-DEADLINE): DONE =변경 이후 lease 갱신됨 → 신규 DNS 수신했을 가능성 높음
#                               AUTO =변경 전 lease. T1이 작업 시작 전 → 자연 갱신 예상
#                               FORCE=변경 전 lease. T1이 작업 시작 후 → 수동 확인 후보
#                               PAST =변경 전 lease인데 T1이 이미 지남 → 실제 갱신 여부 점검
#            ※ leases 파일 기반 예측일 뿐이다. 실제 DNS는 노드에서 resolvectl status 로 확인한다.
# 출력: IP / MAC / HOSTNAME / 만료시각(KST) / 잔여시간 (24h 이상은 "Nd HHh MMm")
# 참고: dhcpd.leases의 시각은 기본이 UTC이며 KST(+9h)로 변환한다. T1은 서버가 별도 지정하지
#       않으면 lease 시간의 50%다(systemd-networkd 기본).

# 공개용 버전. 모든 시각 입력은 KST(UTC+9), 원본 임대 기록은 UTC.
set -o pipefail
export LC_ALL=C
LEASES=/var/lib/dhcpd/dhcpd.leases; WORD=""; FIP=""; DL=""; CH=""
while getopts "n:i:f:t:c:h" o; do
  case $o in
    n) WORD="$OPTARG" ;; i) FIP="$OPTARG" ;; f) LEASES="$OPTARG" ;; t) DL="$OPTARG" ;; c) CH="$OPTARG" ;;
    h) sed -n '2,17p' "$0"; exit 0 ;;
    *) sed -n '2,18p' "$0"; exit 1 ;;
  esac
done
shift $((OPTIND-1))
if (( $# )) || [[ -n "$CH" && -z "$DL" ]]; then echo "Use -c and -t together" >&2; exit 1; fi
if [ -n "$DL" ] && [ -z "$CH" ]; then echo "ERROR: -t requires -c (Option 6 변경 시각, KST)" >&2; exit 1; fi
[ -r "$LEASES" ] || { echo "ERROR: cannot read $LEASES" >&2; exit 1; }

OUT=$(mktemp) || exit 1
trap 'rm -f "$OUT"' EXIT
NOW=$(date +%s)
WORD_LC=$(printf '%s' "$WORD" | tr 'A-Z' 'a-z')
DLEP=""; CHEP=""
if [ -n "$DL" ]; then
  for stamp in "$DL" "$CH"; do
    [[ "$stamp" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]][0-9]{2}:[0-9]{2}$ ]] || { echo "Expected YYYY-MM-DD HH:MM" >&2; exit 1; }
  done
  DLEP=$(TZ=KST-9 date -d "$DL" +%s 2>/dev/null) || { echo "ERROR: bad -t time: $DL" >&2; exit 1; }
  CHEP=$(TZ=KST-9 date -d "$CH" +%s 2>/dev/null) || { echo "ERROR: bad -c time: $CH" >&2; exit 1; }
  (( CHEP <= DLEP )) || { echo "Deadline precedes change" >&2; exit 1; }
fi

to_epoch() {  # "E 123" | "D 2026/11/25 10:00:00" -> epoch(UTC 기준)
  case "$1" in
    E\ *) [[ "$1" =~ ^E\ (0|[1-9][0-9]{0,10})$ ]] || return 1; echo "${1#E }" ;;
    D\ *) date -u -d "${1#D } UTC" +%s 2>/dev/null ;;
  esac
}
kst() { TZ=KST-9 date -d "@$1" '+%Y-%m-%d %H:%M:%S'; }

# 1) awk: IP별 마지막 lease 중 active만 추출 (시각 계산 없음)
awk -v fip="$FIP" -v word="$WORD_LC" '
function enc(a,   t, e) {
  if (a[2]=="never;") return "never"
  if (a[2]=="epoch") { e=a[3]; sub(/;/,"",e); return "E " e }
  t=a[4]; sub(/;/,"",t); return "D " a[3] " " t
}
function flush() {
  if (ip != "") { if (ends=="") ends="-"; st[ip]=state; en[ip]=ends; sa[ip]=starts; mac[ip]=hw; hn[ip]=host }
  ip=""; state=""; ends=""; starts=""; hw="-"; host="-"
}
/^[[:space:]]*lease[[:space:]]+[0-9.]+[[:space:]]*\{/ { flush(); ip=$2; next }
ip != "" && /^[[:space:]]*}/ { flush(); next }
ip != "" && /^[[:space:]]*binding state / { s=$3; sub(/;/,"",s); state=s }
ip != "" && /^[[:space:]]*ends /   { split($0, a, " "); ends=enc(a) }
ip != "" && /^[[:space:]]*starts / { split($0, a, " "); starts=enc(a) }
ip != "" && /^[[:space:]]*hardware ethernet / { h=$3; sub(/;/,"",h); hw=h }
ip != "" && /^[[:space:]]*client-hostname / { h=$2; gsub(/[";]/,"",h); host=(h=="" ? "-" : h) }
END {
  if (ip!="") delete st[ip]
  for (i in st) {
    if (st[i]!="active") continue
    if (fip!="" && i!=fip) continue
    if (word!="" && index(tolower(hn[i]), word)==0) continue
    printf "%s\t%s\t%s\t%s\t%s\n", i, mac[i], hn[i], en[i], sa[i]
  }
}' "$LEASES" |
# 2) bash: 시각 변환(UTC->KST), 잔여시간, T1 판정
while IFS=$'\t' read -r ip mac host ends starts; do
  t1=""; verdict=""
  if [ "$ends" = never ]; then
    key=9999999999; kstr=never; rem=unlimited; t1=-; verdict=-
  else
    ep=$(to_epoch "$ends"); [ -n "$ep" ] || continue
    r=$((ep - NOW)); [ "$r" -gt 0 ] || continue      # 만료된 항목 제외
    kstr=$(kst "$ep")
    d=$((r/86400)); h=$(((r%86400)/3600)); m=$(((r%3600)/60)); s=$((r%60))
    if [ "$d" -ge 1 ]; then rem=$(printf '%dd %02dh %02dm' $d $h $m)
    else rem=$(printf '%02d:%02d:%02d' $h $m $s); fi
    key=$r
    if [ -n "$DLEP" ]; then
      sp=$(to_epoch "$starts")
      if [ -n "$sp" ] && (( sp <= NOW && ep - sp >= 2 )); then
        t1ep=$(( sp + (ep - sp) / 2 )); t1=$(kst "$t1ep")
        if   [ "$sp" -ge "$CHEP" ]; then verdict=DONE; t1=-
        elif [ "$t1ep" -le "$NOW" ]; then verdict=PAST
        else
          # 변경 예정 시각(-c)이 미래면, 변경 전에 T1이 오는 노드는 옛 DNS로 한 번 갱신한 뒤
          # lease가 새로 시작되므로 다음 T1(+lease/2)을 변경 이후 첫 갱신으로 본다.
          half=$(( (ep - sp) / 2 ))
          if (( t1ep < CHEP )); then t1ep=$(( t1ep + ((CHEP - t1ep + half - 1) / half) * half )); fi
          t1=$(kst "$t1ep")
          if [ "$t1ep" -le "$DLEP" ]; then verdict=AUTO; else verdict=FORCE; fi
        fi
      else t1=-; verdict=-; fi
    fi
  fi
  if [ -n "$DLEP" ]; then
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$key" "$ip" "$mac" "$host" "$kstr" "$rem" "$t1" "$verdict"
  else
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$key" "$ip" "$mac" "$host" "$kstr" "$rem"
  fi
done | sort -n | cut -f2- > "$OUT" || exit 1

if [ -s "$OUT" ]; then
  if [ -n "$DLEP" ]; then HDR='IP\tMAC\tHOSTNAME\tEXPIRES(KST)\tREMAINING\tNEXT-RENEW(T1,KST)\tBY-DEADLINE'
  else HDR='IP\tMAC\tHOSTNAME\tEXPIRES(KST)\tREMAINING'; fi
  if command -v column >/dev/null; then
    { printf '%b\n' "$HDR"; cat "$OUT"; } | column -t -s $'\t'
  else
    printf '%b\n' "$HDR"; cat "$OUT"
  fi
else
  echo "(no active lease)" >&2
fi
