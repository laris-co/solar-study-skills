# 08 · Pages, navigation, responsive, verification

`web/site/` is a static site (any static host, or `python3 -m http.server --bind 127.0.0.1`):

| Page | Data | Shows |
|---|---|---|
| `index.html` | none | the three studies as cards, one-paragraph context |
| `3d/` | `samples.json` | roof, sun, month compare, shade (reference 06) |
| `nasa/` | `data/nasa.json` | daily NASA light vs real vs predicted (7-day means), hourly day explorer with clear-sky ceiling, hour-of-day factor bars, monthly PR + efficiency, model score table |
| `battery/` | `data/battery.json`, `battery_month.json`, `hours.json` | daily use profile by season (surplus green / deficit red), adjustable model, monthly battery chart for 1/2/3 packs, panels x battery matrix, yearly purchase chart |

## Shared nav (`nav.js` + `nav.css`)

- One floating pill: brand + one link per page, current page highlighted, Lucide icons (no emoji in the UI).
- Same origin, relative links. When pages live on different ports locally, build links from `location.hostname`.
- Load it as an external file: a page with `script-src 'self'` CSP will block an inline script silently.
- Chunky enough to hit with a thumb: 16 px bold, 12 x 20 px padding, 56 px tall.
- At or below 1340 px it moves to the bottom (`bottom: max(10px, env(safe-area-inset-bottom))`) and scrolling pages get
  `padding-bottom: 84px`; above that it sits at the top and pages get `padding-top: 72px`. The breakpoint is where it
  stopped colliding with the 3D title and buttons cards, measured, not guessed.

## Responsive rules that were needed

- 3D on phones: the canvas takes the top 56 % (`56dvh`), the control cards become one scrolling sheet below it; overlaying
  cards on the canvas hid the house.
- Month strip: horizontally scrollable, never wraps.
- Tables: 11 px on phones, horizontal scroll in a wrapper.
- Charts are canvas: keep the CSS height in a data attribute. Reading `canvas.height` back after scaling for
  `devicePixelRatio` doubled the chart on every redraw.

## Verification (run it, do not eyeball once)

For each page at 390x844, 820x1180, 1180x820, 1280x800, 1366x768, 1440x900, 1920x1080:

1. `document.documentElement.scrollWidth > innerWidth` must be false (no sideways scroll).
2. Bounding boxes of floating UI (nav, title card, actions, month strip, cards, compass) must not overlap (> 1 px).
3. Screenshot and look at it.
4. Click every tab 15 times and confirm chart heights stay constant.

A design critique (heuristic scores + an automated detector) on the first version scored 20/40 and caught contradictory
numbers in one panel; fix P0/P1 issues before polishing.
