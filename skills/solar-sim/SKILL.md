---
name: solar-sim
description: Interactive "what if" simulator for a house's solar panels and battery, on the house's own hourly meter data. Shows how power flows in a typical day of any month (sun, panels, battery level, house, grid) hour by hour, compares setups (more panels, bigger battery, bigger inverter), runs every month, and writes a self-contained web simulator. Use when someone asks "what if we add N panels", "would a 16 kWh battery fill", "when does the battery run out", "show me how the power flows", "simulate", "solar sim", "play the day", or wants a page to play with. Energy units only. Do NOT use to report what the house actually measured (use /solar-query), and do NOT use for money unless the owner gives the tariff and metering rule.
---

# /solar-sim: play "what if" on the house's own data

One model, three faces, same numbers:

| Face | Command | For |
|---|---|---|
| Interactive prompt | `python3 scripts/solar_sim.py HOURS.json` | a person at a terminal, or an agent driving it step by step |
| One-shot answers | `--hour`, `--table`, `--grid`, `--year`, `--json` | an agent answering a question in chat |
| Web page | `--html sim.html` | sliders + animated flow picture + every-month table, no server, data inlined |

`HOURS.json` is written by `python3 scripts/solar_energy.py site-data site.json` (`web/data/hours.json`). On a
public build use the `--private` version (house use averaged per month, see /solar-public-scrub).

## The model (say it when you show numbers)

- **Typical day of a month** = hour-by-hour mean of every day of that month. Each day is labelled measured, model
  (PV modelled because the inverter was throttled to zero export) or daily+shape (only a daily total existed);
  the output prints the mix. `--measured-only` drops the others.
- **Panels** scale today's PV: `panels x panel_w / kwp_now`, then clip at the inverter AC limit (`--ac`).
- **Order**: solar feeds the house first. Extra solar charges the battery, up to 0.5C, one-way efficiency
  sqrt(0.92). Whatever the battery can't take is surplus (exported or wasted, depending on the meter). At night
  the battery feeds the house (same limits); the rest is bought.
- **Battery**: usable = kWh x dod (default 90 %). The day runs 4 times and the 4th is reported, so the battery
  starts the day where a real one would.
- An average day hides bad days. "Fills on the typical day" ≠ "fills every day". For a per-day count use
  `solar_energy.py battery-month`.

## Answering a question (agent)

1. Find the data: `HOURS.json` path from the site (`web/data/hours.json`, or the owner's export).
2. Run the narrowest command, show the command and the lines that carry the numbers:

```bash
# what one hour looks like (picture)
python3 scripts/solar_sim.py web/data/hours.json --panels 17 --kwh 16 --ac 10 --month 2025-10 --hour 12
# when does the battery run out tonight: read batt% down the night rows
python3 scripts/solar_sim.py web/data/hours.json --panels 10 --kwh 16 --month 2025-10 --table
# which setup: kWh bought per typical day, * = battery fills
python3 scripts/solar_sim.py web/data/hours.json --grid 10,14,17 --kwhs 0,16,32 --month 2025-10 --ac 10
# the whole year for one setup
python3 scripts/solar_sim.py web/data/hours.json --year --panels 17 --kwh 16 --ac 10
```

3. Answer in the owner's language, in kWh/kW, with which month and how many days the typical day came from.
4. If they want to play themselves: write the page and open or serve it locally:

```bash
python3 scripts/solar_sim.py web/data/hours.json --html sim.html && open sim.html
```

## Interactive prompt

Starts when stdin is a terminal and no one-shot flag is given. Several commands per line, Enter = next hour:

```
sim> panels 17 kwh 16 ac 10 month 2025-10 hour 12
sim> play                 # animate 00:00 → 23:00
sim> table                # 24 rows: pv, use, to house, to battery, from battery, bought, surplus, battery %
sim> compare 10,14,17 0,16,32
sim> year
sim> json                 # last result, for piping
```

An agent can drive the same prompt through a pipe with `--repl` (colour turns off when stdout is not a terminal):

```bash
printf 'panels 17 ac 10 month 2025-10 hour 12\ntable\nquit\n' | python3 scripts/solar_sim.py web/data/hours.json --repl
```

## Example (real house, 10 x 580 W, inverter 5.5 kW, typical Oct 2025, 31 measured days)

```
$ solar_sim.py hours.json --grid 10,14,17 --kwhs 0,16,32 --month 2025-10 --ac 10
 panels kWp      no batt    16 kWh    32 kWh
   10  5.80     16.9       5.3       5.3
   14  8.12     16.6       2.8*      0.0*
   17  9.86     16.4       2.6*      0.0*
```

Read: with today's 10 panels a bigger battery does nothing (it never fills, 5.3 kWh bought either way); panels are
the limit. At 14+ panels a 16 kWh battery fills by noon.

## Checks before trusting it

- Same numbers as the battery page's flow picture for the same month and sliders (both use this model).
- `day: ... used` equals the month's mean daily use from /solar-query.
- Panels and inverter values match the real system (nameplate and the measured AC max).
