#!/usr/bin/env python3
"""Interactive panel + battery simulator for one house (stdlib only).

Same model as the "how power flows in one day" picture on the battery page, so the terminal and the web
give the same numbers:
  * a typical day of a month = the hour-by-hour mean of every day in that month of hours.json
  * PV scales with panel count (panels x panel_w / kwp_now), then is clipped at the inverter AC limit
  * solar feeds the house first, the rest charges the battery (max 0.5C, one-way efficiency sqrt(0.92)),
    whatever the battery cannot take is surplus (export or wasted, depending on the meter)
  * at night the battery feeds the house (same limits), the rest is bought from the grid
  * the day is run 4 times and the 4th is reported, so the battery starts where a real day would

Energy units only (kW, kWh). Each day in hours.json may carry "s": measured / model (PV modelled, e.g. on
zero-export days when the inverter was throttled) / daily+shape (only a daily total existed); the output says the mix. hours.json comes from `solar_energy.py site-data` (or the owner's own export):
  {"kwp_now": 5.8, "ac_now": 5.5, "panel_w": 580, "days": [{"d": "2025-10-01", "pv": [24 kW], "use": [24 kW]}, ...]}

Usage:
  solar_sim.py HOURS.json                                  # interactive prompt (type `help`)
  solar_sim.py HOURS.json --panels 17 --kwh 16 --month 2025-10 --hour 12     # one picture
  solar_sim.py HOURS.json --panels 17 --kwh 16 --month 2025-10 --table      # 24-hour table
  solar_sim.py HOURS.json --grid 10,14,17 --kwhs 0,16,32 --month 2025-10    # compare setups
  solar_sim.py HOURS.json --year --panels 17 --kwh 16                       # every month
  solar_sim.py HOURS.json --html sim.html                  # self-contained web simulator (data inlined)
Add --json to any non-interactive mode for machine-readable output.
"""
import argparse, json, math, os, shlex, sys, time
from collections import Counter

ETA_RT = 0.92          # battery round trip
C_RATE = 0.5           # max charge/discharge power = 0.5 x capacity


def load(path):
    with open(path) as f:
        h = json.load(f)
    for k in ('kwp_now', 'panel_w', 'days'):
        if k not in h:
            sys.exit(f'{path}: missing "{k}" (expected the hours.json written by solar_energy.py site-data)')
    h.setdefault('ac_now', h['kwp_now'])
    return h


def months_of(h):
    return sorted({d['d'][:7] for d in h['days']})


def typical(h, month, measured_only=False):
    ds = [d for d in h['days'] if d['d'].startswith(month) and (not measured_only or d.get('s', 'measured') == 'measured')]
    n = len(ds) or 1
    return {'pv': [sum(d['pv'][i] for d in ds) / n for i in range(24)],
            'use': [sum(d['use'][i] for d in ds) / n for i in range(24)], 'n': len(ds),
            'src': ', '.join(f'{v} {k}' for k, v in sorted(Counter(d.get('s', 'measured') for d in ds).items()))}


def simulate(h, month, panels, kwh, ac, dod=90, measured_only=False):
    T = typical(h, month, measured_only)
    f = panels * h['panel_w'] / 1000 / h['kwp_now']
    usable, eta, pmax = kwh * dod / 100, math.sqrt(ETA_RT), max(kwh * C_RATE, 1e-9)
    soc, H = usable / 2, []
    for rep in range(4):
        for i in range(24):
            pv, u = min(T['pv'][i] * f, ac), T['use'][i]
            r = dict(hour=i, pv=pv, use=u, to_house=min(pv, u), to_bat=0.0, from_bat=0.0, buy=0.0, extra=0.0)
            if pv > u:
                c = min(pv - u, pmax, (usable - soc) / eta) if usable else 0.0
                soc += c * eta; r['to_bat'] = c; r['extra'] = pv - u - c
            else:
                x = min(u - pv, pmax, soc * eta) if usable else 0.0
                soc -= x / eta; r['from_bat'] = x; r['buy'] = u - pv - x
            r['soc'] = soc; r['pct'] = soc / usable if usable else 0.0
            if rep == 3:
                H.append(r)
    day = {k: sum(r[k] for r in H) for k in ('pv', 'use', 'to_house', 'to_bat', 'from_bat', 'buy', 'extra')}
    day['full'] = any(r['pct'] > .98 for r in H)
    day['empty_at'] = next((r['hour'] for r in H if usable and r['hour'] >= 12 and r['pct'] < .02), None)
    return {'month': month, 'days': T['n'], 'src': T['src'], 'panels': panels, 'kwp': panels * h['panel_w'] / 1000, 'kwh': kwh,
            'usable': usable, 'ac': ac, 'hours': H, 'day': day, 'sun': T['pv']}


# ---------------------------------------------------------------- terminal drawing
COLOR = sys.stdout.isatty() and os.environ.get('NO_COLOR') is None
def c(code, s): return f'\033[{code}m{s}\033[0m' if COLOR else s
Y, G, R, B, D = '1;33', '1;32', '1;31', '1;34', '2'


def bar(frac, width=20):
    n = round(max(0, min(1, frac)) * width)
    col = G if frac > .95 else ('32' if frac > .2 else R)
    return c(col, '█' * n) + c(D, '░' * (width - n))


def flow(kw, col, label):
    if kw < 0.02:
        return c(D, f'  ·  {label:<28}  0.0 kW')
    w = min(12, 1 + round(kw * 2))
    return c(col, f'  {"━" * w + "▶":<14}{label:<16}{kw:4.1f} kW')


def picture(s, hour):
    r, d = s['hours'][hour], s['day']
    sun = c(Y, f'☀ sun  {r["pv"]:.1f} kW from the panels') if s['sun'][hour] > .02 else c(D, '☾ night, panels make nothing')
    rows = math.ceil(s['panels'] / 10)
    panels = [' '.join(['▦'] * min(10, s['panels'] - k * 10)) for k in range(rows)]
    out = [c('1', f'{s["month"]} typical day · {hour:02d}:00'), c(D, f'  from {s["days"]} days: {s["src"]}'), '', '  ' + sun, '']
    out += ['  ' + c(B, p) for p in panels]
    out += [c(D, f'  {s["panels"]} x panel = {s["kwp"]:.2f} kWp · inverter {s["ac"]:g} kW'), '']
    out += [flow(r['to_house'], Y, 'panels → house'), flow(r['to_bat'], G, 'panels → battery'),
            flow(r['from_bat'], G, 'battery → house'), flow(r['buy'], R, 'grid → house'),
            flow(r['extra'], '1;35', 'surplus (no room)'), '']
    if s['usable']:
        out.append(f'  battery {s["kwh"]:g} kWh (usable {s["usable"]:.1f})  [{bar(r["pct"])}] {r["pct"] * 100:3.0f}%')
    else:
        out.append(c(D, '  no battery'))
    out.append(f'  house uses {r["use"]:.1f} kW now')
    out += ['', summary(s)]
    return '\n'.join(out)


def summary(s):
    d = s['day']
    full = c(G, 'fills') if d['full'] else 'does not fill'
    empty = f' · empty at {d["empty_at"]:02d}:00' if d['empty_at'] is not None else ''
    return (f'  day: panels {c(Y, f"{d["pv"]:.1f}")} kWh · battery gave {c(G, f"{d["from_bat"]:.1f}")} · '
            f'bought {c(R, f"{d["buy"]:.1f}")} · surplus {d["extra"]:.1f} · used {d["use"]:.1f} kWh · '
            f'battery {full}{empty}' if s['usable'] else
            f'  day: panels {c(Y, f"{d["pv"]:.1f}")} kWh · bought {c(R, f"{d["buy"]:.1f}")} · '
            f'surplus {d["extra"]:.1f} · used {d["use"]:.1f} kWh')


def table(s):
    out = [f'{s["month"]} ({s["src"]}) · {s["panels"]} panels {s["kwp"]:.2f} kWp · battery {s["kwh"]:g} kWh · inverter {s["ac"]:g} kW',
           ' hour   pv   use  →house →batt batt→  buy  surplus  batt%']
    for r in s['hours']:
        out.append(f'  {r["hour"]:02d}  {r["pv"]:4.1f}  {r["use"]:4.1f}  {r["to_house"]:5.1f} {r["to_bat"]:5.1f} '
                   f'{r["from_bat"]:5.1f} {r["buy"]:4.1f}  {r["extra"]:5.1f}   {r["pct"] * 100:4.0f}  {bar(r["pct"], 10)}')
    out.append(summary(s))
    return '\n'.join(out)


def compare(h, month, panel_list, kwh_list, ac, dod):
    out = [f'{month} typical day: kWh bought from the grid (battery full? *)', ' panels kWp   ' +
           ''.join(f'{("no batt" if k == 0 else f"{k:g} kWh"):>10}' for k in kwh_list)]
    rows = []
    for p in panel_list:
        cells = []
        for k in kwh_list:
            s = simulate(h, month, p, k, ac, dod)
            rows.append({'panels': p, 'kwh': k, **{x: round(v, 2) if isinstance(v, float) else v for x, v in s['day'].items()}})
            cells.append(f'{s["day"]["buy"]:8.1f}{"*" if s["day"]["full"] else " "} ')
        out.append(f' {p:4d} {p * h["panel_w"] / 1000:5.2f} ' + ''.join(cells))
    return '\n'.join(out), rows


def year(h, panels, kwh, ac, dod):
    out = [f'every month · {panels} panels · battery {kwh:g} kWh · inverter {ac:g} kW',
           ' month    days  panels  batt→house  bought  surplus  full']
    rows = []
    for m in months_of(h):
        s = simulate(h, m, panels, kwh, ac, dod)
        d = s['day']
        rows.append({'month': m, 'days': s['days'], **{x: round(v, 2) if isinstance(v, float) else v for x, v in d.items()}})
        out.append(f' {m}  {s["days"]:4d}  {d["pv"]:6.1f}  {d["from_bat"]:10.1f}  {d["buy"]:6.1f}  {d["extra"]:7.1f}  '
                   f'{"yes" if d["full"] else "no"}')
    return '\n'.join(out), rows


# ---------------------------------------------------------------- interactive prompt
HELP = """commands (any order, several per line: `panels 17 kwh 16 hour 12`):
  panels N      number of panels          kwh N     battery size (0 = none)
  ac N          inverter limit, kW        dod N     usable %, default 90
  month YYYY-MM which typical day         months    list months with data
  hour H        show that hour            next/prev step one hour (or just press Enter)
  play          animate the whole day     table     24-hour table
  compare P1,P2 K1,K2   grid of setups    year      every month for this setup
  json          last result as JSON       help · quit"""


def repl(h, st):
    ms = months_of(h)
    print(c('1', 'solar-sim'), f'· {len(h["days"])} days {ms[0]}..{ms[-1]} · now {st["panels"]} panels, {st["kwh"]:g} kWh battery. Type `help`.')
    print(picture(simulate(h, st['month'], st['panels'], st['kwh'], st['ac'], st['dod']), st['hour']))
    while True:
        try:
            line = input(c(D, '\nsim> ')).strip()
        except (EOFError, KeyboardInterrupt):
            print(); return
        toks = shlex.split(line) if line else ['next']
        show, i = 'picture', 0
        try:
            while i < len(toks):
                t = toks[i].lower(); i += 1
                if t in ('q', 'quit', 'exit'): return
                if t in ('help', '?'): print(HELP); show = None
                elif t in ('panels', 'kwh', 'ac', 'dod', 'hour', 'month'):
                    v = toks[i]; i += 1
                    if t == 'month':
                        if v not in ms: raise ValueError(f'no data for {v}; try `months`')
                        st[t] = v
                    else:
                        st[t] = int(v) if t in ('panels', 'hour', 'dod') else float(v)
                        if t == 'hour' and not 0 <= st['hour'] <= 23: raise ValueError('hour is 0..23')
                        if t == 'panels' and st['panels'] < 0: raise ValueError('panels >= 0')
                elif t in ('next', 'n'): st['hour'] = (st['hour'] + 1) % 24
                elif t in ('prev', 'p'): st['hour'] = (st['hour'] - 1) % 24
                elif t == 'months': print(' '.join(ms)); show = None
                elif t == 'table': show = 'table'
                elif t == 'year': show = 'year'
                elif t == 'json': show = 'json'
                elif t == 'play': show = 'play'
                elif t == 'compare':
                    st['cmp'] = ([int(x) for x in toks[i].split(',')], [float(x) for x in toks[i + 1].split(',')]); i += 2
                    show = 'compare'
                else: raise ValueError(f'unknown `{t}`; type help')
        except (ValueError, IndexError) as e:
            print(c(R, f'  {e}' if str(e) else '  missing value; type help')); continue
        if show is None: continue
        s = simulate(h, st['month'], st['panels'], st['kwh'], st['ac'], st['dod'])
        if show == 'picture': print(picture(s, st['hour']))
        elif show == 'table': print(table(s))
        elif show == 'year': print(year(h, st['panels'], st['kwh'], st['ac'], st['dod'])[0])
        elif show == 'compare': print(compare(h, st['month'], *st['cmp'], st['ac'], st['dod'])[0])
        elif show == 'json': print(json.dumps({k: v for k, v in s.items() if k != 'sun'}, default=lambda x: round(x, 3)))
        elif show == 'play':
            for hr in range(24):
                if COLOR: print('\033[2J\033[H', end='')
                print(picture(s, hr)); time.sleep(.35)
            st['hour'] = 23


# ---------------------------------------------------------------- standalone web page
HTML = r"""<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Solar + battery simulator</title>
<style>:root{--bg:#0b110e;--card:#0f1714;--line:#24362c;--fg:#e8efe8;--mut:#9fb0a4}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}main{max-width:1100px;margin:auto;padding:18px}
h1{font-size:22px;margin:0 0 4px}p{color:var(--mut);margin:0 0 12px}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:10px 0}
.ctl{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px 18px}.ctl label{display:flex;flex-direction:column;font-size:13px;color:var(--mut)}
.ctl b{color:var(--fg);font-size:16px}input[type=range]{accent-color:#ffc53d}select,button{background:#1c2a22;color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:6px 12px;font:inherit;cursor:pointer}
.row{display:flex;flex-wrap:wrap;gap:12px;align-items:center}.row input[type=range]{flex:1;min-width:160px}#svg{width:100%;height:auto;display:block}
table{border-collapse:collapse;font-size:13px;width:100%}td,th{padding:3px 6px;text-align:right;border-bottom:1px solid var(--line)}th{color:var(--mut);font-weight:600}
@keyframes dash{to{stroke-dashoffset:-40}}.fl{fill:none;stroke-dasharray:14 10;animation:dash 1s linear infinite;stroke-linecap:round}
@media (prefers-reduced-motion:reduce){.fl{animation:none}}.fstep{margin-left:8px;font-size:13px;color:#9fb0a4}.fstep select{margin-left:4px}</style>
<main><h1>Solar panels + battery: how power flows in one day</h1>
<p>Typical day of each month from the house's own meter data. Energy only (kW, kWh). Generated by solar_sim.py.</p>
<section class="card ctl">
<label>Panels <b id="o-panels"></b><input id="t-panels" type="range" min="0" max="40" step="1"></label>
<label>Battery, kWh <b id="o-kwh"></b><input id="t-kwh" type="range" min="0" max="64" step="1"></label>
<label>Inverter limit, kW <b id="o-ac"></b><input id="t-ac" type="range" min="2" max="20" step="0.5"></label>
<label>Usable battery % <b id="o-dod"></b><input id="t-dod" type="range" min="50" max="100" step="5"></label></section>
<section class="card"><div class="row"><b>Month</b><select id="f-month"></select><button id="f-play">Play the day</button><label class="fstep">step <select id="f-step"><option value="15">15 min</option><option value="20">20 min</option><option value="30">30 min</option><option value="60">1 h</option></select></label>
<input id="f-hour" type="range" min="0" max="1425" step="15" value="720"><b id="f-time"></b></div>
<svg id="svg" viewBox="0 0 1000 380" role="img" aria-label="Power flow between panels, battery, house and grid"></svg>
<div id="f-note" style="font-size:14px;color:var(--mut)"></div></section>
<section class="card"><b>Every month with this setup</b><div style="overflow:auto"><table id="yr"></table></div></section></main>
<script>const HR=__DATA__;
const $=id=>document.getElementById(id),val=id=>+$('t-'+id).value;
const init={panels:Math.round(HR.kwp_now*1000/HR.panel_w),kwh:16,ac:HR.ac_now,dod:90};
for(const k in init){$('t-'+k).value=init[k];}
const months=[...new Set(HR.days.map(d=>d.d.slice(0,7)))].sort();$('f-month').innerHTML=months.map(m=>`<option>${m}</option>`).join('');
const full=months.filter(m=>HR.days.filter(d=>d.d.startsWith(m)).length>=20);$('f-month').value=full.at(-1)||months.at(-1);
function typical(m){const ds=HR.days.filter(d=>d.d.startsWith(m)),n=ds.length||1;return{pv:[...Array(24)].map((_,h)=>ds.reduce((s,d)=>s+d.pv[h],0)/n),use:[...Array(24)].map((_,h)=>ds.reduce((s,d)=>s+d.use[h],0)/n),n:ds.length};}
function simulate(m){const T=typical(m),panels=val('panels'),kwh=val('kwh'),ac=val('ac'),dod=val('dod')/100;
  const f=panels*HR.panel_w/1000/HR.kwp_now,usable=kwh*dod,eta=Math.sqrt(.92),pmax=Math.max(kwh*.5,1e-9);let soc=usable/2;const H=[];
  for(let rep=0;rep<4;rep++)for(let h=0;h<24;h++){const pv=Math.min(T.pv[h]*f,ac),u=T.use[h];let toHouse=Math.min(pv,u),toBat=0,fromBat=0,buy=0,extra=0;
    if(pv>u){const c=usable?Math.min(pv-u,pmax,(usable-soc)/eta):0;soc+=c*eta;toBat=c;extra=pv-u-c;}else{const x=usable?Math.min(u-pv,pmax,soc*eta):0;soc-=x/eta;fromBat=x;buy=u-pv-x;}
    if(rep===3)H.push({pv,u,toHouse,toBat,fromBat,buy,extra,pct:usable?soc/usable:0});}
  const day=H.reduce((a,x)=>({pv:a.pv+x.pv,use:a.use+x.u,bat:a.bat+x.fromBat,buy:a.buy+x.buy,extra:a.extra+x.extra}),{pv:0,use:0,bat:0,buy:0,extra:0});
  return{H,T,panels,kwh,usable,day,full:H.some(x=>x.pct>.98)};}
const C={pv:'#ffc53d',bat:'#3fd17a',buy:'#ff6b4a',extra:'#8aa0ff'};let LB=[],K=1;
function arrow(x1,y1,x2,y2,kw,color,lx,ly){if(kw<0.05)return'';const w=Math.min(22,2+kw*5);LB.push({x:lx??(x1+x2)/2,y:ly??(y1+y2)/2,t:kw.toFixed(1)+' kW',color});
  return`<path class="fl" style="animation-delay:-${((performance.now()%1000)/1000).toFixed(3)}s" d="M${x1},${y1} C${(x1+x2)/2},${y1} ${(x1+x2)/2},${y2} ${x2},${y2}" stroke="${color}" stroke-width="${w}" opacity=".9"/>`;}
const labels=()=>LB.map(l=>`<rect x="${l.x-36*K}" y="${l.y-13*K}" width="${72*K}" height="${26*K}" rx="${13*K}" fill="#0f1714" stroke="${l.color}" stroke-width="1.5"/><text x="${l.x}" y="${l.y+5*K}" fill="${l.color}" font-size="${15*K}" font-weight="700" text-anchor="middle">${l.t}</text>`).join('');
function draw(){for(const k in init)$('o-'+k).textContent=$('t-'+k).value+(k==='panels'?` (${(val('panels')*HR.panel_w/1000).toFixed(2)} kWp)`:'');
  K=$('svg').clientWidth&&$('svg').clientWidth<700?1.8:1;LB=[];
  const S=simulate($('f-month').value),slot=+$('f-hour').value,h=Math.floor(slot/60),fr=(slot%60)/60,h2=(h+1)%24,mix=(a,b)=>a+(b-a)*fr,s={},{panels,kwh,usable,T}=S;for(const k in S.H[h])s[k]=mix(S.H[h][k],S.H[h2][k]);const tpv=mix(T.pv[h],T.pv[h2]),hhmm=String(h).padStart(2,'0')+':'+String(slot%60).padStart(2,'0');$('f-time').textContent=hhmm;
  const cols=Math.max(1,Math.min(10,panels)),rows=Math.ceil(panels/cols),pw=Math.min(26,190/cols),ph=pw*1.5;let pan='';
  for(let i=0;i<panels;i++){const c=i%cols,r=Math.floor(i/cols);pan+=`<rect x="${40+c*(pw+4)}" y="${150+r*(ph+5)}" width="${pw}" height="${ph}" rx="2" fill="#1b2f4d" stroke="#8fb3d9" stroke-width="1.2"/>`;}
  const bx=430,by=250,bw=150,bh=90,lvl=Math.max(0,Math.min(1,s.pct));
  const bat=`<rect x="${bx}" y="${by}" width="${bw}" height="${bh}" rx="10" fill="#0c120f" stroke="#cfe" stroke-width="3"/><rect x="${bx+bw}" y="${by+30}" width="10" height="30" rx="3" fill="#cfe"/>`+
    `<rect x="${bx+6}" y="${by+6}" width="${(bw-12)*lvl}" height="${bh-12}" rx="6" fill="${lvl>.95?'#3fd17a':lvl>.2?'#7cc36a':'#ff6b4a'}"/>`+
    `<text x="${bx+bw/2}" y="${by+bh/2+7}" fill="#fff" font-size="${22*K}" font-weight="800" text-anchor="middle">${usable?Math.round(lvl*100)+'%':'no battery'}</text>`+
    `<text x="${bx+bw/2}" y="${by+bh+24}" fill="#9fb0a4" font-size="${14*K}" text-anchor="middle">battery ${kwh} kWh (usable ${usable.toFixed(1)})</text>`;
  const house=`<path d="M780 170 L860 110 L940 170 L940 260 L780 260 Z" fill="#26342c" stroke="#e8efe8" stroke-width="3"/><rect x="845" y="205" width="30" height="55" fill="#0c120f"/><text x="860" y="290" fill="#e8efe8" font-size="${15*K}" font-weight="700" text-anchor="middle">house ${s.u.toFixed(1)} kW</text>`;
  const grid=`<path d="M860 20 L840 80 M860 20 L880 80 M845 50 L875 50 M835 80 L885 80" stroke="#9fb0a4" stroke-width="4" fill="none"/><text x="${K>1?890:905}" y="55" fill="#9fb0a4" font-size="${14*K}" text-anchor="start">grid</text>`;
  const sun=tpv>0.02?`<circle cx="130" cy="55" r="${18+Math.min(18,tpv*4)}" fill="#ffc53d"/><text x="190" y="62" fill="#ffc53d" font-size="${15*K}" font-weight="700">sun → panels ${s.pv.toFixed(1)} kW</text>`:`<circle cx="130" cy="55" r="20" fill="#2a3550"/><text x="165" y="62" fill="#9fb0a4" font-size="${15*K}">night · panels make nothing</text>`;
  const pvx=40+cols*(pw+4),pvy=150+rows*(ph+5)/2;
  const clk=`<text x="40" y="345" fill="#fff2c4" font-size="${K>1?54:50}" font-weight="800" text-anchor="start" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">${hhmm}</text>`;
  $('svg').innerHTML=clk+sun+pan+`<text x="40" y="${165+rows*(ph+5)}" fill="#9fb0a4" font-size="${14*K}">${panels} × ${HR.panel_w} W = ${(panels*HR.panel_w/1000).toFixed(2)} kWp</text>`+bat+house+grid+
    arrow(pvx,pvy,780,215,s.toHouse,C.pv)+arrow(pvx,pvy+10,bx,by+bh/2,s.toBat,C.bat)+arrow(bx+bw+10,by+bh/2,780,240,s.fromBat,C.bat)+arrow(860,82,860,108,s.buy,C.buy,K>1?930:960,96)+arrow(pvx,pvy-10,830,40,s.extra,C.extra)+labels();
  const d=S.day;$('f-note').innerHTML=`Typical ${$('f-month').value} (${T.n} days): panels <b style="color:${C.pv}">${d.pv.toFixed(1)}</b> kWh · battery gave <b style="color:${C.bat}">${d.bat.toFixed(1)}</b> · bought <b style="color:${C.buy}">${d.buy.toFixed(1)}</b> · surplus <b style="color:${C.extra}">${d.extra.toFixed(1)}</b> · used ${d.use.toFixed(1)} kWh · battery ${S.full?'<b style="color:#3fd17a">fills</b>':'does not fill'} · thicker line = more power`;
  const cur=$('f-month').value;$('yr').innerHTML='<tr><th>month</th><th>days</th><th>panels kWh</th><th>battery gave</th><th>bought</th><th>surplus</th><th>fills</th></tr>'+months.map(m=>{const R=simulate(m);return`<tr${m===cur?' style="background:#1c2a22"':''}><td>${m}</td><td>${R.T.n}</td><td>${R.day.pv.toFixed(1)}</td><td>${R.day.bat.toFixed(1)}</td><td>${R.day.buy.toFixed(1)}</td><td>${R.day.extra.toFixed(1)}</td><td>${R.full?'yes':'no'}</td></tr>`;}).join('');}
let timer;$('f-play').onclick=()=>{if(timer){clearInterval(timer);timer=0;$('f-play').textContent='Play the day';return;}$('f-play').textContent='Stop';
  timer=setInterval(()=>{const v=+$('f-hour').value;{const st=+$('f-step').value;$('f-hour').value=v+st>1439?0:v+st;}draw();},450);draw();};
['f-month','f-hour','t-panels','t-kwh','t-ac','t-dod'].forEach(id=>$(id).addEventListener('input',draw));
  document.getElementById('f-step').addEventListener('change',()=>{const st=+document.getElementById('f-step').value,r=document.getElementById('f-hour');r.step=st;r.max=1440-st;r.value=Math.floor(+r.value/st)*st;r.dispatchEvent(new Event('input'));});addEventListener('resize',draw);draw();</script></html>"""


def write_html(h, path, nav=None):
    data = {k: h[k] for k in ('kwp_now', 'ac_now', 'panel_w')}
    data['days'] = [{'d': d['d'], 'pv': [round(x, 3) for x in d['pv']], 'use': [round(x, 3) for x in d['use']]} for d in h['days']]
    with open(path, 'w') as f:
        page = HTML.replace('__DATA__', json.dumps(data, separators=(',', ':')))
        if nav:  # site menu: top bar above 1340 px, bottom bar below (same rule as the other pages)
            page = page.replace('</html>', f'<script src="{nav}" defer></script><style>body{{padding-top:72px}}@media(max-width:1340px){{body{{padding-top:0;padding-bottom:84px}}}}</style></html>')
        f.write(page)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('hours', help='hours.json')
    ap.add_argument('--panels', type=int); ap.add_argument('--kwh', type=float, default=16)
    ap.add_argument('--ac', type=float); ap.add_argument('--dod', type=int, default=90)
    ap.add_argument('--month'); ap.add_argument('--hour', type=int)
    ap.add_argument('--table', action='store_true'); ap.add_argument('--year', action='store_true')
    ap.add_argument('--grid', help='panel counts, e.g. 10,14,17'); ap.add_argument('--kwhs', default='0,16,32')
    ap.add_argument('--measured-only', action='store_true', help='typical day from measured days only')
    ap.add_argument('--repl', action='store_true', help='prompt even when stdin is a pipe (agents: printf cmds | solar_sim.py H --repl)')
    ap.add_argument('--nav', metavar='SRC', help='with --html: also load the site menu script, e.g. ../nav.js');
    ap.add_argument('--html', metavar='OUT'); ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    h = load(a.hours); ms = months_of(h)
    if a.html:
        print('wrote', write_html(h, a.html, a.nav)); return
    panels = a.panels if a.panels is not None else round(h['kwp_now'] * 1000 / h['panel_w'])
    ac = a.ac if a.ac is not None else h['ac_now']
    full = [m for m in ms if sum(d['d'].startswith(m) for d in h['days']) >= 20]
    month = a.month or (full or ms)[-1]
    if month not in ms: sys.exit(f'no data for {month}; months: {ms[0]}..{ms[-1]}')
    interactive = not (a.table or a.year or a.grid or a.hour is not None or a.json)
    if a.repl or (interactive and sys.stdin.isatty()):
        repl(h, dict(panels=panels, kwh=a.kwh, ac=ac, dod=a.dod, month=month, hour=12)); return
    if a.grid:
        txt, rows = compare(h, month, [int(x) for x in a.grid.split(',')], [float(x) for x in a.kwhs.split(',')], ac, a.dod)
        print(json.dumps(rows) if a.json else txt); return
    if a.year:
        txt, rows = year(h, panels, a.kwh, ac, a.dod)
        print(json.dumps(rows) if a.json else txt); return
    s = simulate(h, month, panels, a.kwh, ac, a.dod, a.measured_only)
    if a.json:
        print(json.dumps({k: v for k, v in s.items() if k != 'sun'}, default=lambda x: round(x, 3)))
    elif a.table:
        print(table(s))
    else:
        print(picture(s, a.hour if a.hour is not None else 12))


if __name__ == '__main__':
    main()
