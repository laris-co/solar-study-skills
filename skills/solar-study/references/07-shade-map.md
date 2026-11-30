# 07 · Village shade map (private by nature)

A top-down map of the estate with real shadows, sun-hours per cell and a replay over the history. It shows exactly where
the house is, so it stays on 127.0.0.1 or a VPN; the public build replaces it with a synthetic estate (`/solar-public-scrub`).

## Inputs

| Layer | Source | Notes |
|---|---|---|
| Imagery | Esri World Imagery tiles z15/z17/z19 (0.3 m/px at z19) | ask Esri `MapServer/identify` for the capture date: the original image was taken after installation, which changed the detection conclusion |
| Footprints | Overture Maps buildings, or Microsoft/Google open buildings | Google Open Buildings did not cover the original area; check coverage first |
| Heights | none in the footprint data | use the estate template height; let the owner edit per building |
| Trees | green-canopy mask on the z19 image (HSV threshold), cylinders ~6 m | editable per tree |
| Terrain | Terrarium DEM | flat unless relief > 2 m in the box |

## Engine

- Shadow raster on a 0.5 m grid: ray-march from each cell towards the sun against extruded footprints and canopies.
  A compiled helper (C/C++ via ctypes) makes a full-year sun-hours pass practical.
- Sun-hours per cell for a day, month or year. ShadeMap's UI value for the original roof was 4,364 h and
  2,608 kWh/m²/yr, but that is on a plane always facing the sun; a fixed roof receives far less. Compare like with like.
- Replay: load only the chosen date range from the server, animate with `requestAnimationFrame`, recompute shadows at
  most every 15 simulated minutes, never block the main thread > 50 ms (the first version froze the page).
- Night: dim the map when the sun is below the horizon.

## Solar-panel detection (what we learned)

Fourteen YOLO models and one segmentation model were run on the estate image. Two "clean" models found nothing,
including the 10 panels on the owner's roof. Five found that roof at 41–72 % confidence, and the noisy ones produced
false hits on a tennis court and roads. Detection at 0.3 m/px is unreliable for small rooftop arrays. Labelling ~50 local
roofs and fine-tuning would be the next step. Never quote a detector's training score: one dropped from 0.92 to 0.36
once test leakage was removed.
