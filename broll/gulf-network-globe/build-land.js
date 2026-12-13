// Builds land.js: a regular dot matrix (equal-area rows) masked by real Natural Earth land (world-atlas land-50m).
const fs = require('fs');
const topojson = require('topojson-client');
const topo = JSON.parse(fs.readFileSync(__dirname + '/node_modules/world-atlas/land-50m.json'));
const land = topojson.feature(topo, topo.objects.land);
const rings = [];
for (const f of (land.features || [land])) {
  const g = f.geometry;
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  for (const p of polys) for (const r of p) rings.push(r);
}
const STEP = 0.3;
const out = [];
for (let lat = -89.85; lat < 90; lat += STEP) {
  const xs = [];
  for (const r of rings) for (let i = 0; i < r.length - 1; i++) {
    const [x1, y1] = r[i], [x2, y2] = r[i + 1];
    if ((y1 > lat) !== (y2 > lat)) xs.push(x1 + (lat - y1) / (y2 - y1) * (x2 - x1));
  }
  xs.sort((a, b) => a - b);
  const n = Math.max(1, Math.round(360 / STEP * Math.cos(lat * Math.PI / 180)));
  let k = 0;
  for (let j = 0; j < n; j++) {
    const lon = -180 + (j + 0.5) * 360 / n;
    while (k < xs.length && xs[k] < lon) k++;
    if (k % 2 === 1) out.push(Math.round(lon * 100), Math.round(lat * 100));
  }
}
fs.writeFileSync(__dirname + '/land.js', 'window.LAND=' + JSON.stringify(out) + ';');
console.log(out.length / 2, 'dots');
