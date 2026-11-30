# 05 · Battery and panel simulator

Two engines that must agree, plus a third in the browser:

| Engine | Resolution | Output | Use |
|---|---|---|---|
| `scripts/battery_grid.py` | 5 minutes | `battery.json`: every panels x battery combination, yearly kWh, self-sufficiency, days without grid, nights empty before dawn, monthly totals, hourly use profiles by season | the matrix |
| `solar_energy.py battery-month` | 1 hour, continuous across days | per month: charged/day, peak %, full days, gave the house, still bought | the per-month answer |
| browser (`battery/index.html` #tune) | 1 hour, from `hours.json` | sliders: panels, kWh, inverter kW, usable %, date range | the owner plays with it |

On the original house the 5-minute and hourly engines agreed within 0.1 kWh/day (11.4 vs 11.5 bought). If they disagree
by more than ~0.5 kWh/day, one of them has a bug; find it before showing either.

## The step (both engines)

```
net = pv - use                       (pv scaled by panels/panels_now and clipped at AC x scale)
if net > 0: charge = min(net, C-rate power, (usable - soc) / sqrt(RTE));  soc += charge * sqrt(RTE)
else:       give   = min(-net, C-rate power, soc * sqrt(RTE));            soc -= give / sqrt(RTE);  buy += -net - give
```

Defaults: usable 90 % of nameplate (a "16 kWh" pack gives 14.4), round trip 92 %, 0.5C per pack. Start each continuous
run half full; restart half full after a data gap.

## What to report per month

- charged kWh/day and the median peak state of charge (does it fill?)
- full days out of days
- what the battery gave the house, what was still bought, and what would have been bought without it
- nights it lasted to midnight; typical hour it runs empty
- the source of each month: measured / model (capped days) / daily-total-spread-by-shape (before 5-minute data)

## Findings on the original house (to sanity-check your own)

- Spare daytime solar ~8–10 kWh/day; the house needs ~16 kWh at night. One 16 kWh pack never fills on most days,
  two packs add ~0.2–0.8 kWh/day. The array, not the battery, is the bottleneck.
- If the pack were full every evening it would run out around 01:30 (median), around 01:20 in the hot season.
- +7 panels (+4 kWp, inverter 10 kW): full on 77 % of days, grid purchase 7.7 kWh/day instead of 14.3.
- Reducing the always-on load by 0.3 kW would get one pack to dawn on most nights (not yet simulated; say so).

## Money

Do not convert to currency unless asked, and then only with the owner's actual tariff, export rate and metering rule.
Under net metering the grid is a free battery and a real battery loses ~8 % per cycle; under zero export the battery
recovers energy that is otherwise thrown away. Same kWh, opposite money answer.
