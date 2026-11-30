#!/usr/bin/env python3
"""Make a synthetic 5-minute inverter CSV for testing (no real house data).

Columns: ts,pv_kw,use_kw,self_use_kw,grid_export_kw   (local time, kW averages per 5 minutes)
- PV: clear-sky bell for a south-ish roof scaled to KWP, times a random daily cloud factor, clipped at AC_MAX.
- Use: always-on base load + an evening peak + a midday AC bump in the hot months.
- The last 20 days are "export blocked": PV is throttled to the house load (this is what zero-export inverters do),
  so the capped-day detector has something to find.

Usage: python3 make_synthetic.py --days 200 --kwp 5.8 --out examples/synthetic_5min.csv
"""
import argparse, csv, datetime as dt, math, random


def sun_alt(day: dt.date, minute: int, lat: float = 19.0, lon: float = 99.0, tz: float = 7.0) -> float:
    """Low-precision solar altitude (degrees); enough for synthetic data."""
    n = day.timetuple().tm_yday
    decl = 23.44 * math.sin(math.radians(360 / 365 * (n - 81)))
    b = math.radians(360 / 364 * (n - 81))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    solar_min = minute + eot + 4 * (lon - 15 * tz)
    ha = solar_min / 4 - 180
    la, de, h = map(math.radians, (lat, decl, ha))
    return math.degrees(math.asin(math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(h)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=200)
    ap.add_argument('--kwp', type=float, default=5.8)
    ap.add_argument('--ac', type=float, default=5.5)
    ap.add_argument('--start', default='2025-06-01')
    ap.add_argument('--blocked-days', type=int, default=20)
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--out', default='examples/synthetic_5min.csv')
    a = ap.parse_args()
    random.seed(a.seed)
    start = dt.date.fromisoformat(a.start)
    with open(a.out, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['ts', 'pv_kw', 'use_kw', 'self_use_kw', 'grid_export_kw'])
        for d in range(a.days):
            day = start + dt.timedelta(d)
            cloud = random.choice([1.0, 0.95, 0.9, 0.8, 0.6, 0.35])
            hot = day.month in (3, 4, 5)
            blocked = d >= a.days - a.blocked_days
            for m in range(0, 1440, 5):
                alt = sun_alt(day, m + 2.5)
                pv = 0.0 if alt <= 0 else a.kwp * 0.85 * math.sin(math.radians(alt)) ** 1.2 * cloud
                pv *= random.uniform(0.9, 1.05)
                pv = max(0.0, min(pv, a.ac))
                h = m / 60
                use = 0.8 + 0.6 * math.exp(-((h - 21) / 2.0) ** 2) + (0.7 if hot and 11 <= h <= 17 else 0.2 if 10 <= h <= 16 else 0)
                use += random.uniform(-0.1, 0.25)
                if blocked:
                    pv = min(pv, use)          # zero export: inverter throttles PV to the load
                self_use = min(pv, use)
                export = max(0.0, pv - use)
                w.writerow([f'{day} {m // 60:02d}:{m % 60:02d}', f'{pv:.3f}', f'{use:.3f}', f'{self_use:.3f}', f'{export:.3f}'])
    print(f'wrote {a.days} days x 288 rows -> {a.out}')


if __name__ == '__main__':
    main()
