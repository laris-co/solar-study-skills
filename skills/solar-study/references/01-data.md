# 01 · Getting the data out

Goal: one CSV, local time, 5-minute rows:

```
ts,pv_kw,use_kw,self_use_kw,grid_export_kw
2025-09-03 11:40,4.383,0.936,0.936,3.447
```

- `pv_kw`  inverter AC output (average over the 5 minutes)
- `use_kw` house consumption
- `self_use_kw` the part of PV the house used
- `grid_export_kw` PV sent to the grid (if missing: `max(0, pv - self_use)`)
- grid import is derived: `use - self_use`
- one row = kW / 12 kWh. A full day is 288 rows; treat days with fewer than 240 as incomplete.

Also keep daily totals if the portal has them (they usually go back to the commissioning date, while 5-minute curves
expire).

## Huawei FusionSolar (what the original study used)

The web portal's own JSON API, called from an already logged-in session (a browser or a small app that wraps the
portal and proxies read-only calls). Never store the password in code; never scrape faster than a human would.

Per-day 5-minute curve and that day's totals:

```
GET /rest/pvms/web/station/v3/overview/energy-balance
    ?stationDn=<station id, url-encoded>&timeDim=2&timeZone=7.0&timeZoneStr=Asia%2FBangkok
    &queryTime=<local midnight in epoch ms>&dateStr=<YYYY-MM-DD>%2000%3A00%3A00
```

Fields in `data`: `xAxis` (288 timestamps), `productPower` (PV kW), `usePower`, `selfUsePower`, `onGridPower`
(export), plus `totalProductPower`, `totalUsePower`, `totalSelfUsePower`, `totalOnGridPower`, `totalBuyPower`.
Station facts (`installedCapacity` kWp, `inverterPower`, `gridConnectedTime`, `batteryCapacity`) come from
`/rest/pvms/web/station/v1/overview/station-detail`.

Measured facts that changed the plan:

| Fact | Consequence |
|---|---|
| 5-minute curves kept only ~15 months; daily totals kept forever | download now, keep the raw JSON per day, re-sync regularly |
| Rate limit (HTTP 429/500 when hammered) | ~1.8 s between days, 4 retries with back-off; 953 days took ~37 min |
| Missing values are `"-"` or `"--"` | treat as null, never as 0 |
| Portal totals and 5-minute sums agree within ~1 % | use the 5-minute data, cross-check one month against daily totals |
| The same day can be re-fetched | always re-fetch the last 2 days (today is partial) |

Write a resumable fetch loop that prints `done/total percent rate minutes-left ETA` on every line, saves
`days/<date>.json`, then flattens to the CSV (see `scripts/` for the CSV layout the tools expect). Run long fetches in a
terminal pane the human can watch, not a blocking call.

## Other inverters

Anything that exports power at 5- to 60-minute resolution works: Enphase Enlighten, SolarEdge monitoring API, SMA,
Growatt, a Shelly/CT clamp logger, Home Assistant history. Hourly data works for everything except the 5-minute day
view; resample to the same columns.

## Cross-check before trusting

```bash
python3 scripts/solar_energy.py meter --by month     # use must equal pv + IN - OUT (gap ~0.0 kWh)
```

If the gap is not near zero, the column meanings are wrong (for example export counted inside self-use). The original
house matched to 0.0 kWh over 464 days, and one utility bill matched IN - OUT within 6 kWh, which proved the utility
meter was netting at the time (it later stopped).
