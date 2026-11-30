# 03 · Capped (zero-export) days

When the utility or installer sets the inverter to zero export (or an export limit), PV is throttled down to whatever
the house is using. The curve then looks like the house load, not like the sun.

## Detection (used by every tool here)

For each day, look at 10:00–14:59 readings with PV above 0.3 kW. The day is **capped** when at least 30 % of them have

```
|pv - use| < 0.1 kW   and   export < 0.05 kW
```

On a normal sunny day this share is 3–8 %; on a blocked day 70–90 %.

## What it looked like on the original house

| Month | exported kWh | midday readings pinned to the load |
|---|---|---|
| normal months | 208–484 | 3–8 % |
| one hot month | 67 | 40 % (partial blocking) |
| after the change | 2 | 84 % |

Export went from ~16 kWh/day to 0.02–0.11 kWh/day overnight on one date. Daily PV fell to 45 % of the NASA prediction
and the owner was told to inspect the array; the real cause was the export setting. The partial months were only found
by checking every month, not just after the obvious date.

## Rules

- Exclude capped days from model fitting, from "what can the panels make", and from battery simulation inputs (or
  replace their PV with the NASA model, labelled as model).
- Keep them in "what the house used" questions: house use is still measured correctly.
- A battery is a load that absorbs exactly the energy a capped day throws away; under zero export a battery suddenly
  pays, under net metering it barely does. That is why rule 2 (energy units only) exists.
