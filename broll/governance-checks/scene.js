// "Governance checks" v2: a faceted model core passes four inspection instruments, each with its own light
// (scan ring cyan, caliper azure, balance magenta, stamp press amber), receives a gold seal and joins the
// softly lit row of approved cores; one unsealed core waits roped off in cool shadow.
// Everything is a pure function of t (12 s seamless loop). Honours devicePixelRatio (4K master at dpr 2).
import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const W = 1920, H = 1080;
const Q = new URLSearchParams(location.search);
const PR = Math.max(0.25, Math.min(2, window.devicePixelRatio || 1));
const TS = PR > 1.5 ? 2 : 1;           // texture scale for painted textures

// ---------------------------------------------------------------- palette
const C = { cyan: 0x22d3ee, azure: 0x3b82f6, cobalt: 0x1d4ed8, magenta: 0xd946ef, amber: 0xf59e0b, gold: 0xd9b13b, foil: 0xf3e2a0, lilac: 0xb9a9dd };

// ---------------------------------------------------------------- layout constants
const S = 4.4;                         // station spacing along the bench (z)
const ST = [-3 * S, -2 * S, -S, 0];    // ring, caliper, balance, stamp (z positions, x = 0)
const BT = 0.70;                       // bench top height
const BW = 1.0;                        // bench half width
const BR_A = 4.4, BR_R = 1.8, BR_L = 1.1;   // bridge: straight -x, quarter turn, straight -z to the dock
const BR_S1 = BR_A - BR_R, BR_S2 = BR_S1 + Math.PI * BR_R / 2, BR_LEN = BR_S2 + BR_L;
const DOCK = { x: -BR_A, z: -BR_R - BR_L };
const PITCH = 3.4;                     // plinth lane pitch
const SEALX = 0.66;                    // seal position on the base plate tab (local x, towards the camera)
const PIV = { x: 1.45, y: 0.52 };      // balance pivot
const BLK = 1.15;                      // balance: reference block arm
const PH = 1.25;                       // raised height of an approved plinth
const WALLZ = -15.2;                   // end wall with two openings
const P = 6;                           // seconds per step (2 steps per loop)

// ---------------------------------------------------------------- helpers
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const sst = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * t * (t * (t * 6 - 15) + 10); };
const mix = (a, b, t) => a + (b - a) * t;
function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const hex = (n) => '#' + n.toString(16).padStart(6, '0');
const rgba = (n, a) => `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`;

const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: !Q.has('noaa'), preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(PR);
renderer.setSize(W, H, false);
renderer.shadowMap.enabled = !Q.has('nosh');
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.2;

const scene = new THREE.Scene();
const FOGC = new THREE.Color(0x120a3a);
scene.background = FOGC;
scene.fog = new THREE.FogExp2(FOGC, 0.022);

const pm = new THREE.PMREMGenerator(renderer);
scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.2;

const camera = new THREE.PerspectiveCamera(41, W / H, 0.3, 140);

// ---------------------------------------------------------------- scan band injection
const scanU = { uScanZ: { value: -100 }, uScanAmp: { value: 0 }, uScanCol: { value: new THREE.Color(C.cyan) } };
function withScan(mat, gain = 1) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uScanZ = scanU.uScanZ; sh.uniforms.uScanAmp = scanU.uScanAmp; sh.uniforms.uScanCol = scanU.uScanCol;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vScanW;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvScanW = (modelMatrix * vec4(transformed, 1.0)).z;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vScanW; uniform float uScanZ; uniform float uScanAmp; uniform vec3 uScanCol;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        { float d = (vScanW - uScanZ); float b = exp(-d*d/0.0014) + 0.25*exp(-d*d/0.035);
          totalEmissiveRadiance += uScanCol * (uScanAmp * b * ${gain.toFixed(2)}); }`);
  };
  return mat;
}

// ---------------------------------------------------------------- materials
const std = (o) => new THREE.MeshStandardMaterial(o);
const M = {
  stone: withScan(std({ color: 0x8e88b8, roughness: 0.58 }), 0.6),
  stoneDark: std({ color: 0x2a1c66, roughness: 0.7 }),
  plinth: std({ color: 0xdcd6ee, roughness: 0.6 }),
  plinthIn: std({ color: 0x9c94c8, roughness: 0.55 }),
  inlay: std({ color: 0xd8d0f4, roughness: 0.4, metalness: 0.4 }),
  dark: std({ color: 0x241a5c, roughness: 0.42, metalness: 0.75 }),
  cobalt: std({ color: 0x2343b8, roughness: 0.36, metalness: 0.7 }),
  lac: std({ color: 0xb4acd8, roughness: 0.34, metalness: 0.15 }),
  lacL: std({ color: 0xebe7f8, roughness: 0.4, metalness: 0.05 }),
  steel: std({ color: 0xcfcbe4, roughness: 0.24, metalness: 0.95 }),
  white: std({ color: 0xf6f4ff, roughness: 0.5 }),
  gold: std({ color: C.gold, roughness: 0.3, metalness: 1.0, emissive: 0x6a4a08, emissiveIntensity: 0.7 }),
  goldPale: std({ color: C.foil, roughness: 0.25, metalness: 1.0, emissive: 0x3a2c08, emissiveIntensity: 0.5 }),
  plate: withScan(std({ color: 0x2b2470, roughness: 0.36, metalness: 0.8 }), 0.9),
  rope: std({ color: 0x2f55c8, roughness: 0.85 }),
  wall: std({ color: 0x24105c, roughness: 0.92 }),
  wallHi: std({ color: 0x35208a, roughness: 0.85 }),
  wallBlue: std({ color: 0x13205e, roughness: 0.9 }),
};
const glowMat = (c, k = 1) => new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k) });
function coreMat(col, em) { return withScan(std({ color: col, roughness: 0.16, metalness: 0.2, flatShading: true, emissive: em, emissiveIntensity: 0.4 }), 1.7); }
const CM = [coreMat(0xf6f4ff, 0x3a3aa0), coreMat(0xe6e0fb, 0x4430a0), coreMat(0x5a68b0, 0x0a1440)];
const edgeMat = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.6 });
const edgeMatDim = new THREE.LineBasicMaterial({ color: 0x8fb0ff, transparent: true, opacity: 0.45 });

// ---------------------------------------------------------------- mesh helpers
function add(parent, geo, mat, x = 0, y = 0, z = 0, opt = {}) {
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z);
  m.castShadow = opt.cast !== false; m.receiveShadow = opt.recv !== false;
  if (opt.rx) m.rotation.x = opt.rx; if (opt.ry) m.rotation.y = opt.ry; if (opt.rz) m.rotation.z = opt.rz;
  parent.add(m); return m;
}
const box = (p, w, h, d, mat, x, y, z, o) => add(p, new THREE.BoxGeometry(w, h, d), mat, x, y, z, o);
const cyl = (p, r, h, mat, x, y, z, o = {}) => add(p, new THREE.CylinderGeometry(o.rt ?? r, r, h, o.seg ?? 32), mat, x, y, z, o);

// A bench "ribbon": extrudes a polyline centre line (x,z) into a wall of half-width hw between y0 and y1.
function ribbon(pts, hw, y0, y1, off = 0) {
  const L = [], R = [];
  for (let i = 0; i < pts.length; i++) {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    let tx = b[0] - a[0], tz = b[1] - a[1]; const l = Math.hypot(tx, tz); tx /= l; tz /= l;
    const nx = tz, nz = -tx;
    const cx = pts[i][0] + nx * off, cz = pts[i][1] + nz * off;
    L.push([cx - nx * hw, cz - nz * hw]); R.push([cx + nx * hw, cz + nz * hw]);
  }
  const v = [];
  const quad = (a, b, c, d) => { v.push(...a, ...c, ...b, ...a, ...d, ...c); };
  for (let i = 0; i < pts.length - 1; i++) {
    const l0 = L[i], l1 = L[i + 1], r0 = R[i], r1 = R[i + 1];
    quad([l0[0], y1, l0[1]], [r0[0], y1, r0[1]], [r1[0], y1, r1[1]], [l1[0], y1, l1[1]]);
    quad([l0[0], y0, l0[1]], [l0[0], y1, l0[1]], [l1[0], y1, l1[1]], [l1[0], y0, l1[1]]);
    quad([r1[0], y0, r1[1]], [r1[0], y1, r1[1]], [r0[0], y1, r0[1]], [r0[0], y0, r0[1]]);
  }
  const n = pts.length - 1;
  quad([R[0][0], y0, R[0][1]], [R[0][0], y1, R[0][1]], [L[0][0], y1, L[0][1]], [L[0][0], y0, L[0][1]]);
  quad([L[n][0], y0, L[n][1]], [L[n][0], y1, L[n][1]], [R[n][0], y1, R[n][1]], [R[n][0], y0, R[n][1]]);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
  g.computeVertexNormals();
  return g;
}
function ribbonMesh(parent, pts, hw, y0, y1, mat, off = 0, opt = {}) {
  const m = new THREE.Mesh(ribbon(pts, hw, y0, y1, off), mat); m.castShadow = opt.cast !== false; m.receiveShadow = true; parent.add(m); return m;
}
for (const k of ['stone', 'stoneDark', 'inlay']) { M[k].side = THREE.DoubleSide; M[k].shadowSide = THREE.BackSide; }

function canvasTex(w, h, paint) {
  const c = document.createElement('canvas'); c.width = w * TS; c.height = h * TS; const g = c.getContext('2d'); g.scale(TS, TS); paint(g, w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t;
}
function tickTexture(w, h, step, fg, bg) {
  return canvasTex(w, h, (g) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = fg;
    let i = 0; for (let x = step; x < w - 2; x += step, i++) { const big = i % 5 === 0; g.globalAlpha = big ? 0.95 : 0.6; g.fillRect(x, 0, big ? 3 : 2, h * (big ? 0.62 : 0.36)); } });
}
const blobTex = canvasTex(128, 128, (g) => { const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(5,2,22,1)'); gr.addColorStop(0.45, 'rgba(5,2,22,0.62)'); gr.addColorStop(1, 'rgba(5,2,22,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); });
function blob(parent, x, z, w, d, op, y = 0.004) {      // soft contact shadow on the floor
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ map: blobTex, transparent: true, opacity: op, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; m.position.set(x, y, z); m.renderOrder = 1; parent.add(m); return m;
}
// a soft pool / wash of coloured light painted on a surface (falls off like real light, no bloom)
function washTex(col, a0, a1) { return canvasTex(64, 256, (g) => { const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, rgba(col, 0)); gr.addColorStop(0.1, rgba(col, a0)); gr.addColorStop(0.5, rgba(col, a1)); gr.addColorStop(1, rgba(col, 0)); g.fillStyle = gr; g.fillRect(0, 0, 64, 256);
  const e = g.createLinearGradient(0, 0, 64, 0); e.addColorStop(0, 'rgba(0,0,0,1)'); e.addColorStop(0.25, 'rgba(0,0,0,0)'); e.addColorStop(0.75, 'rgba(0,0,0,0)'); e.addColorStop(1, 'rgba(0,0,0,1)'); g.globalCompositeOperation = 'destination-out'; g.fillStyle = e; g.fillRect(0, 0, 64, 256); }); }

// ---------------------------------------------------------------- the path of a core on the bench
function bridge(s) {                   // arc-length parametrised path from the stamp (s=0) to the dock (s=BR_LEN)
  if (s <= BR_S1) return { x: -s, z: 0 };
  if (s <= BR_S2) { const f = (s - BR_S1) / BR_R; return { x: -BR_S1 - BR_R * Math.sin(f), z: -BR_R + BR_R * Math.cos(f) }; }
  return { x: -BR_A, z: -BR_R - (s - BR_S2) };
}
function lane(u) { return u <= 3 ? { x: 0, z: ST[0] + S * u } : bridge((u - 3) * BR_LEN); }

// ================================================================ ROOM
const room = new THREE.Group(); scene.add(room);
const LWX = -7.4;                      // back (left) wall
{
  const refl = new Reflector(new THREE.PlaneGeometry(60, 70), { textureWidth: Math.round(W * PR * 0.5), textureHeight: Math.round(H * PR * 0.5), color: 0x8a86b0, clipBias: 0.002 });
  refl.rotation.x = -Math.PI / 2; refl.position.set(2, -0.004, -12); if (!Q.has('noref')) scene.add(refl);
  const TILE = 2.2;
  const tex = canvasTex(1024, 1024, (g) => {
    g.fillStyle = '#120a36'; g.fillRect(0, 0, 1024, 1024);
    const r = rng(7);
    for (let i = 0; i < 300; i++) {
      g.strokeStyle = `rgba(${60 + r() * 50 | 0},${70 + r() * 60 | 0},${190 + r() * 60 | 0},${0.03 + r() * 0.05})`;
      g.lineWidth = 0.6 + r() * 1.6; g.beginPath(); let x = r() * 1024, y = r() * 1024; g.moveTo(x, y);
      for (let k = 0; k < 6; k++) { x += (r() - 0.5) * 220; y += (r() - 0.5) * 220; g.lineTo(x, y); } g.stroke();
    }
    g.strokeStyle = 'rgba(110,110,235,0.6)'; g.lineWidth = 3; g.strokeRect(0, 0, 1024, 1024);
    g.strokeStyle = 'rgba(60,60,170,0.5)'; g.lineWidth = 1.5; g.strokeRect(14, 14, 996, 996);
    g.fillStyle = 'rgba(150,150,255,0.5)'; for (const [x, y] of [[0, 0], [1024, 0], [0, 1024], [1024, 1024]]) { g.beginPath(); g.arc(x, y, 9, 0, 7); g.fill(); }
  });
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(60 / TILE, 70 / TILE);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 70), std({ map: tex, roughness: 0.5, transparent: true, opacity: 0.85 }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(2, 0, -12); floor.receiveShadow = true; scene.add(floor);

  // back wall (x = LWX): skirting, cornice, pilasters, and a softly lit niche behind every approved stop
  box(room, 0.5, 10, 40, M.wall, LWX - 0.25, 5, -2, { cast: false });
  box(room, 0.14, 0.45, 40, M.wallHi, LWX + 0.07, 0.225, -2, { cast: false });
  box(room, 0.1, 0.07, 40, M.wallHi, LWX + 0.05, 4.9, -2, { cast: false });
  box(room, 0.06, 0.03, 40, M.inlay, LWX + 0.04, 4.98, -2, { cast: false });
  const warm = washTex(0xffd08a, 0.62, 0.26), cool = washTex(0x3b6cf6, 0.34, 0.1);
  for (let j = -3; j <= 4; j++) {
    const z = DOCK.z - PITCH * j;
    if (z < WALLZ + 1) continue;
    box(room, 0.3, 10, 0.5, M.wallHi, LWX + 0.15, 5, z + PITCH / 2, { cast: false });
    box(room, 0.34, 0.12, 0.6, M.inlay, LWX + 0.17, 4.6, z + PITCH / 2, { cast: false });
    box(room, 0.06, 4.0, 2.3, M.wallBlue, LWX + 0.03, 2.5, z, { cast: false });
    const p = new THREE.Mesh(new THREE.PlaneGeometry(2.3, 4.0), new THREE.MeshBasicMaterial({ map: j >= 0 ? warm : cool, transparent: true, depthWrite: false })); p.position.set(LWX + 0.07, 2.5, z); p.rotation.y = Math.PI / 2; room.add(p);
    box(room, 0.05, 0.03, 2.3, M.inlay, LWX + 0.06, 4.5, z, { cast: false });
  }
  // end wall (z = WALLZ) with two openings: the bench comes in through one, approved plinths leave through the other
  const wz = WALLZ, hA = 3.5, hB = 3.2, top = 10;
  const piece = (x0, x1, y0, y1) => box(room, x1 - x0, y1 - y0, 0.5, M.wall, (x0 + x1) / 2, (y0 + y1) / 2, wz, { cast: false });
  const A0 = DOCK.x - 1.35, A1 = DOCK.x + 1.35, B0 = -1.75, B1 = 1.75;
  piece(LWX, A0, 0, top); piece(A0, A1, hA, top); piece(A1, B0, 0, top); piece(B0, B1, hB, top); piece(B1, 16, 0, top);
  for (const [x0, x1, h] of [[A0, A1, hA], [B0, B1, hB]]) {       // pale reveal around each opening
    box(room, 0.08, h, 0.56, M.inlay, x0, h / 2, wz, { cast: false }); box(room, 0.08, h, 0.56, M.inlay, x1, h / 2, wz, { cast: false });
    box(room, x1 - x0 + 0.08, 0.08, 0.56, M.inlay, (x0 + x1) / 2, h, wz, { cast: false });
  }
  box(room, 24, 0.45, 0.1, M.wallHi, 4.3, 0.225, wz + 0.28, { cast: false });
  box(room, 24, 0.07, 0.08, M.wallHi, 4.3, 4.9, wz + 0.27, { cast: false });
  for (let x = 3.6; x < 16; x += 3.4) box(room, 0.5, 10, 0.3, M.wallHi, x, 5, wz + 0.3, { cast: false });
  // the rooms beyond the openings: deep blue, softly lit from far behind
  const back = canvasTex(64, 256, (g) => { const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, '#0b1d5c'); gr.addColorStop(0.55, '#2a5fe0'); gr.addColorStop(1, '#0b1d5c'); g.fillStyle = gr; g.fillRect(0, 0, 64, 256); });
  const bp = new THREE.Mesh(new THREE.PlaneGeometry(26, 7), new THREE.MeshBasicMaterial({ map: back })); bp.position.set(-2, 2.6, wz - 16); room.add(bp);
  const ceil = new THREE.Mesh(new THREE.PlaneGeometry(40, 50), std({ color: 0x0e0830, roughness: 1 })); ceil.rotation.x = Math.PI / 2; ceil.position.set(2, 10, -8); room.add(ceil);
}

// ================================================================ BENCH
{
  const gapA = ST[2] - 0.84, gapB = ST[2] + 0.84;
  const seg1 = [[0, -30], [0, gapA]];
  const seg2 = [[0, gapB], [0, 1.05]];
  const seg3 = []; const sEnd = BR_S2 + BR_L - 0.87;
  for (let i = 0; i <= 60; i++) { const s = mix(BW, sEnd, i / 60); const p = bridge(s); seg3.push([p.x, p.z]); }
  for (const seg of [seg1, seg2, seg3]) {
    ribbonMesh(scene, seg, BW - 0.06, 0, 0.07, M.stoneDark);
    ribbonMesh(scene, seg, BW, 0.07, BT, M.stone);
    for (const o of [0.33, -0.33]) ribbonMesh(scene, seg, 0.012, BT, BT + 0.004, M.inlay, o, { cast: false });
    for (const o of [0.9, -0.9]) ribbonMesh(scene, seg, 0.006, BT, BT + 0.004, M.inlay, o, { cast: false });
  }
  blob(scene, 0, -12, 4.2, 40, 0.55); blob(scene, -2.6, -0.6, 7, 5, 0.5);
  for (const i of [0, 1, 3]) add(scene, new THREE.RingGeometry(0.56, 0.585, 96), M.inlay, 0, BT + 0.005, ST[i], { rx: -Math.PI / 2, cast: false });
}

// ================================================================ CORE ASSEMBLY
function sealGeo() {
  const sh = new THREE.Shape(); const n = 22, R = 0.175;
  for (let i = 0; i <= n * 8; i++) { const a = i / (n * 8) * Math.PI * 2; const rr = R * (1 + 0.045 * Math.cos(a * n)); const x = Math.cos(a) * rr, y = Math.sin(a) * rr; i ? sh.lineTo(x, y) : sh.moveTo(x, y); }
  const g = new THREE.ExtrudeGeometry(sh, { depth: 0.012, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.006, bevelSegments: 2, curveSegments: 4 });
  g.rotateX(-Math.PI / 2); return g;
}
const SEALG = sealGeo();
function makeSeal() {
  const s = new THREE.Group();
  add(s, SEALG, M.gold, 0, 0, 0, { cast: false });
  add(s, new THREE.TorusGeometry(0.125, 0.012, 8, 64), M.goldPale, 0, 0.022, 0, { rx: Math.PI / 2, cast: false });
  add(s, new THREE.TorusGeometry(0.082, 0.006, 6, 48), M.gold, 0, 0.022, 0, { rx: Math.PI / 2, cast: false });
  const dome = add(s, new THREE.SphereGeometry(0.05, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), M.goldPale, 0, 0.018, 0, { cast: false }); dome.scale.y = 0.35;
  add(s, new THREE.TorusGeometry(0.44 / 1.22, 0.011, 8, 96), M.gold, -SEALX / 1.22, 0.004, 0, { rx: Math.PI / 2, cast: false });
  for (let i = 0; i < 12; i++) { const a = i / 12 * Math.PI * 2; box(s, 0.03, 0.008, 0.008, M.goldPale, Math.cos(a) * 0.104, 0.022, Math.sin(a) * 0.104, { ry: -a, cast: false }); }
  return s;
}
function coreGeo(v) {
  let g;
  if (v === 0) { g = new THREE.IcosahedronGeometry(0.47, 0); g.rotateZ(0.3); g.rotateY(0.5); g.scale(0.92, 1.12, 0.92); }
  else if (v === 1) { g = new THREE.DodecahedronGeometry(0.47, 0); g.rotateX(0.4); g.rotateY(1.1); g.scale(0.93, 1.08, 0.93); }
  else { g = new THREE.IcosahedronGeometry(0.47, 0); g.rotateZ(0.9); g.rotateY(2.0); g.scale(0.92, 1.06, 0.92); }
  return g;
}
const CG = [0, 1, 2].map(coreGeo);
const CE = CG.map(g => new THREE.EdgesGeometry(g, 1));
const PLATE_G = (() => {              // base plate: disc + a tab (towards +x) that carries the seal
  const sh = new THREE.Shape(); const R = 0.5, r = 0.3;
  const a0 = Math.asin(r / R * 0.94);
  sh.absarc(0, 0, R, a0, Math.PI * 2 - a0, false);
  sh.absarc(SEALX + 0.02, 0, r, -Math.PI / 2 + 0.25, Math.PI / 2 - 0.25, false);
  const g = new THREE.ExtrudeGeometry(sh, { depth: 0.055, bevelEnabled: true, bevelThickness: 0.012, bevelSize: 0.012, bevelSegments: 2, curveSegments: 48 });
  g.rotateX(-Math.PI / 2); g.translate(0, 0.012, 0); return g;
})();
function makeCore(fixedVariant) {
  const g = new THREE.Group();
  add(g, PLATE_G, M.plate, 0, 0, 0);
  add(g, new THREE.TorusGeometry(0.44, 0.008, 6, 96), M.inlay, 0, 0.082, 0, { rx: Math.PI / 2, cast: false });
  cyl(g, 0.11, 0.05, M.steel, 0, 0.105, 0);
  cyl(g, 0.028, 0.34, M.steel, 0, 0.27, 0);
  cyl(g, 0.02, 0.1, M.steel, 0, 0.47, 0, { rt: 0.11, seg: 6 });
  add(g, new THREE.TorusGeometry(0.235, 0.006, 6, 64), M.inlay, SEALX, 0.082, 0, { rx: Math.PI / 2, cast: false });
  const seal = makeSeal(); seal.position.set(SEALX, 0.079, 0); seal.scale.set(1.22, 1.3, 1.22); g.add(seal);
  const vars = [];
  for (const v of (fixedVariant === undefined ? [0, 1] : [fixedVariant])) {
    const c = new THREE.Group(); c.position.y = 1.02;
    add(c, CG[v], CM[v], 0, 0, 0);
    c.add(new THREE.LineSegments(CE[v], v === 2 ? edgeMatDim : edgeMat));
    g.add(c); vars[v] = c;
  }
  g.userData = { seal, vars };
  return g;
}
function setCore(c, variant, sealed) { c.userData.vars.forEach((v, i) => { if (v) v.visible = i === variant; }); c.userData.seal.visible = sealed; }

const laneCores = []; for (let k = -4; k <= 3; k++) { const c = makeCore(); c.userData.k = k; scene.add(c); laneCores.push(c); }
const plinths = [], plinthCores = [];
function makePlinth(parent) {          // telescoping display plinth: sleeve + inner column + top slab
  const p = new THREE.Group();
  add(p, new THREE.BoxGeometry(2.0, BT - 0.13, 1.7), M.plinth, 0, 0.07 + (BT - 0.13) / 2, 0);
  box(p, 1.88, 0.07, 1.58, M.stoneDark, 0, 0.035, 0); p.userData.blob = blob(p, 0, 0, 3.4, 3.1, 0.8);
  const top = new THREE.Group(); p.add(top);
  box(top, 2.0, 0.06, 1.7, M.plinth, 0, -0.03, 0);
  box(top, 1.8, 1.0, 1.5, M.plinthIn, 0, -0.56, 0);
  box(top, 1.82, 0.012, 1.52, M.gold, 0, -0.075, 0, { cast: false });          // a fine gold line under the slab
  add(top, new THREE.RingGeometry(0.56, 0.585, 96), M.inlay, 0, 0.004, 0, { rx: -Math.PI / 2, cast: false });
  top.position.y = BT; p.userData.top = top; parent.add(p); return p;
}
for (let j = -1; j <= 5; j++) {
  const p = makePlinth(scene); p.userData.j = j; plinths.push(p);
  if (j >= 0) { const c = makeCore(); c.userData.j = j; scene.add(c); plinthCores.push(c); }
}
// floor: track of the plinth lane and the hatch the next plinth rises from
for (const o of [-0.5, 0.5]) box(scene, 0.03, 0.006, 26, M.inlay, DOCK.x + o, 0.004, DOCK.z - 13, { cast: false });
{ const sh = new THREE.Shape(); sh.moveTo(-1.08, -0.93); sh.lineTo(1.08, -0.93); sh.lineTo(1.08, 0.93); sh.lineTo(-1.08, 0.93); sh.closePath();
  const ho = new THREE.Path(); ho.moveTo(-1.04, -0.89); ho.lineTo(-1.04, 0.89); ho.lineTo(1.04, 0.89); ho.lineTo(1.04, -0.89); ho.closePath(); sh.holes.push(ho);
  add(scene, new THREE.ShapeGeometry(sh), M.inlay, DOCK.x, 0.005, DOCK.z, { rx: -Math.PI / 2, cast: false }); }

// ================================================================ 1. SCAN RING (cyan)
const ringCar = new THREE.Group(); scene.add(ringCar);
const sheetMat = new THREE.MeshBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.05, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
const ringGlowMat = glowMat(C.cyan);
{
  const RY = 1.58, RR = 1.5;
  add(ringCar, new THREE.TorusGeometry(RR, 0.085, 20, 128), M.lacL, 0, RY, 0);
  for (const o of [0.05, -0.05]) add(ringCar, new THREE.TorusGeometry(RR + 0.09, 0.012, 6, 128), M.steel, 0, RY, o, { cast: false });
  add(ringCar, new THREE.TorusGeometry(RR - 0.088, 0.016, 8, 128), ringGlowMat, 0, RY, 0, { cast: false });
  for (let i = 0; i < 16; i++) {
    const a = (i + 0.5) / 16 * Math.PI * 2; if (Math.sin(a) < -0.86) continue;
    box(ringCar, 0.2, 0.13, 0.26, M.cobalt, Math.cos(a) * (RR + 0.02), RY + Math.sin(a) * (RR + 0.02), 0, { rz: a + Math.PI / 2 });
    box(ringCar, 0.1, 0.02, 0.28, M.steel, Math.cos(a) * (RR + 0.09), RY + Math.sin(a) * (RR + 0.09), 0, { rz: a + Math.PI / 2, cast: false });
    box(ringCar, 0.05, 0.012, 0.264, ringGlowMat, Math.cos(a) * (RR + 0.087), RY + Math.sin(a) * (RR + 0.087), 0, { rz: a + Math.PI / 2, cast: false });
  }
  const sheet = new THREE.Mesh(new THREE.CircleGeometry(RR - 0.1, 96), sheetMat); sheet.position.y = RY; ringCar.add(sheet);
  for (const sx of [-1, 1]) { box(ringCar, 0.34, 0.5, 0.7, M.lac, sx * (RR + 0.02), 0.27, 0); box(ringCar, 0.4, 0.06, 0.8, M.steel, sx * (RR + 0.02), 0.05, 0); box(ringCar, 0.345, 0.03, 0.5, ringGlowMat, sx * (RR + 0.02), 0.4, 0, { cast: false }); }
  for (const sx of [-1, 1]) { for (const o of [-0.1, 0.1]) box(scene, 0.07, 0.03, 3.4, M.steel, sx * (RR + 0.02) + o, 0.015, ST[0], { cast: false });
    for (const o of [-1.7, 1.7]) box(scene, 0.5, 0.05, 0.12, M.dark, sx * (RR + 0.02), 0.025, ST[0] + o); }
}

// ================================================================ 2. CALIPER (azure): post behind the bench, beam over it
const jawL = new THREE.Group(), jawR = new THREE.Group(), probe = new THREE.Group();
const azGlow = glowMat(C.azure, 1.25);
{
  const z = ST[1], g = new THREE.Group(); g.position.z = z; scene.add(g);
  box(g, 0.7, 0.1, 0.9, M.dark, -1.75, 0.05, 0);
  box(g, 0.2, 3.3, 0.26, M.lac, -1.75, 1.7, 0);
  box(g, 0.24, 0.5, 0.3, M.cobalt, -1.75, 0.35, 0);
  box(g, 0.02, 2.2, 0.03, azGlow, -1.645, 1.9, 0.1, { cast: false });
  const tick = tickTexture(2048, 64, 16, '#eaf2ff', '#16307e');
  const face = std({ map: tick, roughness: 0.4, metalness: 0.5, emissive: 0x16307e, emissiveIntensity: 0.25 });
  const beam = new THREE.Mesh(new THREE.BoxGeometry(3.5, 0.26, 0.1), [M.cobalt, M.cobalt, M.cobalt, M.cobalt, face, face]); beam.position.set(-0.25, 3.12, 0); beam.castShadow = true; g.add(beam);
  box(g, 3.5, 0.03, 0.14, M.steel, -0.25, 3.265, 0, { cast: false });
  box(g, 0.06, 0.34, 0.16, M.steel, 1.5, 3.12, 0);
  const tick2 = tickTexture(256, 64, 12, '#16307e', '#e6ecff');
  for (const [jaw, s] of [[jawL, -1], [jawR, 1]]) {
    const f2 = std({ map: tick2, roughness: 0.4, metalness: 0.4 });
    const sl = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.4, 0.18), [M.steel, M.steel, M.steel, M.steel, f2, f2]); sl.position.set(s * 0.19, 3.12, 0); sl.castShadow = true; jaw.add(sl);
    cyl(jaw, 0.035, 0.08, M.dark, s * 0.19, 3.36, 0, { seg: 12 });
    const sh = new THREE.Shape(); sh.moveTo(0, 2.93); sh.lineTo(s * 0.3, 2.93); sh.lineTo(s * 0.3, 2.5); sh.lineTo(s * 0.1, 1.9); sh.lineTo(s * 0.06, 1.2); sh.lineTo(0, 1.12); sh.lineTo(0, 2.93);
    const bg = new THREE.ExtrudeGeometry(sh, { depth: 0.07, bevelEnabled: false }); bg.translate(0, 0, -0.035);
    add(jaw, bg, M.steel, 0, 0, 0);
    box(jaw, 0.022, 0.62, 0.2, azGlow, s * 0.012, 1.55, 0, { cast: false });          // lit measuring face
    g.add(jaw);
  }
  cyl(probe, 0.022, 1.3, M.steel, 0, 0.65, 0, { seg: 10 }); cyl(probe, 0.09, 0.03, azGlow, 0, 0.015, 0, { seg: 24, cast: false });
  box(probe, 0.16, 0.2, 0.2, M.cobalt, 0, 1.2, 0);
  g.add(probe);
}

// ================================================================ 3. BALANCE (magenta): a see-saw through the bench gap, reference block on the near arm
const seesaw = new THREE.Group(), needle = new THREE.Group();
const mgGlow = glowMat(C.magenta, 1.2);
{
  const z = ST[2], L0 = -PIV.x - 0.2, L1 = BLK + 0.45;       // beam extent in pivot-local x
  seesaw.position.set(PIV.x, PIV.y, z); scene.add(seesaw);
  box(seesaw, L1 - L0, 0.12, 0.2, M.lac, (L0 + L1) / 2, 0, 0);
  box(seesaw, L1 - L0, 0.02, 0.05, M.steel, (L0 + L1) / 2, 0.07, 0, { cast: false });
  box(seesaw, L1 - L0, 0.016, 0.012, mgGlow, (L0 + L1) / 2, 0.02, 0.102, { cast: false });
  box(seesaw, 2.0, 0.1, 1.62, M.stone, -PIV.x, BT - PIV.y - 0.05, 0);
  add(seesaw, new THREE.RingGeometry(0.56, 0.585, 96), M.inlay, -PIV.x, BT - PIV.y + 0.004, 0, { rx: -Math.PI / 2, cast: false });
  box(seesaw, 0.5, 0.08, 0.5, M.dark, -PIV.x, 0.09, 0);
  box(seesaw, 0.78, 0.06, 0.78, M.lacL, BLK, 0.09, 0);
  const blk = box(seesaw, 0.62, 0.62, 0.62, M.steel, BLK, 0.43, 0);
  blk.add(new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(0.624, 0.624, 0.624)), edgeMat));
  cyl(seesaw, 0.035, 0.06, M.dark, BLK, 0.77, 0, { seg: 12 }); add(seesaw, new THREE.TorusGeometry(0.07, 0.014, 8, 24), M.steel, BLK, 0.86, 0);
  cyl(seesaw, 0.06, 0.34, M.steel, 0, 0, 0, { rx: Math.PI / 2, seg: 20 });
  const g = new THREE.Group(); g.position.set(PIV.x, 0, z); scene.add(g);
  box(g, 1.0, 0.06, 1.0, M.dark, 0, 0.03, 0);
  for (const sz of [-1, 1]) { const f = cyl(g, 0.3, PIV.y - 0.06, M.cobalt, 0, 0.06 + (PIV.y - 0.06) / 2, sz * 0.2, { rt: 0.05, seg: 4, ry: Math.PI / 4 }); f.scale.z = 0.4; }
  box(g, 0.05, 1.5, 0.05, M.lac, 0, 0.8, -0.3);
  const dt = canvasTex(512, 256, (d) => {
    d.translate(256, 300);
    d.fillStyle = '#1a1460'; d.beginPath(); d.arc(0, 0, 270, -Math.PI * 0.78, -Math.PI * 0.22); d.arc(0, 0, 170, -Math.PI * 0.22, -Math.PI * 0.78, true); d.closePath(); d.fill();
    d.strokeStyle = hex(C.magenta); d.lineWidth = 4; d.stroke();
    for (let i = -10; i <= 10; i++) { const a = -Math.PI / 2 + i * 0.075; const big = i % 5 === 0; d.strokeStyle = big ? '#ffffff' : '#f0a8ff'; d.lineWidth = big ? 5 : 3; d.beginPath(); d.moveTo(Math.cos(a) * 258, Math.sin(a) * 258); d.lineTo(Math.cos(a) * (big ? 212 : 232), Math.sin(a) * (big ? 212 : 232)); d.stroke(); }
    d.fillStyle = hex(C.magenta); d.beginPath(); d.moveTo(-10, -198); d.lineTo(10, -198); d.lineTo(0, -180); d.fill();
  });
  const dialG = new THREE.Group(); dialG.position.set(0, 0, -0.28); dialG.rotation.y = 0.55; g.add(dialG);     // turned towards the camera
  const dial = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 0.75), new THREE.MeshBasicMaterial({ map: dt, transparent: true, side: THREE.DoubleSide, alphaTest: 0.3 }));
  dial.position.set(0, 1.62, 0); dialG.add(dial);
  needle.position.set(0, PIV.y, 0.03); dialG.add(needle);
  box(needle, 0.02, 1.42, 0.012, M.white, 0, 0.71, 0, { cast: false });
  cyl(needle, 0.05, 0.03, M.steel, 0, 0, 0, { rx: Math.PI / 2, seg: 16 });
}

// ================================================================ 4. STAMP PRESS (amber): column on the near side, arm over the seal tab
const ram = new THREE.Group(), wheel = new THREE.Group();
const amGlow = glowMat(C.amber, 1.2);
{
  const z = ST[3], g = new THREE.Group(); g.position.set(0, 0, z); scene.add(g);
  const CX = 1.42, CZ = -0.55;
  box(g, 0.62, 0.12, 0.9, M.dark, CX, 0.06, CZ);
  box(g, 0.3, 3.0, 0.42, M.lac, CX, 1.6, CZ);
  box(g, 0.36, 0.5, 0.48, M.cobalt, CX, 0.37, CZ);
  box(g, 0.02, 2.2, 0.03, amGlow, CX - 0.155, 1.9, CZ + 0.12, { cast: false });
  // arm from the column to the ram (in plan, at an angle)
  const dx = SEALX - 0.25 - CX, dz = 0 - CZ, len = Math.hypot(dx, dz) + 0.5, ang = Math.atan2(-dz, dx);
  const arm = new THREE.Group(); arm.position.set((CX + SEALX - 0.25) / 2, 3.15, CZ / 2); arm.rotation.y = ang; g.add(arm);
  box(arm, len, 0.36, 0.44, M.lac, 0, 0, 0);
  box(arm, len, 0.03, 0.48, M.steel, 0, 0.195, 0, { cast: false }); box(arm, len, 0.03, 0.48, M.steel, 0, -0.195, 0, { cast: false });
  box(arm, len * 0.7, 0.02, 0.445, amGlow, 0, -0.09, 0, { cast: false });
  cyl(g, 0.2, 0.62, M.cobalt, SEALX, 2.72, 0);
  for (const y of [2.42, 2.9]) add(g, new THREE.TorusGeometry(0.2, 0.018, 8, 48), M.steel, SEALX, y, 0, { rx: Math.PI / 2, cast: false });
  add(g, new THREE.TorusGeometry(0.202, 0.012, 8, 48), amGlow, SEALX, 2.66, 0, { rx: Math.PI / 2, cast: false });
  wheel.position.set(SEALX, 3.62, 0); g.add(wheel);
  add(wheel, new THREE.TorusGeometry(0.33, 0.026, 10, 64), M.steel, 0, 0, 0, { rx: Math.PI / 2 });
  for (let i = 0; i < 4; i++) cyl(wheel, 0.016, 0.66, M.steel, 0, 0, 0, { rz: Math.PI / 2, ry: i * Math.PI / 4, seg: 8 });
  cyl(wheel, 0.06, 0.1, M.dark, 0, 0, 0, { seg: 16 });
  cyl(g, 0.03, 0.34, M.steel, SEALX, 3.46, 0, { seg: 12 });
  ram.position.set(SEALX, 0, 0); g.add(ram);
  cyl(ram, 0.07, 1.9, M.steel, 0, 1.25, 0, { seg: 24 });
  cyl(ram, 0.21, 0.2, M.dark, 0, 0.19, 0, { rt: 0.14 });
  cyl(ram, 0.215, 0.085, M.cobalt, 0, 0.045, 0);
  cyl(ram, 0.19, 0.012, M.gold, 0, 0.002, 0, { cast: false });
  add(ram, new THREE.TorusGeometry(0.215, 0.012, 8, 48), M.steel, 0, 0.09, 0, { rx: Math.PI / 2, cast: false });
}

// ================================================================ ROPED-OFF CORE (no seal), in cool shadow
const ROPED = { x: 3.3, z: -11.9 };
{
  const g = new THREE.Group(); g.position.set(ROPED.x, 0, ROPED.z); scene.add(g);
  box(g, 2.0, BT - 0.07, 1.7, M.wallBlue, 0, 0.07 + (BT - 0.07) / 2, 0); box(g, 1.88, 0.07, 1.58, M.stoneDark, 0, 0.035, 0); blob(g, 0, 0, 3.3, 3.0, 0.75);
  const c = makeCore(2); c.position.y = BT; setCore(c, 2, false); g.add(c);
  const R = 1.42, posts = [];
  for (let i = 0; i < 4; i++) {
    const a = Math.PI / 4 + i * Math.PI / 2 + 0.3; const x = Math.cos(a) * R, z = Math.sin(a) * R; posts.push([x, z]);
    cyl(g, 0.17, 0.04, M.dark, x, 0.02, z); cyl(g, 0.14, 0.03, M.steel, x, 0.05, z);
    cyl(g, 0.026, 1.02, M.steel, x, 0.55, z, { seg: 12 });
    add(g, new THREE.SphereGeometry(0.055, 20, 14), M.steel, x, 1.1, z);
    add(g, new THREE.TorusGeometry(0.035, 0.008, 6, 20), M.steel, x, 1.0, z, { rx: Math.PI / 2, cast: false });
  }
  for (let i = 0; i < 4; i++) {
    const a = posts[i], b = posts[(i + 1) % 4], pts = [];
    for (let k = 0; k <= 16; k++) { const s = k / 16; const sag = 0.3 * (1 - Math.pow(2 * s - 1, 2)); pts.push(new THREE.Vector3(mix(a[0], b[0], s), 1.0 - sag, mix(a[1], b[1], s))); }
    add(g, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 48, 0.024, 10), M.rope, 0, 0, 0);
  }
}

// ================================================================ LIGHTS
scene.add(new THREE.HemisphereLight(0x5a6ad8, 0x0c0830, 0.34));
// key: high, from behind, so that soft shadows fall towards the camera
const key = new THREE.DirectionalLight(0xdfe6ff, 1.05);
key.target.position.set(-1.0, 0, -6.5); key.position.set(-1.0 - 8, 14, -6.5 - 6); scene.add(key, key.target);
key.castShadow = true; const SM = +(Q.get('sm') || (PR > 1.5 ? 4096 : 2048)); key.shadow.mapSize.set(SM, SM);
Object.assign(key.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 40 }); key.shadow.camera.updateProjectionMatrix();
key.shadow.bias = -0.0006; key.shadow.normalBias = 0.02;
const fill = new THREE.DirectionalLight(0x9aa6ff, 0.42); fill.position.set(10, 6, 8); fill.target.position.set(-1, 1, -6); scene.add(fill, fill.target);
function pendant(x, z, col, inten, ang = 0.5) {
  const g = new THREE.Group(); g.position.set(x, 0, z); scene.add(g);
  cyl(g, 0.012, 6, M.steel, 0, 8.1, 0, { seg: 6, cast: false });
  cyl(g, 0.34, 0.3, M.dark, 0, 5.0, 0, { rt: 0.07, cast: false });
  add(g, new THREE.TorusGeometry(0.34, 0.012, 6, 48), M.steel, 0, 4.85, 0, { rx: Math.PI / 2, cast: false });
  add(g, new THREE.CircleGeometry(0.3, 40), glowMat(col, 1.1), 0, 4.852, 0, { rx: Math.PI / 2, cast: false });
  if (inten > 0) { const s = new THREE.SpotLight(col, inten, 14, ang, 0.9, 1.4); s.position.set(x, 4.8, z); s.target.position.set(x, 0, z); scene.add(s, s.target); }
}
pendant(0, ST[0], C.cyan, 150);
pendant(0, ST[1], C.azure, 230);
pendant(0, ST[2], C.magenta, 170);
pendant(0.25, ST[3], C.amber, 150);
pendant(DOCK.x, DOCK.z - PITCH * 0.5, 0xffe9c4, 120, 0.75);        // approved row: soft warm white
pendant(DOCK.x, DOCK.z - PITCH * 2.5, 0xffe9c4, 110, 0.75);
// coloured light spilling on the floor beside each station (painted pools with real falloff)
const poolTex = canvasTex(128, 128, (g) => { const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(255,255,255,0.9)'); gr.addColorStop(0.5, 'rgba(255,255,255,0.3)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); });
[[C.cyan, ST[0]], [C.azure, ST[1]], [C.magenta, ST[2]], [C.amber, ST[3]]].forEach(([c, z]) => {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(7.5, 5.2), new THREE.MeshBasicMaterial({ map: poolTex, color: c, transparent: true, opacity: 0.2, depthWrite: false, blending: THREE.AdditiveBlending }));
  m.rotation.x = -Math.PI / 2; m.position.set(0.6, 0.006, z); m.renderOrder = 2; scene.add(m);
});

// ================================================================ ANIMATION
const camTarget = new THREE.Vector3();
function draw(t, T) {
  T = T || 12;
  const tt = ((t % T) + T) % T;
  const step = Math.floor(tt / P + 1e-9), tau = (tt - step * P) / P;
  const ph = Math.PI * 2 * tt / T;

  // camera: a slow elliptical dolly along the line (one cycle per loop)
  camera.position.set(7.6 + 0.35 * Math.sin(ph), 3.9 + 0.12 * Math.sin(ph + 1.0), 4.4 - 0.8 * Math.cos(ph));
  camTarget.set(-1.75, 1.2, -6.2 - 0.25 * Math.cos(ph));
  camera.lookAt(camTarget);

  const eL = sst(0.04, 0.44, tau);            // bench advance
  const eP = sst(0.0, 0.24, tau);             // plinth lane advance

  // 1 ring: out and back over the core with the light band on
  const s1 = clamp((tau - 0.47) / 0.5, 0, 1);
  const ringZ = ST[0] - 0.95 + 1.9 * (0.5 - 0.5 * Math.cos(Math.PI * 2 * s1));
  ringCar.position.z = ringZ;
  const amp = sst(0.47, 0.53, tau) * (1 - sst(0.91, 0.97, tau));
  scanU.uScanZ.value = ringZ; scanU.uScanAmp.value = amp * 1.6;
  sheetMat.opacity = 0.02 + 0.09 * amp;
  ringGlowMat.color.set(C.cyan).multiplyScalar(0.45 + 0.85 * amp);

  // 2 caliper: jaws close, hold, open; probe touches the top
  const cj = sst(0.47, 0.62, tau) * (1 - sst(0.82, 0.95, tau));
  const jx = mix(1.22, 0.50, cj);
  jawL.position.x = -jx; jawR.position.x = jx;
  const cp = sst(0.52, 0.66, tau) * (1 - sst(0.80, 0.93, tau));
  probe.position.y = mix(2.7, BT + 1.02 + 0.5, cp);

  // 3 balance: dips to the core side, swings, settles level
  const sb = clamp((tau - 0.46) / 0.52, 0, 1);
  const env = sst(0, 0.10, sb) * (1 - sst(0.72, 1.0, sb));
  const theta = 0.062 * env * Math.exp(-2.6 * sb) * Math.cos(Math.PI * 2 * 2.0 * sb);
  seesaw.rotation.z = theta; needle.rotation.z = theta * 5.5;

  // 4 stamp: ram down, press, up
  const down = sst(0.49, 0.62, tau), up = sst(0.70, 0.88, tau);
  const ramY = mix(1.72, BT + 0.082, down * (1 - up));
  ram.position.y = ramY; wheel.rotation.y = (1.72 - ramY) * 3.2;
  const stamped = tau >= 0.66;

  // cores on the bench
  const rise = mix(BT, PH, sst(0.56, 0.9, tau));
  for (const c of laneCores) {
    const k = c.userData.k, p = lane(k + eL);
    c.position.set(p.x, BT, p.z); c.rotation.z = 0;
    setCore(c, (((k - step) % 2) + 2) % 2, k === 3 || (k === 2 && stamped));
    if (k === 1 && theta !== 0) {                // riding the see-saw pad
      const dx = 0 - PIV.x, dy = BT - PIV.y, cs = Math.cos(theta), sn = Math.sin(theta);
      c.position.x = PIV.x + dx * cs - dy * sn; c.position.y = PIV.y + dx * sn + dy * cs; c.rotation.z = theta;
    }
    if (k === 3) c.position.y = rise;
  }
  // plinth lane: the next empty plinth rises out of the floor hatch at the dock
  const emerge = sst(0.17, 0.37, tau);
  for (const p of plinths) {
    const j = p.userData.j;
    if (j < 0) { p.position.set(DOCK.x, mix(-BT - 0.03, 0, emerge), DOCK.z); p.userData.top.position.y = rise; p.userData.blob.material.opacity = 0.8 * emerge; p.userData.blob.position.y = 0.004 - p.position.y; }
    else { p.position.set(DOCK.x, 0, DOCK.z - PITCH * (j + eP)); p.userData.top.position.y = PH; }
  }
  for (const c of plinthCores) {
    const j = c.userData.j;
    c.position.set(DOCK.x, PH, DOCK.z - PITCH * (j + eP));
    setCore(c, (((4 + j - step) % 2) + 2) % 2, true);
  }
  renderer.render(scene, camera);
}
window.draw = draw;
draw(0, 12);
window.__ready();
