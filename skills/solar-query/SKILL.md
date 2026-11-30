---
name: solar-query
description: Answer questions about a house's solar and electricity use only from a query run in that answer (scripts/solar_energy.py or the owner's own query tool), never from memory, earlier chat numbers or estimates. Use when someone asks how much power the house used, made, bought or exported, at what hour, on which day or night, what is always on, when there is spare solar, or whether a battery would fill. Triggers: "how many units", "how much did we use", "when does the battery run out", "spare solar", "query solar".
---

# /solar-query — query first, then speak

Born from a real session where three confident answers were wrong: an assumed tariff, a net-metering conclusion
from one bill, and "the panels lost 55 %" when export had simply been switched off. The owner's rule afterwards:
"we can't guess like that, make a skill to query often, for correctness."

## Before answering

1. Refresh the data if the question touches the last few days (the owner's sync command, or re-export the CSV).
2. Run the narrowest command that answers it (`python3 scripts/solar_energy.py --help` lists them).
3. Quote the command and the lines that carry the number. State the window and the reading count (288 per full day).
4. Then answer in plain language, in the owner's language.

## Rules

- No number without a command run in this answer. Old chat numbers are hints, not answers.
- Energy units only (kWh, kW, kWp) unless money is explicitly requested; then ask for the real tariff and metering rule.
- Check the meter identity once per dataset: house use = solar + bought - exported.
- Capped (zero-export) days show what was produced, not what the panels can produce. Never use them to judge the array.
- Label every number: measured, model, or daily total spread by a typical shape.
- Before the 5-minute history starts there are only daily totals: no hours, no nights. Say so.
- A cause (shade, fault, export limit, a specific appliance) needs a query that separates it; otherwise call it a pattern.
- When a command cannot answer, say what is missing instead of estimating.

## Examples

```
Q: How much did we use last night?
$ python3 scripts/solar_energy.py between "2025-10-09 18:00" "2025-10-10 07:00"
  used 16.52 kWh (min 0.51 · avg 1.27 · max 6.47 kW) · pv 0.07 · in 16.45 · out 0.0   (156 of 156 readings)
A: 16.5 kWh from 18:00 to 07:00; it never dropped below 0.5 kW.
```

```
Q: Would a 16 kWh battery fill if we add 7 more 580 W panels?
$ python3 scripts/solar_energy.py battery-month --kwh 16 --kwp-now 5.8 --kwp 9.86 --ac 5.5
A: per-month table + "full on N of M days", and which months were skipped as capped.
```
