---
name: solar-public-scrub
description: Publish a home-solar visualisation without revealing where the house is or the household's routine. Removes coordinates, place names, station IDs and satellite imagery, replaces the real estate layout with a synthetic one, coarsens latitude/longitude, replaces per-day hourly use with monthly averages, runs a leak sweep, then deploys a static site. Use when someone says "deploy but hide my location", "go public", "share the viz", "public build". Do NOT use for a private dashboard (keep that on 127.0.0.1 or a VPN).
---

# /solar-public-scrub — public, but not findable

Hiding the coordinates is not enough. Ask "could a stranger find this house from what is on the page?" and "could
they learn when nobody is home?" for every file.

## What gives a house away (found in a real build)

| Leak | Where it hides | Why it matters |
|---|---|---|
| Coordinates | page text, JS constants (`LAT=`), JSON (`"lat"`), map links | direct |
| Satellite imagery | ground textures, map tiles, a "map" card | the strongest leak: estate shape + pond + courts match any web map in minutes |
| Real footprints | traced estate layout, building polygons | the street pattern is a fingerprint |
| Place names | titles, eyebrows, subtitles, footers | narrows the area |
| Station / account IDs | inverter IDs in JSON or URLs | links to the owner's account |
| Drone or roof photos | proof images, comparisons | the house itself |
| Per-day hourly house use | battery tuner data, replays | shows when the household sleeps, works and travels |
| Owner's name | labels like "<name>'s house" | personal data |
| Project names | `package.json` / lockfile `name`, folder names, page titles | a real build shipped the district in its npm package name |

Weather from a ~55 km grid cell, monthly energy totals and averaged daily profiles are fine.

## Steps

1. **Copy, never edit in place.** Build the public site in its own folder from the private source.
2. **Coordinates**: round to whole degrees (tens of km). The sun path barely changes; say on the page that it is
   computed for e.g. 19°N 99°E, far from the house.
3. **Imagery**: delete every texture and tile. Use a plain ground colour.
4. **Estate**: replace traced footprints with a synthetic grid of the same house template (same roof, same height,
   regular lots, lanes every two rows). Keep the owner's own roof and panel layout exact; that is the point of the page.
5. **Names and IDs**: replace place names with the region ("Northern Thailand"), drop station IDs, drop the owner's name.
6. **Household routine**: `python3 scripts/solar_energy.py site-data site.json --private` replaces each day's hourly use
   with its month's average. Keep real daily PV (it is weather, not routine).
7. **Photos and private pages**: do not include the village shade map, replay, or drone photos.
8. **Sweep** (must print nothing):

```bash
scripts/privacy_sweep.sh web/site "<real lat prefix>" "<real lon prefix>" "<place name>" "<station id>"
```

9. **Look** at every page at phone and desktop size before deploying.
10. **Deploy** as a static site (Cloudflare Pages, GitHub Pages, Netlify). With Cloudflare, pin the account id; on newer
    wrangler versions `pages project create` may be redirected to Workers, and wrangler 3 still creates Pages projects:
    `npx wrangler@3 pages project create <name> --production-branch main` then
    `npx wrangler@3 pages deploy web/site --project-name <name> --branch main`.
11. **Re-sweep and redeploy on every change.** The CDN caches old files; verify on the per-deployment URL.

Publishing is not reversible: caches and indexes keep copies. Get an explicit go from the owner before the first
deploy, and show them the sweep output.
