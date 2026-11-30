#!/usr/bin/env bash
# Leak sweep for a public build. Prints every file that still contains something that could locate the house.
# Usage: scripts/privacy_sweep.sh <dir> [extra literal ...]
#   extras: the real latitude/longitude prefixes (e.g. 13.75 100.50), place names, station or account ids, owner name.
# Exit 0 = clean (nothing printed), 1 = leaks found.
set -uo pipefail
DIR=${1:?usage: privacy_sweep.sh <dir> [extra literal ...]}; shift || true
fail=0
check() { # label, grep -E pattern
  local hits; hits=$(grep -r -l -I -E "$2" "$DIR" 2>/dev/null || true)
  if [ -n "$hits" ]; then echo "LEAK [$1]:"; echo "$hits" | sed 's/^/  /'; fail=1; fi
}
check "json lat/lon keys"   '"(lat|lon|lng|latitude|longitude)"[[:space:]]*:'
check "precise coordinates" '(^|[^0-9.])-?[0-9]{1,3}\.[0-9]{5,}[[:space:]]*,[[:space:]]*-?[0-9]{1,3}\.[0-9]{5,}'
check "imagery tiles"       'World_Imagery|arcgisonline|tile\.openstreetmap|mt[0-3]\.google|virtualearth|_z1[5-9]\.(png|jpg)'
check "imagery credit"      'Esri|Maxar|Airbus|Google Earth'
for lit in "$@"; do
  [ -z "$lit" ] && continue
  check "literal: $lit" "$(printf '%s' "$lit" | sed 's/[.[\*^$()+?{|]/\\&/g')"
done
imgs=$(find "$DIR" -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.webp' -o -iname '*.tif*' \) 2>/dev/null)
if [ -n "$imgs" ]; then echo "REVIEW images (photos or imagery must not ship):"; echo "$imgs" | sed 's/^/  /'; fail=1; fi
[ $fail -eq 0 ] && echo "clean: $DIR"
exit $fail
