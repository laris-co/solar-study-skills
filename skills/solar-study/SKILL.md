---
name: solar-study
description: Build a complete home-solar study for one house from its own data, end to end: 5-minute inverter history, a query-first energy CLI, a NASA POWER irradiance fit with an hour-of-day correction, a battery and panel-count simulator, a daylight 3D roof with the sun's path for any day or all 12 months, a village shade map, and a privacy-scrubbed public build. Use when someone says "solar study", "model my solar", "will a battery fill", "how many panels", "NASA vs my panels", "sun path on my roof", "shade on my roof", or hands over inverter data, roof photos or a location. Do NOT use for utility-scale plant design or for selling a system.
---

# /solar-study — one house, real data, proven numbers

Everything here was built and checked on one real 5.8 kWp house (10 x 580 W, northern Thailand, 2.5 years of data).
It works for any grid-tied rooftop system that can export 5-minute or hourly power. Read the reference file for a
step before doing that step; each one lists the traps that cost real time.

## The order (each step proven before the next)

| # | Step | Output | Reference |
|---|------|--------|-----------|
| 1 | Get the data out of the inverter | `five_min.csv` (+ optional daily totals) | [references/01-data.md](references/01-data.md) |
| 2 | Query it, never guess | `scripts/solar_energy.py` answers with window + reading count | [references/02-query.md](references/02-query.md), skill `/solar-query` |
| 3 | Find blocked-export days | list of capped days, excluded everywhere | [references/03-capped-days.md](references/03-capped-days.md) |
| 4 | Fit NASA POWER to the real output | `nasa.json`, train/test scores, hour factors | [references/04-nasa-fit.md](references/04-nasa-fit.md) |
| 5 | Battery + panel simulator | `battery.json`, `battery_month.json`, `hours.json` | [references/05-battery.md](references/05-battery.md), skill `/solar-sim` |
| 6 | Daylight 3D roof + sun paths + month compare | `web/site/3d/` | [references/06-3d-sun.md](references/06-3d-sun.md) |
| 7 | Village shade map (optional, private) | shadow raster + sun-hours | [references/07-shade-map.md](references/07-shade-map.md) |
| 8 | Pages, nav, responsive, verification | `web/site/` | [references/08-web.md](references/08-web.md) |
| 9 | Public build without the location | scrubbed `web/site`, deploy | skill `/solar-public-scrub` |

Quick start on synthetic data (proves the toolchain before touching anyone's data):

```bash
python3 scripts/make_synthetic.py --days 200 --out examples/synthetic_5min.csv
python3 scripts/solar_energy.py capped                 # finds the 20 blocked days the generator planted
python3 scripts/solar_energy.py battery-month --kwh 16
pip install -r requirements.txt                        # pvlib, pandas, numpy (only fit_nasa.py needs them)
scripts/build_web.sh examples/site.json --private
python3 -m http.server 8790 --bind 127.0.0.1 --directory web/site
```

Synthetic data uses random clouds, so the NASA fit scores on it are meaningless (R² near 0): it only proves the
pipeline runs. On the real house the hour-corrected model reached R² 0.71 on held-out months.

## Rules that are not optional

1. **Query first.** Every energy number you tell the owner comes from a command run in that answer, quoted with its
   window and reading count. Old chat numbers are hints, not answers. See `/solar-query`.
2. **Energy units only** (kWh, kW, kWp) unless the owner asks for money. Tariffs, net metering and buy-back rates change
   the money answer completely; one assumed tariff produced a wrong battery recommendation in the original study.
3. **Never judge the panels on capped days.** A zero-export inverter pins PV to the house load. The original house looked
   like it had lost 55 % of its output; it was an export limit, not a fault (reference 03).
4. **Use the measured AC ceiling.** The "5 kW" inverter delivered 5.50 kW (416 readings above 5.0). Clip models there.
5. **Say what is measured and what is modelled.** Label every number: measured / model / daily-total-spread-by-shape.
6. **A cause needs a test that separates it.** Morning loss can be shade or orientation; the data alone cannot tell.
   Say "pattern" until a test separates them.
7. **Location is private.** Satellite imagery identifies a house in minutes even without coordinates. Public builds go
   through `/solar-public-scrub`; private pages bind to 127.0.0.1 or a VPN name only.
8. **Look at every render before saying done.** Screenshots at the sizes it ships (phone 390 px, tablet, desktop);
   programmatic overlap and overflow checks (reference 08). A dark 3D void and a chart that doubles in height on every
   click both shipped once because nobody looked.

## What the owner gets (proven on the real house)

- Daily curve, any day: solar, house use, bought, exported, every 5 minutes.
- Always-on load (lowest 30-minute night average): 0.81 kW = about 19 kWh/day on the original house, the largest single lever.
- Spare solar per hour per month: when a 2.5 kW kettle can run for free (11:00–13:00 in the dry season).
- Battery answer per month: e.g. 1 x 16 kWh with today's 10 panels fills on 19 % of days; adding 7 panels (+4 kWp)
  raises that to 77 % and cuts grid purchase from 14.3 to 7.7 kWh/day. A second pack adds almost nothing until the
  array grows.
- NASA vs real: performance ratio per month, the hour-of-day loss shape (52 % at 06:00, 108 % at 14:00 on that house).
- 3D: the sun's real path over the actual panel layout, any date, all 12 months at once, shade per panel group.
