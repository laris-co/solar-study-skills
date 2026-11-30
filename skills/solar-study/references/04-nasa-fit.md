# 04 · NASA POWER vs the real output: `scripts/fit_nasa.py`

Free satellite-based irradiance for any point, daily back to 1981 and hourly back to 2001, no key.

```
daily : https://power.larc.nasa.gov/api/temporal/daily/point?parameters=ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,
        ALLSKY_SFC_SW_DIFF,CLRSKY_SFC_SW_DWN,T2M,WS2M,CLOUD_AMT,AOD_55&time-standard=LST&latitude=..&longitude=..
        &community=RE&format=JSON&start=YYYYMMDD&end=YYYYMMDD
hourly: .../temporal/hourly/point?parameters=ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,ALLSKY_SFC_SW_DIFF,
        CLRSKY_SFC_SW_DWN,T2M,WS2M&time-standard=UTC&...
```

| Parameter | Meaning |
|---|---|
| ALLSKY_SFC_SW_DWN | GHI, sunlight on flat ground (kWh/m²/day daily, W/m² hourly) |
| ALLSKY_SFC_SW_DNI / DIFF | direct beam / diffuse sky: needed to put light on a tilted plane |
| CLRSKY_SFC_SW_DWN | the same with no clouds: the ceiling |
| T2M, WS2M | air temperature, wind: module temperature |
| CLOUD_AMT, AOD_55 | cloud fraction, aerosol (dust/smoke season) |

Limits: one grid cell is 0.5 x 0.625 degrees (~55 km), so it sees regional cloud, not your roof. Daily data lags ~1 week,
hourly ~3 months. Missing = -999.

## The three models

1. **naive** `kWh = GHI x kWp x 0.78`. The rule of thumb. R² 0.62 hourly on held-out data on the original house.
2. **physics** sunlight on the real panel plane (pvlib `get_total_irradiance`, isotropic sky, tilt + azimuth from the
   roof), times a Faiman module-temperature factor, times one fitted performance ratio, clipped at the measured AC max.
   R² 0.71.
3. **curve** physics times an hour-of-day factor learnt on the training months: the mean of actual / physics per hour.
   It captures morning shade and orientation error. On the original house: 0.52 at 06:00, 0.72 at 08:00, 1.08 at 14:00.
   R² 0.71 hourly, best bias.

Train on dates before `fit.split_date`, score after it. Report R², MAE and bias for train and test separately; a model
that only scores well on training data is not a predictor (one solar-panel detector in the same project scored 0.92 on
leaked test data and 0.36 when cleaned).

## Traps (each one happened)

| Trap | Fix |
|---|---|
| Hourly asked in local time, then treated as UTC | request `time-standard=UTC`, convert with the site timezone |
| Hourly values are means over the hour | evaluate the sun at mid-hour (`timestamp + 30 min`) |
| A spike in DNI made the model predict 9.3 kW from a 5.8 kWp array | clip DNI, clip POA, clip AC at the measured max |
| Inverter nameplate 5.0 kW, real max 5.5 kW | read `MAX(pv)` from the data, use that |
| Capped days in the test period inflated test bias by 5–12 % | exclude capped days before fitting and scoring |
| Monthly table compared months with different day counts | sum both sides over the same days only |
| Daily model per day from hourly shape | learn monthly POA/GHI ratio and temperature factor from the hourly period, apply to daily GHI for the full history |

Outputs in `nasa.json`: per day (GHI, POA, cloud, aerosol, temperature, actual, naive, physics, PR, efficiency), per
month (sums, PR, panel efficiency %), per hour-of-day factor, hourly curves per day for the day explorer, and the scores.
