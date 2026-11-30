# 02 · Query first: `scripts/solar_energy.py`

No dependencies (standard-library SQLite in memory). Point it at the CSV with `--csv`.

| Question | Command |
|---|---|
| What happened on a day, hour by hour (or every 15 min)? | `day 2025-10-09 --step 15` |
| How much did the house use last night? | `between "2025-10-09 18:00" "2025-10-10 07:00"` |
| Monthly totals | `range 2025-01-01 2025-12-31 --by month` |
| Does the meter add up? Bought vs exported | `meter --by month` |
| What is always on? | `base` |
| Which days was export blocked? | `capped` |
| When is there spare solar? | `spare --monthly`, `spare --load 2.5 --hours 2` |
| Would a battery fill? | `battery-month --kwh 16`, `--kwp 9.86` for more panels |
| Data for the web pages | `site-data site.json [--private]` |

Output always names the window and the number of readings (288 per full day). Capped days are marked.

## Patterns the original house showed (to know what to look for)

- **Always-on load dominates.** Night 02:00–04:00 never dropped below ~0.45–0.7 kW. 0.8 kW all night is ~19 kWh/day,
  more than the panels' spare energy on most days. Find it by switching circuits off one at a time while watching live power.
- **Use is flat, not "high by day, low by night".** 16.3 kWh between 07:00 and 18:00, 17.2 kWh at night.
- **Spare solar is a midday window.** 11:00–13:00 has the most (1.9–2.7 kW in dry months, under 0.5 kW in the hottest
  month, when air-conditioning eats it).
- **Square drops** (PV falling to the house load and jumping back within minutes) are export limiting or inverter trips,
  not clouds. Clouds ramp; limits step. Flag them; do not claim a cause without a test.

## Writing answers

Quote the command and the lines that carry the number:

```
python3 scripts/solar_energy.py between "2025-10-09 18:00" "2025-10-10 07:00"
  used 16.52 kWh (min 0.51 · avg 1.27 · max 6.47 kW)
```

Then the plain-language answer. If a command cannot answer it (no 5-minute data for that date, NASA not published
yet), say so instead of estimating.
