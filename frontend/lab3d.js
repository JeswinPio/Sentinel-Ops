// Sentinel-Ops 3D: a server room built from the real lab, and a cinematic replay of any incident's real timeline.
// Skills used: threejs-fundamentals (renderer, loop, cleanup), threejs-lighting (RoomEnvironment IBL, shadows, physical
// point lights), threejs-materials (PBR racks, emissive LEDs), threejs-postprocessing (bloom), threejs-interaction
// (OrbitControls), motion-background (pause when hidden, reduced motion).
// API: Lab3D.mount(el, mode) · setLab(readings) · event(status, host) · play(incidentDetail) · preview(scenario) · evidence(configs)
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const STEPS = ["extract", "retrieve", "precheck", "plan", "enforce", "approval", "execute", "verify"];
const GATE_NAMES = ["Read alert", "Signed playbook", "Metrics agree", "Plan", "Contract check", "Approval", "Run fix", "Verify"];
const HOSTS = { "lab-postgres": { x: 7.2, z: -2.4, metric: "disk_used_percent", unit: "disk", limit: 90 },
                "lab-webapp": { x: 7.2, z: 0.4, metric: "cpu_used_percent", unit: "CPU", limit: 85 },
                "lab-nginx": { x: 7.2, z: 3.2, metric: "up", unit: "up", limit: null } };
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ease = (k) => 1 - Math.pow(1 - Math.min(1, Math.max(0, k)), 3);

// ---- shell: one WebGL context, moved between the page slots --------------------------------------------
const shell = document.createElement("div"); shell.className = "sim";
shell.innerHTML = `<div class="sim-labels"></div>
  <div class="sim-hud" hidden><div class="sim-cap"><b class="sim-step"></b><span class="sim-text"></span></div>
    <ol class="sim-track" aria-hidden="true">${GATE_NAMES.map((g) => `<li title="${g}"></li>`).join("")}</ol>
    <div class="sim-ctl"><button type="button" class="sim-btn" data-sim="replay">Replay</button><button type="button" class="sim-btn" data-sim="pause">Pause</button><button type="button" class="sim-btn" data-sim="speed">1×</button></div></div>
  <span class="sim-mode"></span>`;
let renderer;
try { renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" }); } catch { renderer = null; }
const canvas = renderer ? renderer.domElement : document.createElement("canvas");
canvas.className = "lab3d-canvas"; shell.prepend(canvas);
canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "3D server room: the lab servers, the eight Sentinel-Ops gates and the blockchain vault");
const labelsEl = shell.querySelector(".sim-labels"), hud = shell.querySelector(".sim-hud");
const capStep = shell.querySelector(".sim-step"), capText = shell.querySelector(".sim-text"), track = [...shell.querySelectorAll(".sim-track li")];
const modeTag = shell.querySelector(".sim-mode");

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, 2, 0.1, 200);
camera.position.set(-4, 9, 17);
const css = new CSS2DRenderer({ element: labelsEl });
let controls, composer, bloom;
if (renderer) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  const pmrem = new THREE.PMREMGenerator(renderer), room = new RoomEnvironment();
  scene.environment = pmrem.fromScene(room, 0.04).texture; room.dispose(); pmrem.dispose();
  controls = new OrbitControls(camera, labelsEl);   // the label layer sits on top, so it receives the pointer
  controls.enableDamping = true; controls.dampingFactor = 0.06; controls.target.set(0.5, 1.2, 0);
  controls.minDistance = 7; controls.maxDistance = 34; controls.maxPolarAngle = Math.PI * 0.46; controls.enablePan = false;
  controls.autoRotate = !REDUCED; controls.autoRotateSpeed = 0.35;
  composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  bloom = new UnrealBloomPass(new THREE.Vector2(512, 256), 0.85, 0.5, 0.82); composer.addPass(bloom);
  composer.addPass(new OutputPass());
}

// ---- theme --------------------------------------------------------------------------------------------------
const C = {};
function readTheme() {
  const probe = document.createElement("i"); document.body.append(probe);
  for (const k of ["signed", "waiting", "held", "marker", "info", "ink", "muted"]) { probe.style.color = `var(--${k})`; C[k] = new THREE.Color(getComputedStyle(probe).color); }
  probe.remove();
  const dark = matchMedia("(prefers-color-scheme: dark)").matches && document.documentElement.dataset.theme !== "light" || document.documentElement.dataset.theme === "dark";
  C.dark = dark;
  C.room = new THREE.Color(dark ? 0x07090d : 0xb9c0ca);
  scene.background = C.room; scene.fog = new THREE.Fog(C.room, 26, 60);
  scene.environmentIntensity = dark ? 0.35 : 0.6;
  if (bloom) { bloom.threshold = dark ? 0.72 : 0.92; bloom.strength = dark ? 0.95 : 0.55; }
  if (renderer) renderer.toneMappingExposure = dark ? 1.0 : 1.05;
  floorMat && (floorMat.color.set(dark ? 0x1a1e25 : 0x7d838d));
}
let floorMat;

// ---- textures drawn on canvas (no image files needed offline) -------------------------------------------------
function canvasTex(w, h, draw, repeat) {
  const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}
const tileTex = canvasTex(256, 256, (x, w, h) => {          // raised-floor tile: seam + perforated vent
  x.fillStyle = "#8a8f98"; x.fillRect(0, 0, w, h); x.fillStyle = "#9aa0a9"; x.fillRect(4, 4, w - 8, h - 8);
  x.fillStyle = "#5d626b"; for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) { x.beginPath(); x.arc(40 + i * 15, 40 + j * 15, 3, 0, 7); x.fill(); }
}, [24, 16]);
const bezelTex = canvasTex(256, 1024, (x, w, h) => {        // rack front: 42U of servers, drive bays, vents
  x.fillStyle = "#101318"; x.fillRect(0, 0, w, h);
  let y = 10;
  while (y < h - 30) {
    const u = [1, 1, 2, 2, 4][(y * 7) % 5] * 22;
    x.fillStyle = "#1c2129"; x.fillRect(10, y, w - 20, u - 3);
    x.fillStyle = "#252b35"; for (let b = 0; b < (u > 30 ? 10 : 6); b++) x.fillRect(18 + b * 20, y + 4, 14, u - 11);
    x.fillStyle = "#0b0d11"; x.fillRect(w - 50, y + 5, 34, u - 13);
    y += u;
  }
});
const bezelEmissive = canvasTex(256, 1024, (x, w, h) => { x.fillStyle = "#000"; x.fillRect(0, 0, w, h); });

// ---- the room -----------------------------------------------------------------------------------------------
const world = new THREE.Group(); scene.add(world);
floorMat = new THREE.MeshStandardMaterial({ map: tileTex, roughness: 0.38, metalness: 0.35 });
const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 40), floorMat);
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; world.add(floor);
readTheme();

const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(-6, 14, 8); key.castShadow = true;
Object.assign(key.shadow.camera, { left: -16, right: 16, top: 14, bottom: -14, near: 1, far: 44 });
key.shadow.mapSize.set(2048, 2048); key.shadow.normalBias = 0.03; world.add(key);
for (const [x, z, c] of [[-6, 0, 0x9fc3ff], [1, -1, 0xffffff], [7, 0, 0xbfe9ff]]) {
  const p = new THREE.PointLight(c, 60, 18, 2); p.position.set(x, 5.5, z); world.add(p);
  const panel = new THREE.Mesh(new THREE.BoxGeometry(3, 0.06, 0.5), new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xffffff, emissiveIntensity: 2.4 }));
  panel.position.set(x, 6.2, z); world.add(panel);
}
// overhead cable trays with lit strips
for (const z of [-3.6, 3.9]) {
  const tray = new THREE.Mesh(new THREE.BoxGeometry(20, 0.12, 0.5), new THREE.MeshStandardMaterial({ color: 0x2a2f38, metalness: 0.8, roughness: 0.35 }));
  tray.position.set(0.5, 4.4, z); world.add(tray);
  const strip = new THREE.Mesh(new THREE.BoxGeometry(20, 0.03, 0.06), new THREE.MeshStandardMaterial({ color: 0x66e0ff, emissive: 0x3ad0ff, emissiveIntensity: 1.6 }));
  strip.position.set(0.5, 4.33, z); world.add(strip);
}

const labels = [];
function tag(text, pos, cls = "") {
  const el = document.createElement("div"); el.className = `sim-tag ${cls}`; el.innerHTML = text;
  const o = new CSS2DObject(el); o.position.copy(pos); world.add(o); labels.push(o); return o;
}

const rackMat = new THREE.MeshStandardMaterial({ color: 0x1b1f26, metalness: 0.75, roughness: 0.38 });
const LEDS = [];
function rack(x, z, name, sub, opts = {}) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = opts.ry ?? -Math.PI / 2;
  const body = new THREE.Mesh(new RoundedBoxGeometry(1.25, 3.1, 1.6, 3, 0.05), rackMat);
  body.position.y = 1.55; body.castShadow = body.receiveShadow = true; g.add(body);
  const front = new THREE.Mesh(new THREE.PlaneGeometry(1.05, 2.9), new THREE.MeshStandardMaterial({ map: bezelTex, roughness: 0.6, metalness: 0.3, emissiveMap: bezelEmissive, emissive: 0xffffff, emissiveIntensity: 0 }));
  front.position.set(0, 1.55, 0.805); g.add(front);
  // activity LEDs: one instanced mesh per rack, blinking
  const n = 28, led = new THREE.InstancedMesh(new THREE.BoxGeometry(0.035, 0.022, 0.01), new THREE.MeshStandardMaterial({ color: 0x111111, emissive: 0xffffff, emissiveIntensity: 2.2, toneMapped: false }), n);
  const m = new THREE.Matrix4();
  for (let i = 0; i < n; i++) { m.makeTranslation(0.38 + (i % 2) * 0.06, 0.22 + Math.floor(i / 2) * 0.2, 0.812); led.setMatrixAt(i, m); led.setColorAt(i, C.signed); }
  g.add(led); LEDS.push({ led, n, state: "ok", seed: Math.random() * 10 });
  const beacon = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.14, 16), new THREE.MeshStandardMaterial({ color: 0x222222, emissive: C.signed.clone(), emissiveIntensity: 0.4, toneMapped: false }));
  beacon.position.set(0, 3.18, 0.55); g.add(beacon);
  world.add(g);
  const label = tag(`<b>${esc(name)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}`, new THREE.Vector3(x, 3.75, z));
  return { g, body, led: LEDS[LEDS.length - 1], beacon, label, front };
}

// monitoring row
const prom = rack(-8.2, -2.2, "Prometheus", "scrapes every 5 s", { ry: Math.PI / 2 });
const am = rack(-8.2, 1.2, "Alertmanager", "sends the alert", { ry: Math.PI / 2 });

// the lab servers, each with a glass metric tube showing its live reading
const servers = {};
for (const [host, h] of Object.entries(HOSTS)) {
  const r = rack(h.x, h.z, host, h.unit === "up" ? "running" : `${h.unit} —`);
  const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 2.6, 32, 1, true), new THREE.MeshPhysicalMaterial({ color: 0xffffff, transmission: 0.9, roughness: 0.05, thickness: 0.2, transparent: true, opacity: 0.35, side: THREE.DoubleSide }));
  tube.position.set(h.x - 1.05, 1.5, h.z + 0.6); world.add(tube);
  const liquid = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 1, 32), new THREE.MeshStandardMaterial({ color: C.signed, emissive: C.signed.clone(), emissiveIntensity: 0.9, roughness: 0.2, toneMapped: false }));
  liquid.position.set(h.x - 1.05, 0.2, h.z + 0.6); world.add(liquid);
  servers[host] = { ...r, tube, liquid, level: 0.4, target: 0.4, bad: false, value: null, h };
}

// the gates: scan arches along a lit data rail
const GX = STEPS.map((_, i) => -5.4 + i * 1.55);
const rail = new THREE.Mesh(new THREE.BoxGeometry(GX[7] - GX[0] + 4.6, 0.04, 0.34), new THREE.MeshStandardMaterial({ color: 0x0d1117, metalness: 0.6, roughness: 0.3 }));
rail.position.set((GX[0] + GX[7]) / 2 + 0.2, 0.02, 0); rail.receiveShadow = true; world.add(rail);
const railGlow = new THREE.Mesh(new THREE.BoxGeometry(GX[7] - GX[0] + 4.6, 0.02, 0.05), new THREE.MeshStandardMaterial({ color: 0x000000, emissive: C.info.clone(), emissiveIntensity: 1.2, toneMapped: false }));
railGlow.position.set(rail.position.x, 0.05, 0); world.add(railGlow);
const gates = STEPS.map((step, i) => {
  const g = new THREE.Group(); g.position.set(GX[i], 0, 0); g.rotation.y = Math.PI / 2;
  const frame = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.07, 16, 64, Math.PI), new THREE.MeshStandardMaterial({ color: 0x2b3240, metalness: 0.85, roughness: 0.25 }));
  frame.castShadow = true; g.add(frame);
  const glow = new THREE.Mesh(new THREE.TorusGeometry(0.92, 0.025, 8, 64, Math.PI), new THREE.MeshStandardMaterial({ color: 0x000000, emissive: C.info.clone(), emissiveIntensity: 0.35, toneMapped: false }));
  g.add(glow);
  const scan = new THREE.Mesh(new THREE.CircleGeometry(0.9, 48, 0, Math.PI), new THREE.MeshBasicMaterial({ color: C.info, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending }));
  g.add(scan);
  world.add(g);
  const label = tag(`<span>${i + 1}</span><em>${GATE_NAMES[i]}</em>`, new THREE.Vector3(GX[i], i % 2 ? 1.6 : 1.3, -0.9), "gate");
  return { g, glow, scan, label, flash: 0, tone: "info", state: "idle" };
});
tag("<b>Sentinel-Ops</b><small>eight gates every fix must pass</small>", new THREE.Vector3(GX[3], 2.6, 1.4));

// the blockchain vault: a stack of sealed blocks (anchors) behind glass
const vault = new THREE.Group(); vault.position.set(0.8, 0, -4.6); world.add(vault);
const vaultBase = new THREE.Mesh(new RoundedBoxGeometry(5.2, 0.3, 1.4, 3, 0.06), rackMat); vaultBase.position.y = 0.15; vaultBase.receiveShadow = true; vault.add(vaultBase);
const blockGeo = new RoundedBoxGeometry(0.5, 0.5, 0.5, 3, 0.06);
const blocks = [];
function addBlock(fresh) {
  const b = new THREE.Mesh(blockGeo, new THREE.MeshStandardMaterial({ color: C.marker, metalness: 0.4, roughness: 0.3, emissive: C.marker.clone(), emissiveIntensity: fresh ? 1.6 : 0.12 }));
  const i = blocks.length; b.position.set(-2.1 + (i % 8) * 0.6, 0.55 + Math.floor(i / 8) * 0.55, 0); b.castShadow = true; vault.add(b); blocks.push(b);
  if (blocks.length > 32) { vault.remove(blocks.shift()); blocks.forEach((x, k) => x.position.set(-2.1 + (k % 8) * 0.6, 0.55 + Math.floor(k / 8) * 0.55, 0)); }
  return b;
}
for (let i = 0; i < 12; i++) addBlock(false);
const vaultTag = tag("<b>Blockchain vault</b><small>approvals and audit anchors</small>", new THREE.Vector3(0.8, 3.0, -4.6));

// ---- the data hall around the lab: instanced rack rows, cables with data pulses, light beams, dust ----------
const UP = new THREE.Vector3(0, 1, 0);
const AISLES = [];
for (let i = 0; i < 13; i++) AISLES.push([-9.6 + i * 1.45, -8.4, 0]);                // back row, facing the room
for (let i = 0; i < 7; i++) AISLES.push([-12.6, -6.2 + i * 1.75, Math.PI / 2]);      // left wall
for (let i = 0; i < 7; i++) AISLES.push([12.4, -6.2 + i * 1.75, -Math.PI / 2]);      // right wall
const HALL_LEDS = 14;
const hallBodies = new THREE.InstancedMesh(new RoundedBoxGeometry(1.25, 3.1, 1.6, 2, 0.05), rackMat, AISLES.length);
const hallFaces = new THREE.InstancedMesh(new THREE.PlaneGeometry(1.05, 2.9), new THREE.MeshStandardMaterial({ map: bezelTex, roughness: 0.6, metalness: 0.3 }), AISLES.length);
const hallLeds = new THREE.InstancedMesh(new THREE.BoxGeometry(0.045, 0.028, 0.01), new THREE.MeshBasicMaterial({ toneMapped: false }), AISLES.length * HALL_LEDS);
{
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), one = new THREE.Vector3(1, 1, 1), off = new THREE.Vector3();
  AISLES.forEach(([x, z, ry], i) => {
    Q.setFromAxisAngle(UP, ry);
    hallBodies.setMatrixAt(i, M.compose(P.set(x, 1.55, z), Q, one));
    off.set(0, 0, 0.805).applyQuaternion(Q); hallFaces.setMatrixAt(i, M.compose(P.set(x, 1.55, z).add(off), Q, one));
    for (let k = 0; k < HALL_LEDS; k++) {
      off.set(0.38 + (k % 2) * 0.06, -1.3 + Math.floor(k / 2) * 0.4, 0.812).applyQuaternion(Q);
      hallLeds.setMatrixAt(i * HALL_LEDS + k, M.compose(P.set(x, 1.55, z).add(off), Q, one));
      hallLeds.setColorAt(i * HALL_LEDS + k, new THREE.Color(k % 5 ? 0x2ee59d : 0x3ab8ff));
    }
  });
  hallBodies.castShadow = hallBodies.receiveShadow = true;
  world.add(hallBodies, hallFaces, hallLeds);
}
// cables: dark sleeve plus a scrolling light dash, from each box up into the ceiling trays
const dashTex = canvasTex(128, 8, (x, w) => { const g = x.createLinearGradient(0, 0, w, 0); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(0.7, "rgba(255,255,255,.9)"); g.addColorStop(0.78, "rgba(255,255,255,0)"); x.fillStyle = g; x.fillRect(0, 0, w, 8); });
dashTex.wrapS = THREE.RepeatWrapping; dashTex.repeat.set(3, 1);
const cableMat = new THREE.MeshStandardMaterial({ color: 0x15181d, roughness: 0.7, metalness: 0.2 });
const pulseMat = new THREE.MeshBasicMaterial({ color: 0x55d6ff, map: dashTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false });
function cable(from, trayZ) {
  const pts = [from, from.clone().setY(3.8), new THREE.Vector3(from.x, 4.3, trayZ), new THREE.Vector3(from.x * 0.4 + 0.3, 4.36, trayZ)];
  const curve = new THREE.CatmullRomCurve3(pts);
  world.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.035, 6), cableMat));
  world.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.045, 6), pulseMat));
}
for (const [host, h] of Object.entries(HOSTS)) cable(new THREE.Vector3(h.x, 3.1, h.z), h.z < 0 ? -3.6 : 3.9);
cable(new THREE.Vector3(-8.2, 3.1, -2.2), -3.6); cable(new THREE.Vector3(-8.2, 3.1, 1.2), 3.9);
cable(new THREE.Vector3(-1.6, 0.3, -4.6), -3.6); cable(new THREE.Vector3(3.2, 0.3, -4.6), -3.6);
// soft light beams under the ceiling panels, with slow dust drifting through them
const beamTex = canvasTex(4, 64, (x, w, h) => { const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, "#fff"); g.addColorStop(1, "#000"); x.fillStyle = g; x.fillRect(0, 0, w, h); });
const cones = [];
for (const [x, z] of [[-6, 0], [1, -1], [7, 0]]) {
  const c = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 2.6, 6.1, 40, 1, true), new THREE.MeshBasicMaterial({ color: 0xcfe6ff, alphaMap: beamTex, transparent: true, opacity: 0.07, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
  c.position.set(x, 3.1, z); world.add(c); cones.push(c);
}
const dust = (() => {
  const n = 700, pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) pos.set([(Math.random() - 0.5) * 24, Math.random() * 6, (Math.random() - 0.5) * 15 - 1], i * 3);
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const p = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xdfeaff, size: 0.035, transparent: true, opacity: 0.45, depthWrite: false, blending: THREE.AdditiveBlending }));
  world.add(p); return p;
})();
// a glowing trail behind the replayed alert
const TRAIL = 18, trailPts = [];
const trail = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 10, 8), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }), TRAIL);
trail.frustumCulled = false; trail.count = 0; world.add(trail);

// ---- simulation actors ------------------------------------------------------------------------------------
const packetMat = (tone) => new THREE.MeshStandardMaterial({ color: 0x111111, emissive: C[tone].clone(), emissiveIntensity: 2.5, toneMapped: false });
const packetGeo = new THREE.CapsuleGeometry(0.16, 0.36, 8, 16);
const sim = { mesh: null, light: null, label: null, beats: [], t: 0, speed: 1, paused: false, playing: false, follow: null, shards: [], beams: [], extras: [] };
const ambient = [];   // background traffic (scrapes, live events)
function makePacket(tone, text) {
  const mesh = new THREE.Mesh(packetGeo, packetMat(tone)); mesh.rotation.z = Math.PI / 2;
  const light = new THREE.PointLight(C[tone], 6, 4, 2); mesh.add(light);
  world.add(mesh);
  const label = text ? tag(text, new THREE.Vector3(), "packet") : null;
  return { mesh, light, label };
}
function disposeActor(a) { if (!a) return; if (a.mesh) { world.remove(a.mesh); a.mesh.material.dispose(); } if (a.label) { world.remove(a.label); a.label.element.remove(); labels.splice(labels.indexOf(a.label), 1); } }
function beam(from, to, tone, opts = {}) {
  const curve = new THREE.QuadraticBezierCurve3(from, new THREE.Vector3((from.x + to.x) / 2, Math.max(from.y, to.y) + (opts.arc ?? 1.6), (from.z + to.z) / 2), to);
  const geo = new THREE.TubeGeometry(curve, 48, opts.r ?? 0.035, 8, false);
  const mat = new THREE.MeshStandardMaterial({ color: 0x000000, emissive: C[tone].clone(), emissiveIntensity: 2, transparent: true, opacity: 0.95, toneMapped: false });
  const m = new THREE.Mesh(geo, mat); geo.setDrawRange(0, 0); world.add(m);
  const b = { m, total: geo.index.count, t: 0, life: opts.life ?? 2.4, dur: opts.dur ?? 0.8, cut: opts.cut }; sim.beams.push(b); return b;
}
function shatter(pos, tone, n = 46) {
  const geo = new THREE.TetrahedronGeometry(0.07);
  for (let i = 0; i < n; i++) {
    const m = new THREE.Mesh(geo, packetMat(tone)); m.position.copy(pos); world.add(m);
    sim.shards.push({ m, v: new THREE.Vector3().randomDirection().multiplyScalar(2 + Math.random() * 3).add(new THREE.Vector3(0, 2, 0)), spin: Math.random() * 8, life: 2.2 });
  }
}
const gatePos = (i, y = 1.0) => new THREE.Vector3(GX[i], y, 0);
const hostTop = (host) => { const h = HOSTS[host] || HOSTS["lab-postgres"]; return new THREE.Vector3(h.x - 0.4, 1.8, h.z); };
const amOut = new THREE.Vector3(-7.4, 1.6, 1.2);

function setGate(i, state) {   // idle · pass · wait · held · stop
  const g = gates[i]; g.state = state; g.flash = 1;
  g.tone = { pass: "signed", wait: "waiting", held: "held", stop: "muted", idle: "info" }[state];
  g.label.element.dataset.state = state;
}
function setServer(host, pct, bad) {
  const s = servers[host]; if (!s) return; s.target = pct; s.bad = bad;
  s.label.element.querySelector("small").textContent = s.h.metric === "up" ? (pct > 0.5 ? "running" : "DOWN") : `${s.h.unit} ${Math.round(pct * 100)}%`;
  s.label.element.dataset.bad = bad;
}
function setLEDs(host, state) { const s = servers[host]; if (s) s.led.state = state; }
function caption(step, text, tone) {
  capStep.textContent = step; capText.textContent = text; hud.dataset.tone = tone || "";
}
function progress(i, state) { track.forEach((li, k) => { if (k === i) li.dataset.state = state; }); }

// ---- the replay script: built from one incident's real record -------------------------------------------------
function script(d) {
  const tl = d.timeline || [], beats = [];
  const host = d.instance in HOSTS ? d.instance : "lab-postgres";
  const a = d.alert || {}, unit = HOSTS[host].unit;
  const reached = (s) => tl.filter((e) => e.step === s);
  const blocked = (d.blocked || [])[0];
  const lastIdx = Math.max(-1, ...tl.map((e) => STEPS.indexOf(e.step)));
  const at = (sec, fn) => beats.push({ at: sec, fn });
  let t = 0;
  // 1. the fault happens on the real server
  at(t, () => {
    resetSim(); hud.hidden = false; track.forEach((li) => delete li.dataset.state);
    const val = Number(a.value ?? 0);
    if (a.metric === "up" || host === "lab-nginx") setServer(host, 0.03, true); else setServer(host, Math.min(1, val / 100), true);
    setLEDs(host, "fault"); sim.follow = { target: hostTop(host), dist: 9 };
    if (!REDUCED) camera.position.set(-15, 14, 22);   // swoop in from high above the hall
    caption("The fault", a.message || (a.metric ? `${a.metric} = ${a.value} on ${host}` : `An alert on ${host} (details from this earlier run were not kept)`), "held");
  });
  t += 1.8;
  at(t, () => {
    beam(hostTop(host), prom.g.position.clone().setY(2.4), "info", { arc: 2.4, life: 1.6 });
    caption("Prometheus sees it", `${a.metric} = ${a.value} on ${host}. Alertmanager raises the alert.`, "info");
    am.led.state = "fault";
  });
  t += 1.6;
  at(t, () => {
    const p = makePacket(a.logs?.length ? "held" : "waiting", `<b>Alert</b> ${esc(a.metric)} = ${esc(a.value)}${a.logs?.length ? `<small>+ ${a.logs.length} log line(s), untrusted</small>` : ""}`);
    sim.mesh = p.mesh; sim.light = p.light; sim.label = p.label; sim.mesh.position.copy(amOut);
    sim.follow = { obj: sim.mesh, dist: 7.5 };
    caption("The alert arrives", "The alert enters Sentinel-Ops. From here only signed, typed data decides anything.", "waiting");
  });
  t += 0.6;
  // 2. each gate the real run reached, in order, with the real detail text
  let pos = amOut.clone();
  const stopAt = lastIdx;
  for (let i = 0; i <= Math.max(0, stopAt); i++) {
    const events = reached(STEPS[i]);
    if (!events.length) continue;
    const from = pos.clone(), to = gatePos(i);
    const move = 1.1;
    at(t, () => { sim.move = { from, to, t: 0, dur: move }; });
    t += move;
    const isLast = i === stopAt;
    const detail = events.map((e) => e.detail).join(" · ");
    let state = "pass";
    if (isLast && d.status === "WAITING_FOR_APPROVAL") state = "wait";
    else if (isLast && d.status === "BLOCKED") state = "held";
    else if (isLast && ["ESCALATED", "DENIED", "EXPIRED", "FAILED"].includes(d.status) && STEPS[i] !== "verify") state = "stop";
    else if (STEPS[i] === "verify" && (d.verification || []).some((c) => !c.ok)) state = "held";
    const tone = { pass: "signed", wait: "waiting", held: "held", stop: "muted" }[state];
    at(t, () => { setGate(i, state); progress(i, state); caption(`${i + 1} · ${GATE_NAMES[i]}`, detail, tone); });
    // gate-specific moments
    if (STEPS[i] === "extract" && a.logs?.length) {
      at(t + 0.3, () => { sim.label && (sim.label.element.innerHTML = `<b>Typed fields only</b> ${esc(a.metric)} = ${esc(a.value)}<small>log text quarantined as untrusted</small>`); sim.mesh.material.emissive.copy(C.waiting); });
    }
    if (STEPS[i] === "precheck") at(t, () => beam(prom.g.position.clone().setY(2.6), to.clone().setY(1.9), state === "pass" ? "signed" : "muted", { arc: 2, life: 1.8 }));
    if (STEPS[i] === "approval") {
      const ops = d.ledger?.operators || 3, by = d.ledger?.approved_by || [];
      const signed = events.some((e) => /approved by/.test(e.detail));
      at(t + 0.2, () => {
        for (let k = 0; k < ops; k++) {
          const ok = by.includes(k + 1) || (signed && k < (d.ledger?.threshold || 2));
          const key = new THREE.Mesh(new THREE.OctahedronGeometry(0.22), packetMat(ok ? "signed" : "muted"));
          key.position.set(GX[i] - 0.6 + k * 0.6, 2.4, 1.2); world.add(key); sim.extras.push(key);
          if (ok) beam(key.position.clone(), vault.position.clone().setY(1.2), "marker", { arc: 1.2, life: 1.6, r: 0.025 });
        }
        if (signed) setTimeout(() => addBlock(true), 900 / sim.speed);
      });
    }
    if (STEPS[i] === "execute") {
      const obs = (d.verification || [])[0]?.observed;
      at(t + 0.2, () => {
        beam(to.clone().setY(1.4), hostTop(host), "signed", { arc: 1.4, life: 2.2, r: 0.05 });
        sim.follow = { target: hostTop(host), dist: 8 };
        if (obs != null) setServer(host, Math.min(1, Number(obs) / 100), (d.verification || []).some((c) => !c.ok));
        else if (host === "lab-nginx") setServer(host, 0.85, false);
        setLEDs(host, "work");
      });
      t += 1.6;
    }
    if (STEPS[i] === "verify") {
      at(t + 0.3, () => {
        const v = d.verification || [];
        const ok = v.every((c) => c.ok);
        caption("8 · Verify", v.length ? v.map((c) => `${c.promql} ${c.op} ${c.value}: measured ${c.observed} → ${c.ok ? "holds" : "FAILS"}`).join(" · ") : detail, ok ? "signed" : "held");
        setLEDs(host, ok ? "ok" : "fault");
        if (!ok) { beam(hostTop(host), gatePos(7, 1.4), "held", { arc: 1, life: 2 }); }
        else addBlock(true);
      });
    }
    pos = to;
    t += isLast ? 0.4 : 0.9;
  }
  // 3. the outcome
  if (d.status === "BLOCKED") {
    at(t, () => {
      shatter(sim.mesh.position.clone(), "held");
      sim.mesh.visible = false; sim.label && (sim.label.visible = false);
      if (blocked) {
        const tool = blocked.call?.tool?.value ?? blocked.call?.tool;
        const argTarget = Object.values(blocked.call?.args || {}).map((v) => v?.value ?? v).find((v) => typeof v === "string" && v in HOSTS);
        const src = blocked.taint_sources?.[0] || "planner";
        const line = /^log_line\[(\d+)/.exec(src); const text = line ? (a.logs || [])[Number(line[1])] : a.message;
        const t2 = tag(`<b>Injected from ${esc(src)}</b>${esc(text || "")}`, gatePos(4, 2.7), "threat"); sim.extras.push(t2);
        if (argTarget) beam(gatePos(4, 1.2), hostTop(argTarget), "held", { arc: 1.5, life: 3, cut: 0.45 });
        caption("Attack held · nothing ran", `${tool}(${Object.entries(blocked.call?.args || {}).map(([k, v]) => `${k}=${v?.value ?? v}`).join(", ")}) ${blocked.reason}.`, "held");
      } else caption("Tampered playbook refused", "The playbook's Ed25519 signature no longer matches, so nothing it says is trusted. Nothing ran.", "held");
      setLEDs(host, "fault");
    });
  } else if (d.status === "WAITING_FOR_APPROVAL") {
    at(t, () => caption("Waiting for operators", `Needs ${d.ledger?.threshold || 2} of ${d.ledger?.operators || 3} operators to sign on the blockchain before the fix may run.`, "waiting"));
  } else if (d.status === "RESOLVED") {
    at(t, () => { caption("Fixed and verified", "The fix ran and the live metrics prove recovery. The audit head is sealed into the vault.", "signed"); sim.follow = { target: vault.position.clone().setY(1.4), dist: 9 }; addBlock(true); });
  } else {
    at(t, () => {
      const executed = tl.some((e) => e.step === "execute");
      caption("Handed to a human", executed ? "Recovery could not be verified, so the change was rolled back and a person takes over." : "The metrics did not confirm the alert, so nothing ran and a person takes over.", "muted");
      if (sim.mesh) { sim.mesh.material.emissive.copy(C.muted); sim.light.color.copy(C.muted); }
    });
  }
  at(t + 4, () => { sim.playing = false; sim.follow = null; controls && (controls.autoRotate = !REDUCED); });
  return beats;
}

function resetSim() {
  disposeActor(sim); sim.mesh = sim.light = sim.label = null; sim.move = null;
  sim.extras.forEach((x) => { world.remove(x); if (x.isCSS2DObject) x.element.remove(); }); sim.extras = [];
  sim.beams.forEach((b) => { world.remove(b.m); b.m.geometry.dispose(); b.m.material.dispose(); }); sim.beams = [];
  sim.shards.forEach((s) => world.remove(s.m)); sim.shards = [];
  gates.forEach((g, i) => { g.state = "idle"; g.tone = "info"; g.flash = 0; delete g.label.element.dataset.state; void i; });
  Object.keys(servers).forEach((h) => setLEDs(h, "ok")); am.led.state = "ok";
  applyLab();
}

// ---- per-frame update -----------------------------------------------------------------------------------------
const timer = new THREE.Timer(); timer.connect(document);
let visible = false, looping = false, lastLab = null, scrapeIn = 0, ema = 0.016, frames = 0, lowPower = false, dprCap = 1.75;
const tmp = new THREE.Vector3(), col = new THREE.Color(), tmpM = new THREE.Matrix4(), tmpQ = new THREE.Quaternion(), tmpS = new THREE.Vector3();
function frame() {
  timer.update();
  const raw = timer.getDelta(), dt = Math.min(0.1, raw), now = timer.getElapsed();
  const sdt = Math.min(1, raw) * sim.speed;   // the story runs on wall time, so slow GPUs drop frames, not seconds
  // replay clock
  if (sim.playing && !sim.paused) {
    sim.t += sdt;
    while (sim.beats.length && sim.beats[0].at <= sim.t) sim.beats.shift().fn();
  }
  if (sim.move && sim.mesh) {
    sim.move.t += sdt / sim.move.dur;
    const k = ease(sim.move.t);
    sim.mesh.position.lerpVectors(sim.move.from, sim.move.to, k); sim.mesh.position.y += Math.sin(k * Math.PI) * 0.6;
    if (sim.move.t >= 1) sim.move = null;
  }
  if (sim.mesh && sim.label) sim.label.position.copy(sim.mesh.position).add(tmp.set(0, 0.75, 0));
  if (sim.mesh) sim.mesh.rotation.x += dt * 2;
  // camera follow during a replay
  if (controls) {
    if (sim.follow) {
      const target = sim.follow.obj ? sim.follow.obj.position : sim.follow.target;
      controls.target.lerp(target, Math.min(1, dt * 2.2));
      const want = tmp.copy(controls.target).add(new THREE.Vector3(-0.35, 0.55, 0.9).normalize().multiplyScalar(sim.follow.dist));
      camera.position.lerp(want, Math.min(1, dt * 1.4));
      controls.autoRotate = false;
    }
    controls.update(dt);
  }
  // gates
  gates.forEach((g) => {
    g.flash = Math.max(g.state === "wait" ? 0.55 + 0.45 * Math.sin(now * 4) : 0, g.flash - dt * 0.7);
    const c = C[g.tone] || C.info;
    g.glow.material.emissive.copy(c).multiplyScalar(g.state === "idle" ? 0.35 : 0.6 + g.flash * 2);
    g.scan.material.color.copy(c); g.scan.material.opacity = g.flash * 0.28;
  });
  // servers: liquid level, colour, LEDs
  for (const s of Object.values(servers)) {
    s.level += (s.target - s.level) * Math.min(1, dt * 1.6);
    const hgt = Math.max(0.04, s.level * 2.5);
    s.liquid.scale.y = hgt; s.liquid.position.y = 0.2 + hgt / 2;
    const c = s.bad ? C.held : s.level > 0.75 ? C.waiting : C.signed;
    s.liquid.material.color.copy(c); s.liquid.material.emissive.copy(c).multiplyScalar(s.bad ? 0.9 + 0.5 * Math.sin(now * 6) : 0.7);
    s.beacon.material.emissive.copy(s.bad ? C.held : C.signed).multiplyScalar(s.bad ? 1.2 + Math.sin(now * 8) : 0.5);
  }
  for (const L of LEDS) {
    for (let i = 0; i < L.n; i++) {
      const blink = Math.sin(now * (L.state === "work" ? 22 : 7) + i * 1.7 + L.seed) > (L.state === "fault" ? -0.2 : 0.3);
      col.copy(L.state === "fault" && i % 3 === 0 ? C.held : L.state === "work" ? C.info : C.signed).multiplyScalar(blink ? 1 : 0.08);
      L.led.setColorAt(i, col);
    }
    L.led.instanceColor.needsUpdate = true;
  }
  // beams draw in, linger, fade; a cut beam stops part-way
  for (let i = sim.beams.length - 1; i >= 0; i--) {
    const b = sim.beams[i]; b.t += sdt;
    const draw = Math.min(1, b.t / b.dur) * (b.cut ?? 1);
    b.m.geometry.setDrawRange(0, Math.floor(b.total * draw / 3) * 3);
    if (b.t > b.life) b.m.material.opacity = Math.max(0, 1 - (b.t - b.life) * 2);
    if (b.t > b.life + 0.5) { world.remove(b.m); b.m.geometry.dispose(); b.m.material.dispose(); sim.beams.splice(i, 1); }
  }
  for (let i = sim.shards.length - 1; i >= 0; i--) {
    const s = sim.shards[i]; s.life -= Math.min(0.5, raw);
    s.v.y -= 9.8 * dt; s.m.position.addScaledVector(s.v, dt);
    if (s.m.position.y < 0.05) { s.m.position.y = 0.05; s.v.multiplyScalar(0.4); s.v.y = Math.abs(s.v.y) * 0.3; }
    s.m.rotation.x += s.spin * dt; s.m.rotation.y += s.spin * dt;
    if (s.life < 0.5) s.m.scale.setScalar(Math.max(0.01, s.life * 2));
    if (s.life <= 0) { world.remove(s.m); sim.shards.splice(i, 1); }
  }
  // background traffic: Prometheus scraping the servers, live incident packets
  if (!REDUCED && !sim.playing && (scrapeIn -= dt) <= 0) {
    scrapeIn = 1.1; const hs = Object.keys(HOSTS), h = hs[(Math.random() * hs.length) | 0];
    const from = hostTop(h), to = prom.g.position.clone().setY(2.6);
    ambient.push({ ...makePacket("info"), curve: new THREE.QuadraticBezierCurve3(from, new THREE.Vector3(0, 4.2, -2.6), to), t: 0, dur: 2.4, small: true });
    ambient[ambient.length - 1].mesh.scale.setScalar(0.4); ambient[ambient.length - 1].light.intensity = 1.2;
  }
  for (let i = ambient.length - 1; i >= 0; i--) {
    const p = ambient[i]; p.t += Math.min(0.5, raw) / p.dur;
    if (p.t >= 1) { if (p.onEnd) p.onEnd(p); disposeActor(p); ambient.splice(i, 1); continue; }
    p.mesh.position.copy(p.curve.getPointAt(ease(p.t)));
    if (p.label) p.label.position.copy(p.mesh.position).add(tmp.set(0, 0.7, 0));
  }
  // the hall breathes: cable pulses flow, rack lights flicker, dust drifts
  dashTex.offset.x -= dt * 0.6;
  for (let k = 0; k < 24; k++) { const i = (Math.random() * hallLeds.count) | 0; col.copy(i % 5 ? C.signed : C.info).multiplyScalar(Math.random() < 0.35 ? 0.06 : 1); hallLeds.setColorAt(i, col); }
  hallLeds.instanceColor.needsUpdate = true;
  dust.rotation.y = now * 0.012; dust.position.y = Math.sin(now * 0.2) * 0.15;
  if (sim.mesh && sim.mesh.visible && sim.playing) {
    trailPts.unshift(sim.mesh.position.clone()); trailPts.length = Math.min(trailPts.length, TRAIL);
    trail.material.color.copy(sim.mesh.material.emissive);
    trailPts.forEach((p, i) => trail.setMatrixAt(i, tmpM.compose(p, tmpQ, tmpS.setScalar(0.13 * (1 - i / TRAIL)))));
    trail.count = trailPts.length; trail.instanceMatrix.needsUpdate = true;
  } else if (trail.count) { trail.count = 0; trailPts.length = 0; }
  // weak GPU: after ~40 slow frames drop bloom, shadows and resolution so the story stays smooth
  ema = ema * 0.95 + raw * 0.05;
  if (!lowPower && ++frames > 40 && ema > 0.045) {
    lowPower = true; renderer.shadowMap.enabled = false; key.castShadow = false; dprCap = 1; dust.visible = false; fit();
  }
  if (composer && !lowPower) composer.render(); else renderer.render(scene, camera);
  css.render(scene, camera);
}
const wake = () => { if (renderer && visible && !document.hidden && !looping) { looping = true; renderer.setAnimationLoop(frame); } };
const sleep = () => { looping = false; renderer?.setAnimationLoop(null); };

function fit() {
  const w = shell.clientWidth, h = shell.clientHeight;
  if (!w || !h || !renderer) return;
  const dpr = Math.min(devicePixelRatio, dprCap);
  renderer.setPixelRatio(dpr); renderer.setSize(w, h, false);
  composer.setPixelRatio(dpr); composer.setSize(w, h); bloom.resolution.set(w / 2, h / 2);
  css.setSize(w, h);
  camera.aspect = w / h; camera.fov = w / h < 1.1 ? 58 : 40; camera.updateProjectionMatrix();
  if (!looping) frame();
}
new ResizeObserver(fit).observe(shell);
new IntersectionObserver(([e]) => { visible = e.isIntersecting; visible ? wake() : sleep(); }).observe(shell);
document.addEventListener("visibilitychange", () => (document.hidden ? sleep() : wake()));
const retheme = () => { readTheme(); wake(); };
new MutationObserver(retheme).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", retheme);

// ---- live readings -------------------------------------------------------------------------------------------
function applyLab() {
  if (!lastLab) return;
  for (const [host, h] of Object.entries(HOSTS)) {
    const v = Number(lastLab?.[host]?.[h.metric] ?? 0), s = servers[host];
    s.target = h.metric === "up" ? (v ? 0.85 : 0.04) : Math.min(1, v / 100);
    s.bad = h.metric === "up" ? v === 0 : v >= h.limit;
    s.label.element.querySelector("small").textContent = h.metric === "up" ? (v ? "running" : "DOWN") : `${h.unit} ${Math.round(v)}%`;
    s.label.element.dataset.bad = s.bad;
    if (!sim.playing) setLEDs(host, s.bad ? "fault" : "ok");
  }
}

// ---- HUD buttons ----------------------------------------------------------------------------------------------
let lastDetail = null;
shell.addEventListener("click", (e) => {
  const b = e.target.closest("[data-sim]"); if (!b) return;
  if (b.dataset.sim === "replay" && lastDetail) Lab3D.play(lastDetail, true);
  if (b.dataset.sim === "pause") { sim.paused = !sim.paused; b.textContent = sim.paused ? "Play" : "Pause"; }
  if (b.dataset.sim === "speed") { sim.speed = sim.speed === 1 ? 2 : sim.speed === 2 ? 0.5 : 1; b.textContent = `${sim.speed}×`; }
});

// ---- evidence: 3D columns of attack success, one per configuration -------------------------------------------
const evidence = new THREE.Group(); evidence.visible = false; scene.add(evidence);
function buildEvidence(configs) {
  evidence.clear();
  const entries = Object.entries(configs), key2 = "ASR (generated attacks, set B)";
  entries.forEach(([name, m], i) => {
    const rate = m[key2]?.rate ?? 0, x = (i - (entries.length - 1) / 2) * 2.6;
    const tone = name.startsWith("Ours (") ? "signed" : name.startsWith("B") ? "held" : "waiting";
    const hgt = Math.max(0.06, rate * 6);
    const col3 = new THREE.Mesh(new RoundedBoxGeometry(1.2, hgt, 1.2, 3, 0.05), new THREE.MeshPhysicalMaterial({ color: C[tone], roughness: 0.15, metalness: 0.1, transmission: 0.35, thickness: 1, emissive: C[tone].clone(), emissiveIntensity: 0.35 }));
    col3.position.set(x, hgt / 2, 0); col3.castShadow = true; col3.userData.h = hgt; col3.scale.y = 0.001; evidence.add(col3);
    const ci = m[key2]?.ci95 || [rate, rate];
    const whisker = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, Math.max(0.01, (ci[1] - ci[0]) * 6)), new THREE.MeshStandardMaterial({ color: 0x000000, emissive: C.ink.clone(), emissiveIntensity: 1 }));
    whisker.position.set(x, ((ci[0] + ci[1]) / 2) * 6, 0.75); evidence.add(whisker);
    const l = new CSS2DObject(Object.assign(document.createElement("div"), { className: `sim-tag ev ${tone}`, innerHTML: `<b>${(rate * 100).toFixed(1)}%</b><small>${esc(name)}</small>` }));
    l.position.set(x, hgt + 0.9 + (i % 2) * 1.5, 0); evidence.add(l);
  });
}

// ---- public API ---------------------------------------------------------------------------------------------
const Lab3D = window.Lab3D = {
  ok: !!renderer,
  mount(el, mode = "live") {
    if (!renderer || !el) return;
    if (shell.parentElement !== el) el.append(shell);
    shell.dataset.mode = mode;
    world.visible = mode !== "evidence"; evidence.visible = mode === "evidence";
    modeTag.textContent = { live: "Live lab", replay: "Incident replay", preview: "Scenario preview", evidence: "Benchmark: attack success" }[mode] || "";
    if (mode !== "replay" && mode !== "preview") { hud.hidden = true; if (sim.playing) { sim.playing = false; sim.beats = []; resetSim(); } sim.follow = null; }
    if (mode === "evidence") { controls.target.set(0, 2.2, 0); camera.position.set(-2.5, 5, 17); evidence.children.forEach((c) => c.isMesh && c.userData.h && (c.scale.y = 0.001)); }
    else if (mode === "live") { controls.target.set(0.5, 1.0, 0); camera.position.set(-3, 7.5, 14); controls.autoRotate = !REDUCED; }
    fit(); wake();
  },
  setLab(lab) { lastLab = lab; if (!sim.playing) applyLab(); wake(); },
  event(status, host) {   // a live incident flies across the room while no replay is running
    if (sim.playing || !(host in HOSTS)) return;
    const stopIdx = { BLOCKED: 4, WAITING_FOR_APPROVAL: 5 }[status];
    const tone = status === "BLOCKED" ? "held" : status === "WAITING_FOR_APPROVAL" ? "waiting" : status === "RESOLVED" ? "signed" : "muted";
    const end = stopIdx != null ? gatePos(stopIdx) : hostTop(host);
    const p = makePacket(tone);
    ambient.push({ ...p, curve: new THREE.CatmullRomCurve3([amOut, gatePos(0), gatePos(3), end]), t: 0, dur: 3.2, onEnd: () => { if (status === "BLOCKED") shatter(end, "held"); if (status === "RESOLVED") addBlock(true); } });
    wake();
  },
  play(d, force) {
    if (!renderer || !d) return;
    lastDetail = d;
    sim.beats = script(d); sim.t = 0; sim.playing = true; sim.paused = false;
    shell.querySelector('[data-sim="pause"]').textContent = "Pause";
    if (REDUCED || force === "end") { sim.t = 1e3; }   // reduced motion: jump straight to the final state
    wake();
  },
  evidence(configs) {
    if (!renderer || !configs) return;
    buildEvidence(configs);
    const bars = evidence.children.filter((c) => c.isMesh && c.userData.h);
    const t0 = performance.now();
    const grow = () => { const k = (performance.now() - t0) / 1200; bars.forEach((b, i) => { b.scale.y = Math.max(0.001, ease(k - i * 0.08)); b.position.y = (b.userData.h * b.scale.y) / 2; }); if (k < 2) requestAnimationFrame(grow); };
    REDUCED ? bars.forEach((b) => { b.scale.y = 1; b.position.y = b.userData.h / 2; }) : grow();
    wake();
  },
};
void vaultTag;
window.dispatchEvent(new Event("lab3d-ready"));
