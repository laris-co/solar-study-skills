"""battery_grid.py: battery size x panel count grid on your real 5-minute data, write web/data/battery.json.

For every (panel count, battery size) it replays every uncapped day, 5 minutes at a time:
  surplus solar -> battery (until full) -> left over (exported, or wasted under zero export)
  house deficit  <- battery (until empty) <- grid import
Assumptions (site.json "battery"): usable depth, round-trip efficiency, charge/discharge C-rate per pack.
Extra panels = same direction as today's, output scaled by panels/panels_now, AC limit scaled too (no new shading).
Days whose export was blocked (PV pinned to the house load) are skipped: they show what was produced, not what the
panels could have produced.
Energy units only (kWh). Usage: python3 scripts/battery_grid.py examples/site.json
"""
import csv, json, datetime as dt
from collections import defaultdict
from pathlib import Path

import sys
CFG = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'examples/site.json'))
B, ARR = CFG['battery'], CFG['array']
SRC = Path(CFG['data']['five_min_csv'])
OUT = Path(CFG['out_dir']); OUT.mkdir(parents=True, exist_ok=True)
PANELS_NOW, PANEL_W, AC_NOW = ARR['panels'], ARR['panel_w'], ARR['inverter_ac_kw']
PANELS = B['panels']
BATTERIES = B['sizes_kwh']
PACK = B['pack_kwh']
DOD, RTE, C_RATE = B['dod'], B['round_trip'], B['c_rate']
SKIP = (dt.date(2099, 1, 1), dt.date(2099, 1, 1))     # put a known bad range here if you have one
CAP_SHARE = 0.30                          # drop any day whose export was blocked (solar pinned to the load)
STEP = 5 / 60                             # hours


def load():
    rows = defaultdict(list)
    for r in csv.DictReader(open(SRC)):
        if not r['pv_kw'] or not r['use_kw']:
            continue
        ts = dt.datetime.strptime(r['ts'], '%Y-%m-%d %H:%M')
        if SKIP[0] <= ts.date() <= SKIP[1]:
            continue
        rows[ts.date()].append((ts, float(r['pv_kw']), float(r['use_kw']), float(r.get('grid_export_kw') or 0)))
    keep = {}
    for day, rr in rows.items():
        mid = [x for x in rr if 10 <= x[0].hour < 15 and x[1] > 0.3]
        capped = sum(1 for x in mid if abs(x[1] - x[2]) < 0.1 and x[3] < 0.05)
        if mid and capped / len(mid) >= CAP_SHARE:
            continue
        keep[day] = [x[:3] for x in rr]
    return dict(sorted(keep.items()))


def simulate(days, panels, kwh):
    scale = panels / PANELS_NOW
    usable = kwh * DOD
    pmax = max(kwh / PACK, 1) * PACK * C_RATE if kwh else 0
    eta = RTE ** 0.5
    soc = usable * 0.5
    tot = defaultdict(float)
    monthly = defaultdict(lambda: defaultdict(float))
    offgrid_days = 0
    soc_dawn = []
    for day, rows in days.items():
        imp_day = 0.0
        for ts, pv, use in rows:
            pv = min(pv * scale, AC_NOW * scale)
            net = pv - use
            if net >= 0:
                ch = min(net, pmax, (usable - soc) / eta / STEP) if usable else 0
                soc += ch * eta * STEP
                exp = net - ch
                imp = 0
            else:
                dis = min(-net, pmax, soc * eta / STEP) if usable else 0
                soc -= dis / eta * STEP
                imp = -net - dis
                exp = 0
            e = {'pv': pv * STEP, 'use': use * STEP, 'imp': imp * STEP, 'exp': exp * STEP}
            for k, v in e.items():
                tot[k] += v
                monthly[day.strftime('%Y-%m')][k] += v
            imp_day += imp * STEP
            if ts.hour == 6 and ts.minute == 0:
                soc_dawn.append(soc / usable if usable else 0)
        if imp_day < 0.05:
            offgrid_days += 1
    n = len(days)
    k = 365 / n
    self_suff = 1 - tot['imp'] / tot['use']
    return {
        'panels': panels, 'kwp': round(panels * PANEL_W / 1000, 2), 'battery': kwh, 'packs': round(kwh / PACK, 2),
        'pv_year': round(tot['pv'] * k), 'use_year': round(tot['use'] * k),
        'buy_year': round(tot['imp'] * k), 'sell_year': round(tot['exp'] * k),
        'self_sufficiency': round(self_suff * 100, 1),
        'offgrid_days_pct': round(offgrid_days / n * 100, 1),
        'empty_at_dawn_pct': round(sum(1 for s in soc_dawn if s < 0.05) / max(len(soc_dawn), 1) * 100, 1),
        'monthly': {m: {kk: round(vv, 1) for kk, vv in v.items()} for m, v in sorted(monthly.items())},
    }


def main():
    days = load()
    n = len(days)
    night = []
    for day, rows in days.items():
        night.append(sum(u * STEP for ts, pv, u in rows if pv < 0.05))
    night.sort()
    use_day = sorted(sum(u * STEP for _, _, u in r) for r in days.values())
    results = []
    for p in PANELS:
        for b in BATTERIES:
            results.append(simulate(days, p, b))
            print(p, b, results[-1]['self_sufficiency'], results[-1]['offgrid_days_pct'], flush=True)
    base = next(r for r in results if r['panels'] == PANELS_NOW and r['battery'] == 0)
    for r in results:
        r['buy_less_than_now'] = base['buy_year'] - r['buy_year']
    out = {'assumptions': {'dod': DOD, 'rte': RTE, 'c_rate': C_RATE, 'pack_kwh': PACK, 'cap_share': CAP_SHARE,
                           'panel_w': PANEL_W, 'panels_now': PANELS_NOW, 'skip': [d.isoformat() for d in SKIP], 'days': n,
                           'from': min(days).isoformat(), 'to': max(days).isoformat()},
           'house': {'use_day_median': round(use_day[n // 2], 1), 'use_day_p90': round(use_day[int(n * .9)], 1),
                     'night_median': round(night[n // 2], 1), 'night_p90': round(night[int(n * .9)], 1)},
           'results': results}
    prof = defaultdict(lambda: defaultdict(list))
    for day, rows in days.items():
        s_ = 'hot' if day.month in (3, 4, 5) else 'rain' if day.month in (6, 7, 8, 9, 10) else 'cool'
        for ts, pv, u in rows:
            for k in (s_, 'all'):
                prof[k][('u', ts.hour)].append(u); prof[k][('p', ts.hour)].append(pv)
    mean = lambda a: round(sum(a) / len(a), 3) if a else 0
    out['profile'] = {k: {'use': [mean(v[('u', h)]) for h in range(24)], 'pv': [mean(v[('p', h)]) for h in range(24)]} for k, v in prof.items()}
    json.dump(out, open(OUT / 'battery.json', 'w'), separators=(',', ':'))
    print('house', out['house'])


if __name__ == '__main__':
    main()
