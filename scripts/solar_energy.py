#!/usr/bin/env python3
"""solar_energy.py: query-first energy tool for one house's 5-minute inverter data (no dependencies).

Input CSV columns: ts,pv_kw,use_kw,self_use_kw,grid_export_kw  (local time, kW averages per 5 minutes).
kWh in one row = kW / 12.  grid import (IN) = use - self_use.  Identity checked: use = pv + IN - OUT.

Commands
  day DATE [--step 5|15|30|60]                 hour-by-hour (or finer) for one day
  between "FROM HH:MM" "TO HH:MM"              totals for any window (e.g. a night)
  range FROM TO [--by day|month|hour]          totals grouped
  meter [FROM] [TO] [--by month|day|hour]      IN / OUT / use = pv + IN - OUT check
  base [FROM] [TO]                             always-on load = lowest 30-min average 22:00-06:00 each night
  capped [FROM] [TO]                           days whose export was blocked (PV pinned to the load)
  spare [FROM] [TO] [--monthly] [--load KW --hours H]   spare solar per hour; best time to run a load
  battery-month [FROM] [TO] --kwh 16 [--kwp-now 5.8 --kwp 9.9] [--ac 5.5]   run a battery through every day
  site-data SITE.json [--private]              write battery_month.json + hours.json for the web pages

Rules this tool enforces (see skills/solar-query/SKILL.md):
  - every number printed comes with its window and how many readings it covered
  - capped (zero-export) days are flagged and never used as "what the panels can make"
  - energy units only (kWh, kW); no currency
"""
import argparse, csv, datetime as dt, sqlite3, sys
from pathlib import Path

CAP_SHARE = 0.30      # a day is "capped" when >= 30 % of its 10:00-14:59 sunny readings have PV == use and no export


def load(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE five(ts TEXT, day TEXT, hh INT, mm INT, pv REAL, use REAL, self REAL, export REAL, buy REAL)')
    rows = []
    for r in csv.DictReader(open(path)):
        f = lambda k: float(r[k]) if r.get(k) not in (None, '') else None
        pv, use, self_ = f('pv_kw'), f('use_kw'), f('self_use_kw')
        exp = f('grid_export_kw')
        if exp is None and pv is not None and self_ is not None:
            exp = max(0.0, pv - self_)
        buy = None if use is None or self_ is None else max(0.0, use - self_)
        ts = r['ts']
        rows.append((ts, ts[:10], int(ts[11:13]), int(ts[14:16]), pv, use, self_, exp, buy))
    db.executemany('INSERT INTO five VALUES (?,?,?,?,?,?,?,?,?)', rows)
    db.execute('CREATE INDEX i ON five(day)')
    return db


def table(head, rows):
    cells = [[f'{v:.2f}' if isinstance(v, float) else ('-' if v is None else str(v)) for v in r] for r in rows]
    w = [max([len(h)] + [len(c[i]) for c in cells]) for i, h in enumerate(head)]
    print('  '.join(h.rjust(w[i]) if i else h.ljust(w[i]) for i, h in enumerate(head)))
    for c in cells:
        print('  '.join(v.rjust(w[i]) if i else v.ljust(w[i]) for i, v in enumerate(c)))


SUMS = 'ROUND(SUM(pv)/12,2), ROUND(SUM(use)/12,2), ROUND(SUM(self)/12,2), ROUND(SUM(export)/12,2), ROUND(SUM(buy)/12,2)'
HEAD = ['pv kWh', 'use kWh', 'self kWh', 'out kWh', 'in kWh']


def is_capped(db, day) -> bool:
    r = db.execute("""SELECT SUM(CASE WHEN pv>0.3 AND ABS(pv-use)<0.1 AND export<0.05 THEN 1 ELSE 0 END),
                             SUM(CASE WHEN pv>0.3 THEN 1 ELSE 0 END) FROM five WHERE day=? AND hh BETWEEN 10 AND 14""", (day,)).fetchone()
    return bool(r[1]) and r[0] / r[1] >= CAP_SHARE


def days(db, a):
    return [r[0] for r in db.execute('SELECT day FROM five WHERE day BETWEEN ? AND ? GROUP BY day HAVING COUNT(*)>=240 ORDER BY day',
                                     (a.start or '0000', a.end or '9999'))]


def cmd_day(db, a):
    s = a.step
    rows = db.execute(f"SELECT printf('%02d:%02d',hh,(mm/{s})*{s}), {SUMS}, ROUND(MAX(pv),2), ROUND(MIN(use),2) FROM five "
                      f"WHERE day=? GROUP BY hh, mm/{s} ORDER BY hh, mm/{s}", (a.date,)).fetchall()
    table(['time'] + HEAD + ['max pv kW', 'min use kW'], rows)
    t = db.execute(f'SELECT {SUMS}, COUNT(*) FROM five WHERE day=?', (a.date,)).fetchone()
    print(f'\n{a.date}: pv {t[0]} · use {t[1]} · self {t[2]} · out {t[3]} · in {t[4]} kWh ({t[5]} of 288 readings)'
          + ('  [CAPPED: export blocked]' if is_capped(db, a.date) else ''))


def cmd_between(db, a):
    r = db.execute(f'SELECT {SUMS}, ROUND(MIN(use),2), ROUND(AVG(use),2), ROUND(MAX(use),2), COUNT(*) FROM five WHERE ts>=? AND ts<?',
                   (a.start, a.end)).fetchone()
    hrs = (dt.datetime.fromisoformat(a.end) - dt.datetime.fromisoformat(a.start)).total_seconds() / 3600
    print(f'{a.start} -> {a.end} ({hrs:.2f} h, {r[8]} readings, expected {int(hrs*12)})')
    print(f'  used {r[1]} kWh (min {r[5]} · avg {r[6]} · max {r[7]} kW) · pv {r[0]} · in {r[4]} · out {r[3]}')


def cmd_range(db, a):
    key = {'day': 'day', 'month': 'substr(day,1,7)', 'hour': "printf('%02d:00',hh)"}[a.by]
    rows = db.execute(f'SELECT {key} k, {SUMS}, COUNT(*) FROM five WHERE day BETWEEN ? AND ? GROUP BY k ORDER BY k',
                      (a.start, a.end)).fetchall()
    table([a.by] + HEAD + ['n'], rows)


def cmd_meter(db, a):
    key = {'day': 'day', 'month': 'substr(day,1,7)', 'hour': "printf('%02d:00',hh)"}[a.by]
    rows = db.execute(f"""SELECT {key} k, ROUND(SUM(pv)/12,2), ROUND(SUM(buy)/12,2), ROUND(SUM(export)/12,2), ROUND(SUM(use)/12,2),
                              ROUND((SUM(pv)+SUM(buy)-SUM(export))/12,2) FROM five WHERE day BETWEEN ? AND ? GROUP BY k ORDER BY k""",
                      (a.start or '0000', a.end or '9999')).fetchall()
    table([a.by, 'pv', 'IN', 'OUT', 'use', 'pv+IN-OUT'], rows)
    t = [sum(r[i] for r in rows) for i in range(1, 6)]
    print(f'\nTOTAL pv {t[0]:.1f} · IN {t[1]:.1f} · OUT {t[2]:.1f} · use {t[3]:.1f} (identity gap {t[3]-t[4]:+.2f} kWh)')


def cmd_base(db, a):
    out = []
    for d in days(db, a):
        n = (dt.date.fromisoformat(d) + dt.timedelta(1)).isoformat()
        v = [r[0] for r in db.execute('SELECT use FROM five WHERE ts>=? AND ts<? ORDER BY ts', (d + ' 22:00', n + ' 06:00'))]
        if len(v) >= 60:
            lo = min(sum(v[i:i + 6]) / 6 for i in range(len(v) - 5))
            out.append((d, round(lo, 2), round(lo * 24, 1)))
    if out:
        s = sorted(r[1] for r in out)
        print(f'always-on load over {len(out)} nights: median {s[len(s)//2]} kW (= {s[len(s)//2]*24:.1f} kWh/day), lowest {s[0]}, highest {s[-1]}')


def cmd_capped(db, a):
    ds = days(db, a)
    c = [d for d in ds if is_capped(db, d)]
    print(f'{len(c)} of {len(ds)} days have export blocked (PV pinned to the house load):')
    for d in c:
        print('  ', d)


def day_hours(db, day, f=1.0, ac=None):
    """(spare_kw[h], buy_kw[h]) for one day; f scales PV (more panels); ac caps it. None for capped days."""
    if is_capped(db, day):
        return None, None
    rows = db.execute('SELECT hh, pv, use FROM five WHERE day=?', (day,)).fetchall()
    sp, by, n = [0.0] * 24, [0.0] * 24, [0] * 24
    for h, pv, use in rows:
        if pv is None or use is None:
            continue
        p = pv * f
        if ac:
            p = min(p, ac)
        sp[h] += max(0.0, p - use); by[h] += max(0.0, use - p); n[h] += 1
    return [sp[h] / n[h] if n[h] else 0.0 for h in range(24)], [by[h] / n[h] if n[h] else 0.0 for h in range(24)]


def cmd_spare(db, a):
    per = [(d, day_hours(db, d)[0]) for d in days(db, a)]
    per = [(d, s) for d, s in per if s]
    if not per:
        print('no uncapped days'); return
    if a.monthly:
        mo = {}
        for d, s in per:
            mo.setdefault(d[:7], []).append(s)
        table(['month'] + [f'{h:02d}' for h in range(7, 18)] + ['kWh/day', 'days'],
              [[m] + [round(sum(x[h] for x in v) / len(v), 2) for h in range(7, 18)] + [round(sum(sum(x) for x in v) / len(v), 1), len(v)]
               for m, v in sorted(mo.items())])
        return
    n = len(per)
    table(['hour', 'avg spare kW'], [(f'{h:02d}:00', round(sum(s[h] for _, s in per) / n, 2)) for h in range(6, 19)])
    print(f'\n{n} uncapped days: spare {sum(sum(s) for _, s in per)/n:.1f} kWh/day')
    if a.load:
        H = int(round(a.hours)); best = []
        for d, s in per:
            best.append(max((sum(min(a.load, s[h]) for h in range(h0, h0 + H)), h0) for h0 in range(6, 19 - H + 1)))
        c = sorted(b[0] for b in best)
        print(f'{a.load} kW for {H} h: median {c[n//2]:.1f} of {a.load*H:.1f} kWh from spare solar; '
              f'most common best start {max(set(b[1] for b in best), key=[b[1] for b in best].count):02d}:00')


def cmd_battery_month(db, a):
    usable, eta, pmax = a.kwh * 0.9, 0.92 ** .5, max(a.kwh * 0.5, 1e-9)
    f = (a.kwp or a.kwp_now) / a.kwp_now
    ac = a.ac * f if a.kwp else a.ac
    soc, months, skipped, prev = usable / 2, {}, 0, None
    for d in days(db, a):
        sp, buy = day_hours(db, d, f, ac)
        if sp is None:
            skipped += 1; prev = None; continue
        if prev and (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev)).days > 1:
            soc = usable / 2
        prev = d
        m = months.setdefault(d[:7], {'n': 0, 'ch': 0, 'gave': 0, 'still': 0, 'full': 0})
        m['n'] += 1; peak = soc
        for h in range(24):
            net = sp[h] - buy[h]
            if net > 0 and usable:
                c = min(net, pmax, (usable - soc) / eta); soc += c * eta; m['ch'] += c
            elif net < 0:
                x = min(-net, pmax, soc * eta) if usable else 0; soc -= x / eta; m['gave'] += x; m['still'] += -net - x
            if 9 <= h <= 17:
                peak = max(peak, soc)
        if usable and peak >= usable - .05:
            m['full'] += 1
    table(['month', 'days', 'charged kWh/d', 'full days', 'gave house kWh/d', 'still bought kWh/d'],
          [(k, v['n'], round(v['ch'] / v['n'], 1), v['full'], round(v['gave'] / v['n'], 1), round(v['still'] / v['n'], 1))
           for k, v in sorted(months.items())])
    N = sum(v['n'] for v in months.values())
    if N:
        print(f"\n{a.kwh:g} kWh pack ({usable:.1f} usable), PV x{f:.2f} (AC cap {ac:g} kW), {N} days: "
              f"charged {sum(v['ch'] for v in months.values())/N:.1f} · still bought {sum(v['still'] for v in months.values())/N:.1f} kWh/day"
              f" · skipped {skipped} capped days")


def battery_months(db, kwh, f=1.0, ac=5.5):
    usable, eta, pmax = kwh * 0.9, 0.92 ** .5, max(kwh * 0.5, 1e-9)
    soc, months, prev = usable / 2, {}, None
    for d in [r[0] for r in db.execute('SELECT day FROM five GROUP BY day HAVING COUNT(*)>=240 ORDER BY day')]:
        sp, buy = day_hours(db, d, f, ac)
        if sp is None:
            prev = None; continue
        if prev and (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev)).days > 1:
            soc = usable / 2
        prev = d
        m = months.setdefault(d[:7], {'days': 0, 'charged': 0, 'gave': 0, 'still': 0, 'full': 0, 'lasted': 0, 'peaks': []})
        m['days'] += 1; peak = soc
        for h in range(24):
            net = sp[h] - buy[h]
            if net > 0 and usable:
                c = min(net, pmax, (usable - soc) / eta); soc += c * eta; m['charged'] += c
            elif net < 0:
                x = min(-net, pmax, soc * eta) if usable else 0; soc -= x / eta; m['gave'] += x; m['still'] += -net - x
            if 9 <= h <= 17:
                peak = max(peak, soc)
        m['peaks'].append(peak)
        if usable and peak >= usable - .05: m['full'] += 1
        if soc > .01: m['lasted'] += 1
    out = []
    for k, m in sorted(months.items()):
        n = m['days']
        out.append({'month': k, 'days': n, 'charged': round(m['charged'] / n, 2), 'full_days': m['full'],
                    'peak_pct': round(sorted(m['peaks'])[n // 2] / usable * 100) if usable else 0,
                    'gave': round(m['gave'] / n, 2), 'still': round(m['still'] / n, 2),
                    'without': round((m['gave'] + m['still']) / n, 2), 'lasted': m['lasted'], 'source': ['measured']})
    return {'kwh': kwh, 'usable': usable, 'months': out}


def cmd_site_data(db, a):
    """Write <out>/battery_month.json and <out>/hours.json for the web pages.
    --private: replace each day's hourly house use by that month's average (hides daily routine on public sites)."""
    import json
    cfg = json.load(open(a.site)); out = Path(cfg['out_dir']); out.mkdir(parents=True, exist_ok=True)
    ac = cfg['array']['inverter_ac_kw']
    bm = {str(int(k)): battery_months(db, k, 1.0, ac) for k in cfg['battery']['sizes_kwh'] if k}
    json.dump(bm, open(out / 'battery_month.json', 'w'), separators=(',', ':'))
    hours = []
    for d in [r[0] for r in db.execute('SELECT day FROM five GROUP BY day HAVING COUNT(*)>=240 ORDER BY day')]:
        if is_capped(db, d):
            continue
        r = dict((h, (p, u)) for h, p, u in db.execute('SELECT hh, AVG(pv), AVG(use) FROM five WHERE day=? GROUP BY hh', (d,)))
        hours.append({'d': d, 'pv': [round(r.get(h, (0, 0))[0] or 0, 3) for h in range(24)],
                      'use': [round(r.get(h, (0, 0))[1] or 0, 3) for h in range(24)], 's': 'measured'})
    if a.private:
        acc = {}
        for x in hours:
            s_, n = acc.setdefault(x['d'][:7], [[0.0] * 24, 0])
            acc[x['d'][:7]] = [[s_[i] + x['use'][i] for i in range(24)], n + 1]
        for x in hours:
            s_, n = acc[x['d'][:7]]; x['use'] = [round(v / n, 3) for v in s_]
    kwp = cfg['array']['panels'] * cfg['array']['panel_w'] / 1000
    json.dump({'kwp_now': kwp, 'ac_now': ac, 'panel_w': cfg['array']['panel_w'], 'days': hours}, open(out / 'hours.json', 'w'), separators=(',', ':'))
    print(f'wrote battery_month.json ({len(bm)} sizes) and hours.json ({len(hours)} days{", monthly-average use" if a.private else ""}) -> {out}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--csv', default='examples/synthetic_5min.csv')
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('day'); x.add_argument('date'); x.add_argument('--step', type=int, default=60, choices=[5, 15, 30, 60])
    x = s.add_parser('between'); x.add_argument('start'); x.add_argument('end')
    x = s.add_parser('range'); x.add_argument('start'); x.add_argument('end'); x.add_argument('--by', default='day', choices=['day', 'month', 'hour'])
    for name in ('meter', 'base', 'capped', 'spare', 'battery-month'):
        x = s.add_parser(name); x.add_argument('start', nargs='?'); x.add_argument('end', nargs='?')
        if name == 'meter': x.add_argument('--by', default='month', choices=['day', 'month', 'hour'])
        if name == 'spare':
            x.add_argument('--monthly', action='store_true'); x.add_argument('--load', type=float); x.add_argument('--hours', type=float, default=2)
        if name == 'battery-month':
            x.add_argument('--kwh', type=float, default=16); x.add_argument('--kwp-now', type=float, default=5.8)
            x.add_argument('--kwp', type=float); x.add_argument('--ac', type=float, default=5.5)
    x = s.add_parser('site-data'); x.add_argument('site'); x.add_argument('--private', action='store_true')
    a = p.parse_args()
    db = load(a.csv)
    {'day': cmd_day, 'between': cmd_between, 'range': cmd_range, 'meter': cmd_meter, 'base': cmd_base, 'capped': cmd_capped,
     'spare': cmd_spare, 'battery-month': cmd_battery_month, 'site-data': cmd_site_data}[a.cmd](db, a)


if __name__ == '__main__':
    main()
