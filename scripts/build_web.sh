#!/usr/bin/env bash
# Build everything the static site needs from site.json:
#   web/data/{nasa,battery,battery_month,hours}.json  and  web/site/3d/ (compiled TypeScript + vendor three.js)
# Usage: scripts/build_web.sh examples/site.json [--private]
set -euo pipefail
SITE=${1:-examples/site.json}; PRIVATE=${2:-}
PY=${PYTHON:-python3}
echo "[1/4] battery_month.json + hours.json"; $PY scripts/solar_energy.py --csv "$($PY -c "import json;print(json.load(open('$SITE'))['data']['five_min_csv'])")" site-data "$SITE" $PRIVATE
echo "[2/4] battery.json (panel x battery grid)"; $PY scripts/battery_grid.py "$SITE" | tail -1
echo "[3/4] nasa.json (needs pvlib + internet for NASA POWER)"; $PY scripts/fit_nasa.py "$SITE" | tail -2
echo "[4/4] 3D page"
( cd web/3d-src && npm install --silent && npx tsc )
rm -rf web/site/3d && mkdir -p web/site/3d
cp -R web/3d-src/index.html web/3d-src/style.css web/3d-src/samples.json web/3d-src/dist web/3d-src/vendor web/site/3d/
rm -rf web/site/data && cp -R web/data web/site/data
rm -f web/site/data/nasa-daily.json web/site/data/nasa-hourly.json
mkdir -p web/site/sim && $PY scripts/solar_sim.py web/data/hours.json --html web/site/sim/index.html --nav ../nav.js
echo "done: serve with  python3 -m http.server 8790 --bind 127.0.0.1 --directory web/site"
