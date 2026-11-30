# 06 · Daylight 3D roof, sun path, month compare: `web/3d-src`

TypeScript + three.js (vendored, MIT, checksums in `vendor/`), no framework, no CDN. `npx tsc` builds `dist/`.

## What the owner sees

- The house as a recognisable hip roof (eave, ridge, parapet block), panels as dark modules with a thin frame on rails
  parallel to the slope (10–15 cm stand-off), laid out exactly as in the installation photo.
- Daylight: sky background, hemisphere light, the sun as a strong directional light with a tight shadow camera so
  shadows are obvious at 09:00.
- A visible sun disc on a sky dome around the house, a line from the house to the sun, and today's sun path.
- Month strip: click months to add them (or "all"), every chosen month's path in its own colour with a dot at the
  current clock time; months that share a path (Jan/Nov, Feb/Oct, Mar/Sep, Apr/Aug, May/Jul) get one merged label.
- A compare table for the chosen months at the same clock time: sun altitude, azimuth, panels in shade per group,
  hours of sun.
- Shade now: a ray from each panel centre towards the sun against neighbour roofs and tree canopies.

## Building the house

- Measure the roof from one straight-down drone photo: eave, ridge length, slope trapezoids. Count modules; half-cut
  modules look like two panels (10 x 580 W looked like 20).
- Housing estates use a few house models: build one template (hip roof + side block), mirror it per lot, align to the
  street axis. Do not invent each roof.
- Neighbour height matters more than detail: the morning loss on the original house pointed east, but once neighbours
  were modelled at their real (same) height the houses alone did not explain it; trees remained the candidate.

## Sun

NOAA solar position (in `src/model.ts`), checked against a reference to within 0.006 degrees. Sunrise/sunset differ by
~3 minutes from published tables because refraction is ignored; say so if asked.

## Traps (each one shipped once)

| Symptom | Cause | Fix |
|---|---|---|
| Dark navy void, black boxes | no daylight lighting, dark background | sky colour, hemisphere light, sun light >= 2, shadow-map 2048+ |
| Panels white | a `box()` helper lifted every mesh by half its height, burying the dark cell layer inside the light frame | centre meshes at y = 0, position with one helper |
| Camera looking at the sky | target not on the roof | target = roof, 45 degree elevation, clamp the orbit polar angle |
| Sun never in frame | sun placed 720 m from the camera and inside fog | put it on a dome around the house (12–45 m), `fog: false` |
| Sun too close, wrong-looking | dome radius smaller than the camera distance | radius ~45 m for a 60–100 m camera |
| Month labels pile up | labels at path ends / noon converge | label at 09:00 and 15:00 where paths spread; fixed screen size (`sizeAttenuation: false`) |
| Compass always points up | static icon | rotate it by the camera heading every frame |
