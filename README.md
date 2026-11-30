# solar-study-skills

Claude Code skills + working scripts to build a complete, data-honest study of one home solar system:
a query-first energy CLI, a NASA POWER irradiance fit, a battery and panel-count simulator, a daylight 3D roof with
the sun's path for any day or all 12 months, and a privacy-scrubbed public build.

Built on a real 5.8 kWp house (10 x 580 W, 2.5 years of 5-minute data). This repo contains **no data from that house**:
examples use a synthetic generator.

## Skills

| Skill | What it does |
|---|---|
| [`solar-study`](skills/solar-study/SKILL.md) | the end-to-end method, 8 reference chapters with every trap we hit |
| [`solar-query`](skills/solar-query/SKILL.md) | answer energy questions only from a query run in that answer |
| [`solar-public-scrub`](skills/solar-public-scrub/SKILL.md) | publish without revealing the location or the household's routine |
| [`solar-sim`](skills/solar-sim/SKILL.md) | interactive what-if: more panels, bigger battery, hour-by-hour power flow; terminal prompt or one self-contained web page |

Install (Claude Code): copy or symlink the folders under `skills/` into `~/.claude/skills/`.

```bash
git clone https://github.com/laris-co/solar-study-skills && cd solar-study-skills
for s in skills/*/; do ln -s "$PWD/$s" ~/.claude/skills/; done
```

## Quick start (synthetic data, ~2 minutes)

```bash
python3 scripts/make_synthetic.py --days 200 --out examples/synthetic_5min.csv
python3 scripts/solar_energy.py meter --by month          # identity check: use = pv + IN - OUT
python3 scripts/solar_energy.py capped                    # finds the planted zero-export days
python3 scripts/solar_energy.py battery-month --kwh 16 --kwp 9.86
pip install -r requirements.txt                           # only fit_nasa.py needs pvlib/pandas/numpy
scripts/build_web.sh examples/site.json --private         # needs Node 20+ for the 3D build and internet for NASA POWER
python3 scripts/solar_sim.py web/data/hours.json             # interactive what-if prompt (type help); --html sim.html for a web page
python3 -m http.server 8790 --bind 127.0.0.1 --directory web/site
```

Open http://127.0.0.1:8790. On synthetic data the NASA fit scores are meaningless (random clouds); they only prove
the pipeline. Point `examples/site.json` at your own 5-minute CSV (columns in
[references/01-data.md](skills/solar-study/references/01-data.md)) for real results.

## Scripts

| Script | Purpose | Deps |
|---|---|---|
| `scripts/make_synthetic.py` | synthetic 5-minute inverter CSV with planted zero-export days | stdlib |
| `scripts/solar_energy.py` | query CLI: day, between, range, meter, base, capped, spare, battery-month, site-data | stdlib |
| `scripts/solar_sim.py` | interactive panel + battery simulator (prompt, one-shot `--hour/--table/--grid/--year/--json`, `--html` page) | stdlib |
| `scripts/battery_grid.py` | panels x battery matrix, 5-minute simulation, seasonal use profiles | stdlib |
| `scripts/fit_nasa.py` | NASA POWER download + naive / physics / hour-curve models, train/test scores | pvlib, pandas, numpy |
| `scripts/build_web.sh` | all of the above + compile the 3D page into `web/site/` | python, node |
| `scripts/privacy_sweep.sh` | leak sweep before any public deploy | bash, grep |
| `scripts/layout_check.mjs` | sideways-scroll, overlap, chart-growth checks at 7 viewports + screenshots | playwright |

## Web

`web/3d-src/` (TypeScript, vendored three.js r160, MIT) and `web/site/` (static pages: landing, NASA vs real, battery).
Labels are in Thai and English; translate freely.

## License

MIT. three.js is MIT (see `web/3d-src/vendor/LICENSE-three.txt`). NASA POWER data: public domain, cite
"NASA Langley Research Center POWER Project".
