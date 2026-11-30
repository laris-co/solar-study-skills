"""fit_nasa.py: fit NASA POWER irradiance to your real inverter output, write web/data/nasa.json.

Config: site.json (see examples/site.json). NASA POWER daily + hourly data is downloaded once to <out_dir>/nasa-*.json.
Models (fit on dates before fit.split_date, scored on dates from it):
  naive   : kWh = GHI x kWp x 0.78                        (the common rule of thumb)
  physics : P = PR x kWp x POA/1000 x temperature factor   (POA = beam/diffuse on the real panel plane, pvlib, isotropic sky)
  curve   : physics x k(hour of day)                       (hour-of-day factor learnt from the inverter: captures
                                                             morning/evening shade and orientation error)
Known traps handled: NASA hourly must be requested in UTC; hourly values are hour means, so the sun is evaluated
at mid-hour; DNI can spike, so POA is clipped; the AC ceiling comes from the measured max, not the nameplate.
Usage: python3 scripts/fit_nasa.py examples/site.json
"""
import csv, json, math, datetime as dt
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd, pvlib

import sys, urllib.request
CFG = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'examples/site.json'))
ARR = CFG['array']
LAT, LON, ELEV, TZ = CFG['lat'], CFG['lon'], CFG.get('elevation_m', 0), CFG['tz']
KWP = ARR['panels'] * ARR['panel_w'] / 1000
TILT, AZ = ARR['tilt_deg'], ARR['azimuth_deg']
AREA = ARR['panels'] * ARR['module_area_m2']
GAMMA = -0.0035                # /degC power temperature coefficient (typical mono-Si)
AC_MAX = ARR['inverter_ac_kw'] # use the measured AC maximum, not the nameplate (many 5 kW units deliver ~5.5 kW)
SPLIT = dt.date.fromisoformat(CFG['fit']['split_date'])
OUT = Path(CFG['out_dir']); OUT.mkdir(parents=True, exist_ok=True)
FIVE = Path(CFG['data']['five_min_csv']); DAILY = CFG['data'].get('daily_csv')
HERE = OUT


def fetch_nasa():
    """Download NASA POWER for the 5-min data's date span (daily: LST, hourly: UTC). Cached."""
    first = last = None
    for r in csv.DictReader(open(FIVE)):
        d = r['ts'][:10].replace('-', ''); first = first or d; last = d
    q = f'latitude={LAT}&longitude={LON}&community=RE&format=JSON&start={first}&end={last}'
    jobs = {'nasa-daily.json': f'https://power.larc.nasa.gov/api/temporal/daily/point?parameters=ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,ALLSKY_SFC_SW_DIFF,CLRSKY_SFC_SW_DWN,T2M,WS2M,CLOUD_AMT,AOD_55&time-standard=LST&{q}',
            'nasa-hourly.json': f'https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,ALLSKY_SFC_SW_DIFF,CLRSKY_SFC_SW_DWN,T2M,WS2M&time-standard=UTC&{q}'}
    for name, url in jobs.items():
        if not (OUT / name).exists():
            print('downloading', name, flush=True)
            (OUT / name).write_bytes(urllib.request.urlopen(url, timeout=300).read())


def nasa(path):
    p = json.load(open(HERE / path))['properties']['parameter']
    df = pd.DataFrame(p)
    df = df.where(df > -900)
    if 'ALLSKY_SFC_SW_DNI' in df: df['ALLSKY_SFC_SW_DNI'] = df['ALLSKY_SFC_SW_DNI'].clip(upper=1100 if df['ALLSKY_SFC_SW_DNI'].max() > 50 else 12)
    return df


def hourly_frame():
    h = nasa('nasa-hourly.json')
    h.index = pd.to_datetime(h.index, format='%Y%m%d%H', utc=True)
    # NASA hourly value = mean over the hour starting at the stamp: evaluate the sun at mid-hour
    mid = h.index + pd.Timedelta(minutes=30)
    sp = pvlib.solarposition.get_solarposition(mid, LAT, LON, ELEV)
    poa = pvlib.irradiance.get_total_irradiance(
        TILT, AZ, sp['apparent_zenith'].values, sp['azimuth'].values,
        dni=h['ALLSKY_SFC_SW_DNI'].values, ghi=h['ALLSKY_SFC_SW_DWN'].values, dhi=h['ALLSKY_SFC_SW_DIFF'].values,
        model='isotropic')
    h['poa'] = np.clip(np.nan_to_num(np.asarray(poa['poa_global'],float)), 0, None)
    clear = pvlib.irradiance.get_total_irradiance(
        TILT, AZ, sp['apparent_zenith'].values, sp['azimuth'].values,
        dni=np.asarray(pvlib.irradiance.disc(h['CLRSKY_SFC_SW_DWN'].fillna(0).values, sp['zenith'].values, mid)['dni'],float),
        ghi=h['CLRSKY_SFC_SW_DWN'].values,
        dhi=(h['CLRSKY_SFC_SW_DWN'] * 0.15).values, model='isotropic')
    h['poa_clear'] = np.clip(np.nan_to_num(np.asarray(clear['poa_global'],float)), 0, None)
    tcell = pvlib.temperature.faiman(h['poa'], h['T2M'], h['WS2M'].fillna(1))
    h['tfac'] = 1 + GAMMA * (tcell - 25)
    h['ideal_kw'] = KWP * h['poa'] / 1000 * h['tfac']           # PR = 1
    h['clear_kw'] = KWP * h['poa_clear'] / 1000
    h['local'] = h.index.tz_convert(TZ)
    return h


def capped_days():
    """Days whose export was blocked (PV pinned to the house load): exclude from fitting, they understate the array."""
    tot, hit = defaultdict(int), defaultdict(int)
    for r in csv.DictReader(open(FIVE)):
        if not r.get('pv_kw') or not r.get('use_kw'): continue
        h = int(r['ts'][11:13]); pv, use = float(r['pv_kw']), float(r['use_kw']); out = float(r.get('grid_export_kw') or 0)
        if 10 <= h <= 14 and pv > 0.3:
            d = dt.date.fromisoformat(r['ts'][:10]); tot[d] += 1
            if abs(pv - use) < 0.1 and out < 0.05: hit[d] += 1
    return {d for d in tot if hit[d] / tot[d] >= 0.30}


def inverter_hourly():
    df = pd.read_csv(FIVE)
    df['ts'] = pd.to_datetime(df['ts']).dt.tz_localize(TZ)
    df = df.dropna(subset=['pv_kw']).drop_duplicates('ts').set_index('ts').sort_index()
    five = df['pv_kw'].astype(float)
    hour = five.tz_convert('UTC').resample('1h').mean()
    count = five.tz_convert('UTC').resample('1h').count()
    return five, hour.where(count >= 10)


def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    m = ~(np.isnan(y) | np.isnan(p))
    y, p = y[m], p[m]
    if len(y) < 3:
        return None
    ss = ((y - y.mean()) ** 2).sum()
    return {'n': int(len(y)), 'r2': round(float(1 - ((y - p) ** 2).sum() / ss), 3),
            'mae': round(float(np.abs(y - p).mean()), 3), 'bias_pct': round(float((p.sum() / y.sum() - 1) * 100), 1)}


def main():
    fetch_nasa()
    h = hourly_frame()
    five, inv = inverter_hourly()
    h['actual'] = inv.reindex(h.index)
    h['day'] = h['local'].dt.date
    h['hod'] = h['local'].dt.hour
    CAPPED = capped_days(); print('capped days excluded from the fit:', len(CAPPED))
    use = h.dropna(subset=['actual', 'ALLSKY_SFC_SW_DWN'])
    use = use[~use['day'].isin(CAPPED)]
    use = use[use['ideal_kw'] > 0.05]
    train = use[use['day'] < SPLIT]
    test = use[use['day'] >= SPLIT]

    # physics: one PR by least squares through the origin
    pr = float((train['actual'] * train['ideal_kw']).sum() / (train['ideal_kw'] ** 2).sum())
    h['physics_kw'] = np.minimum(pr * h['ideal_kw'], AC_MAX)
    # curve: hour-of-day factor on top of physics (ratio of sums, train only)
    k = {}
    for hod, g in train.groupby('hod'):
        s = (g['ideal_kw'] * pr).sum()
        k[int(hod)] = float(g['actual'].sum() / s) if s > 0.5 else 1.0
    h['curve_kw'] = np.minimum(h['physics_kw'] * h['hod'].map(k).fillna(1.0), AC_MAX)
    h['naive_kw'] = KWP * h['ALLSKY_SFC_SW_DWN'] / 1000 * 0.78

    hourly_scores = {}
    for name in ('naive_kw', 'physics_kw', 'curve_kw'):
        hourly_scores[name] = {'train': metrics(h.loc[train.index, 'actual'], h.loc[train.index, name]),
                               'test': metrics(h.loc[test.index, 'actual'], h.loc[test.index, name])}

    # ---- daily, whole life (NASA daily + monthly POA/GHI ratio learnt from the hourly period)
    d = nasa('nasa-daily.json')
    d.index = pd.to_datetime(d.index, format='%Y%m%d').date
    hh = h.dropna(subset=['ALLSKY_SFC_SW_DWN'])
    hh = hh.assign(month=hh['local'].dt.month)
    ratio = (hh.groupby('month')['poa'].sum() / hh.groupby('month')['ALLSKY_SFC_SW_DWN'].sum()).to_dict()
    tf = (hh.groupby('month').apply(lambda g: (g['tfac'] * g['poa']).sum() / max(g['poa'].sum(), 1))).to_dict()
    kfac = (h.dropna(subset=['actual']).groupby(h['local'].dt.month)
            .apply(lambda g: g['curve_kw'].sum() / max(g['physics_kw'].sum(), 1e-6))).to_dict()
    act = {}
    if DAILY:
        for r in csv.DictReader(open(DAILY)):
            try: act[dt.date.fromisoformat(r['date'])] = float(r['pv_kwh'])
            except (TypeError, ValueError): pass
    else:
        cnt = defaultdict(int)
        for ts, v in five.items():
            act[ts.date()] = act.get(ts.date(), 0) + float(v) / 12; cnt[ts.date()] += 1
        act = {d: v for d, v in act.items() if cnt[d] >= 240}
    rows = []
    for day, r in d.iterrows():
        ghi = r['ALLSKY_SFC_SW_DWN']
        m = day.month
        poa = ghi * ratio.get(m, 1.0) if not math.isnan(ghi) else float('nan')
        ideal = KWP * poa * tf.get(m, 1.0)
        rows.append({'date': day.isoformat(), 'ghi': None if math.isnan(ghi) else round(ghi, 3),
                     'clear': None if math.isnan(r['CLRSKY_SFC_SW_DWN']) else round(r['CLRSKY_SFC_SW_DWN'], 3),
                     'poa': None if math.isnan(poa) else round(poa, 3),
                     'cloud': None if math.isnan(r['CLOUD_AMT']) else round(r['CLOUD_AMT'], 1),
                     'aod': None if math.isnan(r['AOD_55']) else round(r['AOD_55'], 3),
                     'temp': None if math.isnan(r['T2M']) else round(r['T2M'], 1),
                     'actual': act.get(day), 'ideal': None if math.isnan(ideal) else ideal,
                     'naive': None if math.isnan(ghi) else round(ghi * KWP * 0.78, 2),
                     'kfac': kfac.get(m, 1.0)})
    dd = pd.DataFrame(rows)
    dd['d'] = pd.to_datetime(dd['date']).dt.date
    good = dd.dropna(subset=['actual', 'ideal'])
    good = good[(good['actual'] > 0.5) & (~good['d'].isin(CAPPED))]
    tr = good[good['d'] < SPLIT]
    prd = float((tr['actual'] * tr['ideal']).sum() / (tr['ideal'] ** 2).sum())
    dd['physics'] = dd['ideal'] * prd
    dd['curve'] = dd['physics'] * dd['kfac'] * pr / prd if False else dd['ideal'] * prd  # daily: shape factor is already inside PR
    te = good[good['d'] >= SPLIT]
    daily_scores = {}
    for name in ('naive', 'physics'):
        daily_scores[name] = {'train': metrics(tr['actual'], dd.loc[tr.index, name]),
                              'test': metrics(te['actual'], dd.loc[te.index, name])}
    dd['pr'] = dd['actual'] / (KWP * dd['poa'])
    dd['eff'] = dd['actual'] / (dd['poa'] * AREA)

    # monthly table
    dd['month'] = pd.to_datetime(dd['date']).dt.strftime('%Y-%m')
    mon = []
    for mkey, g in dd.groupby('month'):
        ok = g.dropna(subset=['actual', 'poa'])
        mon.append({'month': mkey, 'ghi': round(float(g['ghi'].sum()), 1), 'poa': round(float(g['poa'].sum()), 1),
                    'actual': round(float(ok['actual'].sum()), 1), 'pred': round(float(ok['physics'].sum()), 1),
                    'pr': round(float(ok['actual'].sum() / max(KWP * ok['poa'].sum(), 1e-6)), 3),
                    'eff': round(float(ok['actual'].sum() / max(ok['poa'].sum() * AREA, 1e-6)) * 100, 2),
                    'days': int(len(ok))})

    # hourly series for the day explorer (only days that have NASA hourly AND inverter)
    days = {}
    loc5 = five.copy()
    for day, g in h.groupby('day'):
        if g['ALLSKY_SFC_SW_DWN'].isna().all():
            continue
        days[str(day)] = {
            'hours': [int(x) for x in g['hod']],
            'ghi': [None if math.isnan(x) else round(x, 1) for x in g['ALLSKY_SFC_SW_DWN']],
            'poa': [round(x, 1) for x in g['poa']],
            'clear': [round(x, 3) for x in g['clear_kw']],
            'physics': [round(x, 3) for x in g['physics_kw']],
            'curve': [round(x, 3) for x in g['curve_kw']],
            'actual_h': [None if math.isnan(x) else round(x, 3) for x in g['actual']],
        }
    five_by_day = defaultdict(list)
    for ts, v in five.items():
        five_by_day[str(ts.date())].append([ts.hour * 60 + ts.minute, round(float(v), 3)])
    for k_ in days:
        days[k_]['five'] = five_by_day.get(k_, [])

    out = {
        'site': {'kwp': KWP, 'tilt': TILT, 'az': AZ, 'area': AREA,
                 'gamma': GAMMA, 'ac_max': AC_MAX, 'split': SPLIT.isoformat()},
        'fit': {'pr_hourly': round(pr, 3), 'pr_daily': round(prd, 3), 'hour_factor': {str(a): round(b, 3) for a, b in sorted(k.items())},
                'poa_over_ghi': {str(a): round(b, 3) for a, b in ratio.items()},
                'hourly': hourly_scores, 'daily': daily_scores},
        'daily': [{k2: (None if (isinstance(v, float) and math.isnan(v)) else (round(v, 3) if isinstance(v, float) else v))
                   for k2, v in r.items() if k2 not in ('d', 'kfac', 'ideal', 'curve', 'month')} for r in dd.to_dict('records')],
        'monthly': mon,
        'days': days,
        'nasa_note': 'NASA POWER: daily lags ~1 week, hourly ~3 months. Grid cell is 0.5 x 0.625 deg (~55 km), so it sees regional cloud, not the roof.',
    }
    json.dump(out, open(OUT / 'nasa.json', 'w'), separators=(',', ':'))
    print('PR hourly', round(pr, 3), 'PR daily', round(prd, 3))
    print('hour factors', {a: round(b, 2) for a, b in sorted(k.items())})
    print('hourly scores', json.dumps(hourly_scores))
    print('daily scores', json.dumps(daily_scores))
    print('days with curves', len(days), 'daily rows', len(dd))


if __name__ == '__main__':
    main()
