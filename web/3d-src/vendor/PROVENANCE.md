# Vendored dependency provenance

- Package: `three`
- Version: `0.160.1`
- Registry artifact: `three-0.160.1.tgz` from the public npm registry, fetched with `npm pack three@0.160.1`
- Upstream: https://github.com/mrdoob/three.js
- Files copied from the package:
  - `build/three.module.js` → `three.module.js`
  - `examples/jsm/controls/OrbitControls.js` → `OrbitControls.js`
  - `LICENSE` → `LICENSE-three.txt`
- Local adaptation: OrbitControls' bare `three` import was changed to `./three.module.js`, so the demo makes no CDN or package-resolution request.
- License: MIT; see `LICENSE-three.txt`.
