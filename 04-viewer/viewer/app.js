import * as THREE from "three";
import { OrbitControls } from "three/addons/OrbitControls.js";
import { STLLoader } from "three/addons/STLLoader.js";
import { initKit, fatal } from "./kit/kit.js";
import { ENC_DIR, hardwareFacts } from "./facts.js";
import { createCarBlueprintScene } from "./car_scene.js";
import { createPcb6Scene } from "./pcb6_scene.js";
import { createProductsScene } from "./products_scene.js";
import { createRfBenchUI } from "./rf_bench.js";

const $ = (id) => document.getElementById(id);
const stageEl = $("scene");
const overlayEl = $("overlay");
const octx = overlayEl.getContext("2d");
const calloutLayer = $("callout-layer");
const tipEl = $("tip");
const mediaEl = $("media");
const studioImgEl = $("studio-img");
const captionEl = $("caption");
const hudPreviewBox = $("hud-preview-box");
const bsmStatePill = $("bsm-state-pill");
const errorEl = $("load-error");

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.localClippingEnabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
stageEl.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 0.005, 80);
camera.up.set(0, 0, 1);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.autoRotateSpeed = 4;                    // the turntable: one turn in 15 s

scene.add(new THREE.HemisphereLight(0xdce8ff, 0x222a38, 1.55));
const key = new THREE.DirectionalLight(0xfff4ea, 2.2);
key.position.set(4.5, -5.0, 6.5);
scene.add(key);
const rim = new THREE.DirectionalLight(0x9ec5ff, 1.35);
rim.position.set(-4.0, 5.0, 3.0);
scene.add(rim);

// One section plane for the scenes cut here (the printed parts cut themselves): kept where normal·p + constant >= 0
const clipPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);

// Four mutually exclusive scene roots
const carRoot = new THREE.Group();
const pcb6Root = new THREE.Group();
const partsRoot = new THREE.Group();
const v1Root = new THREE.Group();
scene.add(carRoot, pcb6Root, partsRoot, v1Root);

const v1Grid = new THREE.GridHelper(0.4, 16, 0x3b485e, 0x1d2533);
v1Grid.rotation.x = Math.PI / 2;
v1Grid.position.z = -0.025;
v1Grid.userData.noClip = true;
v1Root.add(v1Grid);
const v1PartsGroup = new THREE.Group();
v1Root.add(v1PartsGroup);

// The box round the selected part (the v1 board fades the others instead)
const selGroup = new THREE.Group();
scene.add(selGroup);
const selGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1));
const selMat = new THREE.LineBasicMaterial({ color: 0xf04d10, depthTest: false, transparent: true });

const MM = 0.001;
const HIDDEN_LAYER = 31;                         // not drawn and not picked: hidden parts, isolated-away parts, labels off
const V1_SUB_COLORS = { pcb: 0x166534, ui: 0xf04d10, rf_mcu: 0x228be6, power_io: 0xf59f00 };
// Harness systems of the car scene: the colours of the harness runs, also used by the "By system" colour mode
const CAR_SYSTEMS = { cameras: 0x06b6d4, power: 0xef4444, signals: 0xfacc15, alerts: 0xe879f9, sensors: 0x10b981, rf: 0x38bdf8, unit: 0xf97316 };
const loader = new STLLoader();

let kit = null;
let manifest = null;
let plan = null;
let enc = null;                                  // 01-hardware/enclosure/enclosure_report.json
let mr = null;                                   // 01-hardware/enclosure/mounts_report.json
let facts = null;
let carCtx = null;
let pcb6Ctx = null;
let partsCtx = null;
let rfBenchCtx = null;
let SCENES = {};
let sceneId = "car";
let rfActive = false;
let labelsOn = true;
let spinOn = false;
let callouts = [];
const hiddenCallouts = new Set();
const pickIndex = {};                            // scene id -> Map(pick id -> its top objects), built when needed
const newState = () => ({ explode: 0, cut: "none", xray: false, color: "reference", selected: null, isolated: null, hidden: new Set(), filter: "all", query: "" });
const STATE = { car: newState(), pcb6: newState(), parts: newState(), v1: newState() };
const v1Records = [];

const cur = () => SCENES[sceneId];
const st = () => STATE[sceneId];

function resize() {
  const w = stageEl.clientWidth || 640, h = stageEl.clientHeight || 480;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h, false);
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  overlayEl.width = Math.round(w * dpr);
  overlayEl.height = Math.round(h * dpr);
  octx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener("resize", resize);
resize();

// A scene that did not load after start-up: a banner on the stage until the next scene switch. (A viewer that cannot
// start at all stops with the kit's fatal box instead.)
function showError(msg) {
  errorEl.textContent = msg;
  errorEl.hidden = false;
}
function clearError() {
  errorEl.hidden = true;
}

function hideMedia() {
  mediaEl.hidden = true;
  studioImgEl.hidden = true;
}
function showStudioImage(src, title) {
  studioImgEl.src = src;
  studioImgEl.hidden = false;
  captionEl.textContent = `${title} · KiCad PCB render`;
  mediaEl.hidden = false;
}

// ---------------- looks shared by the scenes ----------------
const isDrawn = (o) => o.isMesh || o.isLine || o.isSprite || o.isPoints;

/** Shown = neither it nor a group above it is switched off by its scene. */
function isShown(o, root) {
  for (let n = o; n && n !== root; n = n.parent) if (!n.visible) return false;
  return true;
}

/** Hidden parts, the isolated part and the label sprites: done with a layer, so each scene's own `visible` logic stays. */
function applyLayers(id = sceneId) {
  const sc = SCENES[id], s = STATE[id];
  sc.root.traverse((o) => {
    if (!isDrawn(o)) return;
    let hide = o.isSprite && !labelsOn;
    if (!hide && (s.hidden.size || s.isolated)) {
      let isolated = false;
      for (let n = o; n && n !== sc.root; n = n.parent) {
        const pid = n.userData.pickId;
        if (!pid) continue;
        if (s.hidden.has(pid)) { hide = true; break; }
        if (pid === s.isolated) isolated = true;
      }
      if (!hide && s.isolated && !isolated && o.type !== "GridHelper") hide = true;
    }
    o.layers.set(hide ? HIDDEN_LAYER : 0);
  });
}

/** The section cut of the car, the carrier PCB and the v1 board: every material under the root, except what is flagged noClip. */
function applyClip(id = sceneId) {
  const sc = SCENES[id], s = STATE[id];
  if (sc.ownCut) { sc.setCut(s.cut); return; }
  const def = sc.cuts().find((c) => c[0] === s.cut);
  if (def) clipPlane.set(new THREE.Vector3(...def[2]), def[3]);
  const planes = def ? [clipPlane] : [];
  (function walk(o) {
    if (o.userData.noClip || o.isSprite) return;
    for (const m of o.material ? [].concat(o.material) : []) {
      if (m.clippingPlanes !== planes && ((m.clippingPlanes || []).length || planes.length)) {
        m.clippingPlanes = planes;
        m.needsUpdate = true;
      }
    }
    o.children.forEach(walk);
  })(sc.root);
}

function nearestPickId(o, root) {
  for (let n = o; n && n !== root; n = n.parent) if (n.userData.pickId) return n.userData.pickId;
  return null;
}

/**
 * Colours the parts by a category: colorFor(pick id) gives a hex colour, or null to leave the part as it is.
 * Textured and live (animated) materials are left alone. clone: the scene shares materials between parts of
 * different categories, so each part gets its own copy the first time.
 */
function tint(root, colorFor, { clone = false, live = new Set() } = {}) {
  root.traverse((o) => {
    if (!o.isMesh || !o.material || Array.isArray(o.material)) return;
    const pid = nearestPickId(o, root);
    if (!pid) return;
    let m = o.material;
    if (m.map || live.has(m) || !m.color || (!clone && m.emissive && m.emissive.getHex() !== 0)) return;   // textured, live, glowing
    if (clone && !o.userData.ownMaterial) {
      m = o.material = m.clone();
      o.userData.ownMaterial = true;
    }
    if (m.userData.refColor === undefined) m.userData.refColor = m.color.getHex();
    m.color.setHex(colorFor(pid) ?? m.userData.refColor);
  });
}

function objectsOf(pickId, id = sceneId) {
  if (!pickIndex[id]) {
    const map = pickIndex[id] = new Map();
    const root = SCENES[id].root;
    (function walk(o, above) {
      const pid = o.userData.pickId;
      if (pid && pid !== above) {
        if (!map.has(pid)) map.set(pid, []);
        map.get(pid).push(o);
      }
      for (const c of o.children) walk(c, pid || above);
    })(root, null);
  }
  return pickIndex[id].get(pickId) || [];
}

const _box = new THREE.Box3();
const _part = new THREE.Box3();
/** World box of what is on show of a part; false when nothing of it is. */
function partBox(pickId, out) {
  const root = cur().root;
  out.makeEmpty();
  for (const o of objectsOf(pickId)) {
    if (!isShown(o, root)) continue;
    _part.setFromObject(o);
    if (!_part.isEmpty()) out.union(_part);
  }
  return !out.isEmpty();
}

function rebuildSelectionBoxes() {
  selGroup.clear();
  const s = st();
  if (!s.selected || cur().ownHighlight) return;
  const objs = objectsOf(s.selected);
  for (const target of objs.length > 6 ? [null] : objs) {       // many pieces (a dashed link): one box round them all
    const box = new THREE.LineSegments(selGeo, selMat);
    box.renderOrder = 30;
    box.userData.target = target;
    selGroup.add(box);
  }
}

function updateSelectionBoxes() {
  const s = st(), root = cur().root;
  for (const b of selGroup.children) {
    const t = b.userData.target;
    const ok = !s.hidden.has(s.selected) && (t ? isShown(t, root) && !_box.setFromObject(t).isEmpty() : partBox(s.selected, _box));
    b.visible = ok;
    if (!ok) continue;
    _box.getCenter(b.position);
    _box.getSize(b.scale).addScalar(0.0006);
  }
}

function zoomToPart(pickId) {
  if (!partBox(pickId, _box)) { kit.toast("This part is not on show"); return; }
  const sphere = _box.getBoundingSphere(new THREE.Sphere());
  const dir = camera.position.clone().sub(controls.target).normalize();
  const dist = Math.max(sphere.radius, 0.004) / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.7;
  camera.near = Math.min(camera.near, dist / 60);
  camera.updateProjectionMatrix();
  controls.target.copy(sphere.center);
  camera.position.copy(sphere.center).addScaledVector(dir, dist);
  controls.update();
}

// ---------------- camera presets ----------------
function applyView(pos, target, label, near, far) {
  hideMedia();
  camera.near = near;
  camera.far = far;
  camera.updateProjectionMatrix();
  camera.position.set(...pos);
  controls.target.set(...target);
  controls.update();
  $("view-label").textContent = label;
}

// [key, button, camera position, target, label under the stage]
const CAR_VIEWS = () => [
  ["iso", "Blueprint Iso", [-6.2, -7.2, 5.2], [0, -1.2, 0.65], "Full Blueprint Isometric"],
  ["top", "Top Plan", [0.01, -1.2, 11.2], [0, -1.2, 0.5], "Top Blueprint Plan View"],
  ["cockpit", "Driver Cockpit", [-0.36, -0.35, 1.18], [0.02, 0.52, 0.78], "Driver Cockpit · Touch Enclosure, USB Wing, Door LEDs"],
  ["mirror_l", "Left Mirror Cam", [-2.05, -0.45, 1.38], [-0.94, 0.54, 0.96], "Left Mirror Camera & Door Boot"],
  ["console", "Console Pocket", [0.18, -0.22, 0.92], [0.0, 0.50, 0.66], "Console Pocket: Printed Enclosure (Display + Pi + PCB)"],
  ["side", "Side Profile", [-6.4, -0.6, 1.3], [0, -0.6, 0.75], `Side Elevation (L = ${plan.vehicle_blueprint.length_mm} mm)`],
  ["footwell", "Footwell: OBD + Taps", [-0.68, 0.06, 0.70], [-0.50, 0.58, 0.62], "Driver Footwell: OBD-II Dongle, ACC Fuse Tap, Blinker Feeds"],
];
const PCB6_VIEWS = () => [
  ["iso", "Isometric", [0.165, -0.185, 0.16], [0, 0, 0], `2-Layer ${facts.pcb.split(" × ").slice(0, 2).join(" × ")} mm PCB Isometric`],
  ["top", "Top (L1)", [0, -0.004, 0.23], [0, 0, 0], "Parts Side (faces the enclosure lid)"],
  ["bottom", "Bottom (L2)", [0, 0.004, -0.23], [0, 0, 0], "Underside (faces the Pi), turned over like KiCad's bottom view"],
  ["stack", "Stackup Edge", [0.21, -0.02, 0.04], [0, 0, 0], "2-Layer Stackup Edge View"],
];
const V1_VIEWS = () => [
  ["iso", "Isometric", [0.18, -0.22, 0.22], [0, 0, 0], "v1 TPMS Panel Isometric"],
  ["front", "Front", [0, -0.01, 0.30], [0, 0, 0], "v1 Front (board and fitted parts; the OLED, DevKit, CC1101 and encoder modules are not modelled)"],
  ["back", "Back", [0, -0.01, -0.30], [0, 0, 0], "v1 Back (sockets for the DevKit and CC1101; the modules are not modelled)"],
  ["side", "Side Profile", [0.30, 0, 0.04], [0, 0, 0], "v1 Side Profile"],
];

function presetView(list, key, near, far, scale = 1) {
  const p = list.find((v) => v[0] === key) || list[0];
  applyView(p[2].map((v) => v * scale), p[3], p[4], near, far);
}

// Printed parts: the scene frames the visible product itself (the narrower of the two fields of view)
function setPartsCamera(key) {
  hideMedia();
  const vfov = THREE.MathUtils.degToRad(camera.fov);
  const hfov = 2 * Math.atan(Math.tan(vfov / 2) * camera.aspect);
  const v = partsCtx.getView(key, THREE.MathUtils.radToDeg(Math.min(vfov, hfov)));
  for (const [opt, on] of Object.entries(v.set || {})) {    // a view can switch an option on (the piezo: X-ray)
    partsCtx.setOption(opt, on);
    if (opt === "xray") {
      STATE.parts.xray = on;
      $("xray").checked = on;
    } else if ($(`parts-${opt}`)) {
      $(`parts-${opt}`).checked = on;
    }
  }
  if (v.set) renderPartList();
  camera.near = v.near;
  camera.far = v.far;
  camera.updateProjectionMatrix();
  camera.position.copy(v.pos);
  controls.target.copy(v.target);
  controls.update();
  $("view-label").textContent = v.label;
}

function setPartsProduct(id) {
  partsCtx.setProduct(id);
  STATE.parts.selected = null;
  STATE.parts.isolated = null;
  STATE.parts.hidden.clear();
  refreshScene();
  const views = partsCtx.views();
  if (views.length) setPartsCamera(views[0][0]);
}

// ---------------- v1 board ----------------
function applyV1Look() {
  const s = STATE.v1;
  for (const r of v1Records) {
    const it = r.item;
    let hex;
    if (s.color === "subsystem") hex = V1_SUB_COLORS[it.subsystem] ?? 0x868e96;
    else if (s.color === "parts") hex = new THREE.Color().setHSL(r.hue, 0.58, 0.58).getHex();
    else hex = new THREE.Color(...it.color).getHex();
    r.mat.color.setHex(hex);
    const isSel = s.selected === it.name;
    const faded = (s.xray && it.subsystem === "pcb" && !isSel) || (s.selected && v1Records.some((x) => x.item.name === s.selected) && !isSel && !s.isolated);
    r.mat.transparent = Boolean(faded);
    r.mat.opacity = faded ? 0.22 : 1.0;
    r.mat.depthWrite = !faded;
    r.mat.emissive.setHex(isSel ? 0x5c1d05 : 0x000000);
    r.mat.needsUpdate = true;
  }
}

function setV1Explode(t) {
  for (const r of v1Records) {
    const [ex, ey, ez] = r.item.explode_mm || [0, 0, 0];
    r.mesh.position.set(ex * MM * t, ey * MM * t, ez * MM * t);
  }
}

let v1LoadPromise = null;
function ensureV1Loaded() {
  if (!v1LoadPromise) {
    v1LoadPromise = loadV1Parts().catch((err) => {
      v1LoadPromise = null;  // let the next visit retry
      throw err;
    });
  }
  return v1LoadPromise;
}

async function loadV1Parts() {
  const items = manifest.items;
  const geos = await Promise.all(items.map((it) => loader.loadAsync(it.url)));
  geos.forEach((geo, i) => {
    const it = items[i];
    geo.scale(MM, MM, MM);
    geo.computeVertexNormals();
    const mat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(...it.color),
      roughness: it.subsystem === "pcb" ? 0.55 : 0.35,
      metalness: it.subsystem === "pcb" ? 0.1 : 0.35,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.userData.pickId = it.name;
    v1PartsGroup.add(mesh);
    v1Records.push({ item: it, mesh, mat, hue: (i * 0.618) % 1 });
  });
}

// ---------------- inspectable items ----------------
const sourceClass = (src = "") => (/INVENTORY|INSTALLED|OEM/i.test(src) ? "pass" : /BUY|JLCPCB/i.test(src) ? "buy" : "info");
function shortSource(src = "") {
  const word = src.trim().split(/[\s(·:,/]+/)[0];
  return /^[A-Z][A-Z0-9-]+$/.test(word) ? word : "INFO";
}
const sourceTags = (src = "") => [/INVENTORY/i.test(src) && "have", /\bBUY\b|JLCPCB/i.test(src) && "buy", /print/i.test(src) && "printed"].filter(Boolean);
const shortTitle = (title) => title.split(/ \(|: /)[0];
/** The name of a list row: the title without its remark in brackets. */
function rowTitle(title) {
  const head = title.split(" (")[0];
  return head.length >= 12 ? head : title.replace(/ \([^()]*\)$/, "");
}
/** A long text as its first sentence, the rest behind a click: the card on the stage stays small. */
function foldLong(text) {
  if (text.length < 170) return text;
  const stop = text.indexOf(". ", 60);
  const head = stop > 0 && stop < 150 ? text.slice(0, stop + 1) : `${text.slice(0, 110)}…`;
  return `<details><summary>${head}</summary>${text.slice(head.endsWith("…") ? 110 : head.length)}</details>`;
}

/** A scene's pickable (title, category, source, location, mount, wiring) as a list item and an inspector card. */
function infoItem(p, tags = []) {
  return {
    id: p.id, name: p.title, sub: p.category, pill: [shortSource(p.source), sourceClass(p.source)], has3d: true,
    rows: [["Source", p.source || "—"], ["Location", p.location || "—"], ["Mount", p.mount || "—"], ["Wiring", p.wiring || "—"]].map(([k, v]) => [k, foldLong(v)]),
    tags: new Set([...tags, ...sourceTags(p.source)]),
    text: `${p.id} ${p.title} ${p.category} ${p.source} ${p.location} ${p.mount} ${p.wiring}`.toLowerCase(),
    tip: `${p.title} · ${p.source}`,
    downloads: /^Download: /.test(p.wiring || "") ? [["STL", `../../${p.wiring.slice(10)}`]] : [],
  };
}

const carSystem = (id) => (/^cam_|^harness_cam$/.test(id) ? "cameras" : /^fuse_|^harness_pwr$/.test(id) ? "power"
  : id === "harness_sig" ? "signals" : /^door_led_|^dash_piezo$|^harness_alerts$/.test(id) ? "alerts"
    : /^gps_|^obd_|^harness_sensors$/.test(id) ? "sensors" : /^wheel_/.test(id) ? "rf"
      : /^rpi|^enclosure_box$|^pcb6_carrier$|^usb_wing$/.test(id) ? "unit" : null);

// Labels of the main parts: [pick id, words]
const CAR_CALLOUTS = [["rpi_display", "Dash unit: display + Pi + carrier"], ["cam_L", "Left mirror camera"], ["cam_R", "Right mirror camera"],
  ["door_led_L", "Left door LED"], ["door_led_R", "Right door LED"], ["gps_module", "GPS"], ["obd_dongle", "OBD-II dongle"],
  ["fuse_bcm_obd", "Fuse box: ACC tap"], ["wheel_fl", "TPMS FL"], ["wheel_fr", "TPMS FR"], ["wheel_rl", "TPMS RL"], ["wheel_rr", "TPMS RR"]];
const PCB6_CALLOUTS = [["p6_esp32", "ESP32 DevKit (A1)"], ["p6_cc1101", "CC1101 radio (A2)"], ["p6_buck_pi", "5V_PI buck (U201)"],
  ["p6_buck_esp", "5V_ESP buck (U301)"], ["p6_protect", "12 V protection"], ["p6_j1", "J1 · 12 V in"], ["p6_j5", "J5 · 5V_PI out"],
  ["p6_jst", "JST-GH connectors"], ["p6_io", "Optos + drivers"], ["keep_fan", "Fan zone"], ["keep_ant", "Antenna plug + lead"]];

function buildScenes() {
  const bp = plan.vehicle_blueprint, gate = plan.order_gate, P = enc.parameters;
  const gateDone = gate.filter((g) => g.status === "done").length;
  const d = manifest.dims_mm;
  SCENES = {
    car: {
      id: "car", root: carRoot,
      eyebrow: "2018 TOYOTA YARIS iA (MAZDA2 DJ SEDAN) · FULL-CAR BLUEPRINT", title: "TPMS + Dual-Camera Blind-Spot System",
      dimension: () => `${bp.length_mm} × ${bp.width_body_mm} × ${bp.height_mm} mm · WB ${bp.wheelbase_mm} mm · Mirrors ${bp.width_mirrors_mm} mm`,
      summary: () => `${plan.project} · ${plan.wiring_harness.length} harness runs · order gate ${gateDone}/${gate.length} done`,
      scope: "Car & wiring: the components and the harness runs in the car",
      placeholder: "Filter by camera, LED, GPS, harness, fuse, inventory...",
      views: () => CAR_VIEWS(), setView: (k) => presetView(CAR_VIEWS(), k, 0.03, 80),
      colors: [["reference", "Reference"], ["system", "By system"]],
      applyColor: (k) => tint(carRoot, (id) => (k === "system" ? CAR_SYSTEMS[carSystem(id)] ?? null : null), { clone: true, live: new Set(carCtx.liveMaterials) }),
      canExplode: () => true, setExplode: (t) => carCtx.setExplode(t),
      cuts: () => [["x0", "Centreline (x = 0): console and dash unit", [1, 0, 0], 0], ["dash", "Across the cabin, behind the dash unit (y = 0.40 m)", [0, 1, 0], -0.4]],
      canXray: () => true, setXray: (on) => carCtx.setXray(on),
      setLabels: (on) => carCtx.setDimsVisible(on),
      callouts: () => CAR_CALLOUTS,
      items: () => carCtx.pickables.map((p) => infoItem(p, [/^harness_|^obd_bt_link$/.test(p.id) ? "harness" : "component"])),
      filters: [["all", "All"], ["component", "Components"], ["harness", "Harness"], ["have", "Inventory"], ["buy", "Buy"], ["printed", "Printed"]],
      resetProject() {
        for (const id of ["car-xray", "car-fov", "h-cameras", "h-power", "h-signals", "h-alerts", "h-sensors", "h-rf"]) setSwitch(id, true);
      },
    },
    pcb6: {
      id: "pcb6", root: pcb6Root,
      eyebrow: `JLCPCB 2-LAYER · LEAD-FREE HASL · ${P.PCB_W} × ${P.PCB_W} mm · UNDER-$59 HYBRID PCBA`,
      title: `${P.PCB_W} × ${P.PCB_W} mm ESP32 Carrier + Printed Display Enclosure`,
      dimension: () => `PCB ${facts.pcb} · enclosure ${facts.overall}`,
      summary: () => `Carrier PCB rev A routed (DRC 0/0/0) · enclosure ${facts.gates.enclosure.passed}/${facts.gates.enclosure.total} fit checks · order gate ${gateDone}/${gate.length} done · the real board with every part: scene "Printed parts"`,
      scope: "Carrier PCB: its blocks, copper layers and keep-outs (and the enclosure parts while the stack is shown)",
      placeholder: "Filter by ESP32, CC1101, buck, J5, fan, keep-out...",
      views: () => PCB6_VIEWS(), setView: (k) => presetView(PCB6_VIEWS(), k, 0.002, 10, pcb6Ctx.stackVisible ? 1.85 : 1),
      colors: [["reference", "Reference"], ["subsystem", "By zone"]],
      applyColor: (k) => pcb6Ctx.setColorMode(k === "subsystem" ? "subsystem" : "ref"),
      canExplode: () => true, setExplode: (t) => pcb6Ctx.setExplode(t),
      cuts: () => [["y0", "Through the centre, front half away (y = 0)", [0, 1, 0], 0], ["x0", "Through the centre, right half away (x = 0)", [-1, 0, 0], 0]],
      canXray: () => true, setXray: (on) => pcb6Ctx.setXray(on),
      callouts: () => [...PCB6_CALLOUTS, ...(pcb6Ctx.stackVisible ? pcb6Ctx.pickables.filter((p) => /^enc_/.test(p.id) && p.id !== "enc_pcb_parts").map((p) => [p.id, shortTitle(p.title)]) : [])],
      items: () => pcb6Ctx.pickables.filter((p) => pcb6Ctx.stackVisible || !/^enc_/.test(p.id))
        .map((p) => infoItem(p, [/^p6_/.test(p.id) ? "block" : /^layer_/.test(p.id) ? "layer" : /^keep_/.test(p.id) ? "keepout" : "enclosure"]))
        .sort((a, b) => Number(b.tags.has("block")) - Number(a.tags.has("block"))),
      filters: [["all", "All"], ["block", "Blocks"], ["layer", "Copper layers"], ["keepout", "Keep-outs"], ["enclosure", "Enclosure"]],
      resetProject() {
        setSwitch("pcb6-stack", false);
        document.querySelectorAll("#pcb6-layers input").forEach((box) => { if (!box.checked) box.click(); });
      },
    },
    parts: {
      id: "parts", root: partsRoot, ownCut: true,
      eyebrow: "3-D PRINTED PARTS · FROM THE GENERATED STL FILES · TO SCALE", title: "Enclosure, Mirror Camera Pods & Mounts",
      dimension: () => partsCtx.caption(partsCtx.current).split(" · ")[0],
      summary: () => partsCtx.caption(partsCtx.current),
      scope: "Printed parts: the parts of the product on show (pick the product in Model)",
      placeholder: "Filter by bezel, lid, pod, LED, U201, TPS54560...",
      load: () => partsCtx.load(),
      loadError: (err) => `The printed parts failed to load (${err.message || err}). Regenerate them with python3 01-hardware/enclosure/make_enclosure.py and make_mounts.py, then pick the scene again.`,
      views: () => partsCtx.views(), setView: setPartsCamera,
      colors: [["reference", "Reference"], ["made", "Printed / bought"]],
      applyColor(k) {
        const kind = new Map(partsCtx.pickables.map((p) => [p.id, /^Print/.test(p.category) ? 0xf04d10 : p.category === "Car" ? null : 0x4c9be8]));
        tint(partsRoot, (id) => (k === "made" ? kind.get(id) ?? null : null));
        if (partsCtx.loaded) partsCtx.setOption("xray", partsCtx.options.xray);     // the scene re-applies its own looks
      },
      canExplode: () => partsCtx.canExplode(), setExplode: (t) => partsCtx.setExplode(t),
      cuts: () => partsCtx.cuts(), setCut: (k) => partsCtx.setOption("section", k !== "none"),
      canXray: () => partsCtx.current !== "plates", setXray: (on) => partsCtx.setOption("xray", on),
      callouts() {
        const id = partsCtx.current;
        if (id === "plates") return [];                         // the beds carry their own labels
        return partsCtx.partsFor(id).filter((p) => id !== "all" || /^Printed/.test(p.category)).map((p) => [p.id, shortTitle(p.title)]);
      },
      items() {
        const id = partsCtx.current;
        const list = partsCtx.partsFor(id).map((p) => infoItem(p, [/^Print/.test(p.category) ? "printed" : "bought", "part"]));
        const board = ["dash", "all"].includes(id) ? partsCtx.pickables.filter((p) => /^pp_pcb_/.test(p.id)).map((p) => infoItem(p, ["pcb"])) : [];
        return [...list, ...board];
      },
      filters: [["all", "All"], ["part", "Parts"], ["printed", "Printed"], ["bought", "Bought"], ["pcb", "PCB components"]],
      resetProject() {
        for (const id of ["parts-bought", "parts-context", "parts-fov", "parts-glow"]) setSwitch(id, true);
      },
    },
    v1: {
      id: "v1", root: v1Root, ownHighlight: true,
      eyebrow: "ORIGINAL v1 TPMS MONITOR PANEL · 2-LAYER KiCad 10", title: `315 MHz Dash TPMS Receiver PCB (${d[0]} × ${d[1]} mm)`,
      dimension: () => `${d[0]} × ${d[1]} × ${d[2]} mm`,
      summary: () => `v1 panel ${d[0]} × ${d[1]} × ${d[2]} mm · ${manifest.items.length} solids · ${manifest.bom.length} BOM rows · ERC/DRC 0/0 · orderable after the heatsink-pour fix (audit V1-01); no room for it if the 7" display takes the pocket`,
      scope: "v1 PCB: its BOM rows and the solids of the 3-D model",
      placeholder: "Filter by ESP32, CC1101, OLED, LED, U3...",
      load: () => ensureV1Loaded(),
      loadError: (err) => `The v1 board model failed to load (${err.message || err}). Rebuild it with python3 04-viewer/make_viewer.py, then pick the scene again.`,
      views: () => V1_VIEWS(), setView: (k) => presetView(V1_VIEWS(), k, 0.002, 10),
      colors: [["reference", "Reference"], ["subsystem", "Subsystem"], ["parts", "By solid"]],
      applyColor: () => applyV1Look(),
      canExplode: () => true, setExplode: setV1Explode,
      cuts: () => [["y0", "Through the board (y = 0)", [0, 1, 0], 0]],
      canXray: () => true, setXray: () => applyV1Look(),
      callouts: () => manifest.items.filter((it) => /^(led_|rear_module_|pcb_board)/.test(it.name)).map((it) => [it.name, it.name === "pcb_board" ? shortTitle(it.label) : it.label]),
      items() {
        const step = manifest.downloads.find((x) => x.badge === "STEP");
        const rows = manifest.bom.map((r) => ({
          id: `bom:${r.designators}`, name: `${r.designators} · ${r.value}`, sub: r.description || r.part, has3d: false,
          pill: [`×${r.qty}`, r.populate === "yes" ? "pass" : "pa"], tags: new Set(["bom"]), downloads: [],
          rows: [["Part", r.part || "—"], ["Footprint", r.footprint || "—"], ["Fitted", r.populate], ["Description", r.description || "—"]],
          text: `${r.designators} ${r.value} ${r.part} ${r.description} ${r.footprint}`.toLowerCase(),
        }));
        const solids = v1Records.map(({ item: it }) => ({
          id: it.name, name: it.label, sub: `${it.name} · ${it.subsystem}`, has3d: true, pill: [it.subsystem.toUpperCase(), "pass"],
          tags: new Set(["solid"]), rows: [["Envelope", `${it.dims_mm.join(" × ")} mm`]], tip: `${it.label} (${it.dims_mm.join("×")} mm)`,
          text: `${it.name} ${it.label} ${it.subsystem}`.toLowerCase(),
          downloads: [["STL", it.url], ...(step ? [["STEP", step.href]] : [])],
        }));
        return [...rows, ...solids];
      },
      filters: [["all", "All"], ["bom", "BOM"], ["solid", "3-D solids"]],
      resetProject() {},
    },
  };
}

function setSwitch(id, on) {
  const box = $(id);
  if (box.checked !== on) box.click();
}

// ---------------- the scene on stage ----------------
function setSummary(words) {
  $("hdr-summary").textContent = words;
  $("hdr-summary").title = words;
}

/** Everything that follows from the current scene and its state: looks, standard controls, list, labels, inspector. */
function refreshScene() {
  const sc = cur(), s = st();
  pickIndex[sceneId] = null;
  $("dimension").textContent = sc.dimension();
  if (!rfActive) setSummary(sc.summary());
  hudPreviewBox.hidden = rfActive || !(sceneId === "car" && $("sim-hud-pip").checked);
  if (sceneId === "parts") syncPartsPanel();
  syncControls();
  if (sc.canExplode()) sc.setExplode(s.explode / 100);
  if (sc.canXray()) sc.setXray(s.xray);
  sc.applyColor(s.color);
  if (sc.setLabels) sc.setLabels(labelsOn);
  applyClip();
  applyLayers();
  renderPartFilters();
  renderPartList();
  buildCallouts();
  rebuildSelectionBoxes();
  renderInspector();
}

async function switchScene(id, { keepAddress = false } = {}) {
  sceneId = id;
  clearError();
  hideMedia();
  for (const sc of Object.values(SCENES)) sc.root.visible = sc.id === id;
  document.querySelectorAll("#scene-switch button").forEach((b) => b.classList.toggle("active", b.dataset.sceneId === id));
  document.querySelectorAll("#model [data-scene]").forEach((el) => { el.hidden = el.dataset.scene !== id; });
  if (!keepAddress) {
    const params = new URLSearchParams(location.hash.replace(/^#/, ""));
    if (id === "car") params.delete("scene");
    else params.set("scene", id);
    history.replaceState(null, "", params.toString() ? `#${params}` : location.pathname + location.search);
  }
  const sc = cur();
  $("eyebrow").textContent = sc.eyebrow;
  $("stage-title").textContent = sc.title;
  $("view-label").textContent = "";
  refreshScene();
  if (sc.load) {
    try {
      await sc.load();
    } catch (err) {
      console.error(err);
      if (sceneId === id) showError(sc.loadError(err));
      return;
    }
    if (sceneId !== id) return;                    // switched away while the files loaded
  }
  if (id === "parts") setPartsProduct(partsCtx.current);
  else {
    refreshScene();
    sc.setView(sc.views()[0][0]);
  }
}

function nextScene() {
  if (rfActive) { kit.toast("Not available in this view"); return; }
  const ids = Object.keys(SCENES);
  switchScene(ids[(ids.indexOf(sceneId) + 1) % ids.length]);
}

// ---------------- standard controls ----------------
function syncLabelButton() {
  $("labels").checked = labelsOn;
  $("quick-labels").classList.toggle("active", labelsOn);
  $("quick-labels").textContent = labelsOn ? "Labels: ON" : "Labels: OFF";
}

function setLabels(on) {
  labelsOn = on;
  syncLabelButton();
  if (cur().setLabels) cur().setLabels(on);
  applyLayers();
  updateCallouts();
}

function syncControls() {
  const sc = cur(), s = st();
  const viewsEl = $("views");
  viewsEl.innerHTML = "";
  for (const [k, label] of sc.views()) {
    const b = document.createElement("button");
    b.textContent = label;
    b.onclick = () => sc.setView(k);
    viewsEl.appendChild(b);
  }
  if (!viewsEl.children.length) viewsEl.innerHTML = '<span class="muted">Loading the views…</span>';
  const colorsEl = $("colors");
  colorsEl.innerHTML = "";
  for (const [k, label] of sc.colors) {
    const b = document.createElement("button");
    b.textContent = label;
    b.classList.toggle("active", k === s.color);
    b.onclick = () => {
      s.color = k;
      colorsEl.querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
      sc.applyColor(k);
      applyClip();
    };
    colorsEl.appendChild(b);
  }
  const cuts = sc.cuts();
  if (!cuts.some((c) => c[0] === s.cut)) s.cut = "none";
  const sel = $("section-sel");
  sel.innerHTML = '<option value="none">No cut</option>';
  for (const [k, label] of cuts) sel.add(new Option(label, k));
  sel.value = s.cut;
  $("explode").value = String(s.explode);
  $("amount").textContent = `${s.explode}%`;
  $("xray").checked = s.xray;
  $("spin").checked = spinOn;
  $("show-all-btn").checked = !s.hidden.size && !s.isolated;
  syncLabelButton();
  // a standard control that means nothing here is disabled, not removed
  const off = { explode: !sc.canExplode(), "section-sel": !cuts.length, xray: !sc.canXray() };
  for (const id of ["explode", "section-sel", "labels", "xray", "spin", "show-all-btn", "reset", "quick-labels"]) {
    const node = $(id);
    node.disabled = rfActive || Boolean(off[id]);
    const label = node.closest(".switches label");
    if (label) label.classList.toggle("off", node.disabled);
  }
}

function wireStandardControls() {
  document.querySelectorAll("#scene-switch button").forEach((b) => { b.onclick = () => switchScene(b.dataset.sceneId); });
  $("explode").oninput = (e) => {
    st().explode = Number(e.target.value);
    $("amount").textContent = `${e.target.value}%`;
    cur().setExplode(st().explode / 100);
  };
  $("section-sel").onchange = (e) => {
    st().cut = e.target.value;
    applyClip();
  };
  $("xray").onchange = (e) => {
    st().xray = e.target.checked;
    cur().setXray(e.target.checked);
  };
  $("spin").onchange = (e) => { spinOn = e.target.checked; };
  $("labels").onchange = (e) => setLabels(e.target.checked);
  $("quick-labels").onclick = () => setLabels(!labelsOn);
  $("show-all-btn").onchange = (e) => {
    const s = st();
    if (e.target.checked) {
      s.hidden.clear();
      s.isolated = null;
      applyLayers();
      markSelection();
      renderInspector();
    }
    e.target.checked = !s.hidden.size && !s.isolated;
  };
  $("reset").onclick = () => {
    const sc = cur(), s = st();
    Object.assign(s, { explode: 0, cut: "none", xray: false, selected: null, isolated: null });
    s.hidden.clear();
    hiddenCallouts.clear();
    spinOn = false;
    labelsOn = true;
    sc.resetProject();
    if (sceneId === "parts" && partsCtx.loaded) setPartsProduct(partsCtx.current);
    else {
      refreshScene();
      const views = sc.views();
      if (views.length) sc.setView(views[0][0]);
    }
  };
  $("filter").oninput = (e) => {
    st().query = e.target.value;
    renderPartList();
  };
}

// ---------------- parts list and inspector ----------------
let items = [];

function itemById(id) {
  const found = items.find((it) => it.id === id);
  if (found) return found;
  const ctx = { car: carCtx, pcb6: pcb6Ctx, parts: partsCtx }[sceneId];   // on stage but not in the list (the console trim, a mirror)
  const p = ctx && ctx.pickables.find((x) => x.id === id);
  return p ? infoItem(p) : null;
}

function renderPartFilters() {
  const s = st(), el = $("part-filters");
  el.innerHTML = "";
  for (const [k, label] of cur().filters) {
    const b = document.createElement("button");
    b.textContent = label;
    b.classList.toggle("active", k === s.filter);
    b.onclick = () => {
      s.filter = k;
      el.querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
      renderPartList();
    };
    el.appendChild(b);
  }
}

function renderPartList() {
  const sc = cur(), s = st();
  items = sc.items();
  $("part-count").textContent = items.length;
  $("parts-scope").textContent = sc.scope;
  $("filter").placeholder = sc.placeholder;
  if ($("filter").value !== s.query) $("filter").value = s.query;
  const list = $("part-list");
  list.innerHTML = "";
  const q = s.query.trim().toLowerCase();
  for (const it of items) {
    if (s.filter !== "all" && !it.tags.has(s.filter)) continue;
    if (q && !it.text.includes(q)) continue;
    const b = document.createElement("button");
    b.className = "item-btn" + (it.id === s.selected ? " active" : "") + (s.hidden.has(it.id) ? " dim" : "");
    b.dataset.name = it.id;
    b.innerHTML = `<span><b>${rowTitle(it.name)}</b><br><small class="muted">${it.sub}</small></span><span class="pill ${it.pill[1]}">${it.pill[0]}</span>`;
    b.onclick = () => selectItem(it.id);
    list.appendChild(b);
  }
  if (!list.children.length) {
    list.innerHTML = `<div class="muted">${items.length ? "Nothing matches this filter." : "Loading the parts of this scene…"}</div>`;
  }
}

function markSelection(reveal = false) {
  const s = st();
  document.querySelectorAll("#part-list .item-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.name === s.selected);
    b.classList.toggle("dim", s.hidden.has(b.dataset.name));
    if (reveal && b.dataset.name === s.selected) b.scrollIntoView({ block: "nearest" });
  });
  for (const c of callouts) c.el.classList.toggle("active", c.pid === s.selected);
  $("show-all-btn").checked = !s.hidden.size && !s.isolated;
}

function afterSelectionChange(reveal = false) {
  applyLayers();
  if (cur().ownHighlight) applyV1Look();
  rebuildSelectionBoxes();
  markSelection(reveal);
  renderInspector();
}

/** Selects a part (picking it again clears it), from the 3-D view, a label or the list. */
function selectItem(id, reveal = false) {
  const s = st();
  s.selected = id && s.selected !== id ? id : null;
  s.isolated = null;
  afterSelectionChange(reveal);
}

function renderInspector() {
  const s = st();
  const it = s.selected ? itemById(s.selected) : null;
  if (!it || rfActive) {
    kit.inspector(null);
    return;
  }
  kit.inspector({
    name: it.name, sub: it.sub, pill: it.pill, rows: it.rows, downloads: it.downloads,
    isolated: it.has3d ? s.isolated === it.id : undefined,
    canHide: it.has3d,
    extra: it.has3d ? [{ act: "zoom", label: "Zoom to" }] : [],
    onAction: (act) => {
      if (act === "close") selectItem(null);
      else if (act === "isolate") {
        s.isolated = s.isolated === it.id ? null : it.id;
        afterSelectionChange();
      } else if (act === "hide") {
        s.hidden.add(it.id);
        s.selected = null;
        s.isolated = null;
        afterSelectionChange();
      } else if (act === "zoom") zoomToPart(it.id);
    },
  });
  document.querySelectorAll("#detail details").forEach((d) => { d.open = true; });   // the card in the panel has the room
}

// ---------------- part labels (callout pills with leader lines) ----------------
function buildCallouts() {
  calloutLayer.innerHTML = "";
  callouts = [];
  for (const [pid, label] of cur().callouts()) {
    const el = document.createElement("div");
    el.className = "callout-pill" + (pid === st().selected ? " active" : "");
    el.innerHTML = `<span>${label}</span><span class="x-btn" title="Hide this label">×</span>`;
    el.style.display = "none";
    el.onclick = (e) => {
      if (e.target.classList.contains("x-btn")) hiddenCallouts.add(`${sceneId}:${pid}`);
      else selectItem(pid, true);
    };
    calloutLayer.appendChild(el);
    callouts.push({ pid, el, w: 0, ax: 0, ay: 0, bx: 0, by: 0 });
  }
}

const _anchor = new THREE.Vector3();
function updateCallouts() {
  const w = stageEl.clientWidth || 640, h = stageEl.clientHeight || 480;
  octx.clearRect(0, 0, w, h);
  const s = st();
  const shown = [];
  for (const c of callouts) {
    let ok = labelsOn && mediaEl.hidden && !hiddenCallouts.has(`${sceneId}:${c.pid}`) && !s.hidden.has(c.pid) &&
      (!s.isolated || s.isolated === c.pid) && partBox(c.pid, _box);
    if (ok) {
      _box.getCenter(_anchor).project(camera);
      ok = _anchor.z < 1 && Math.abs(_anchor.x) < 0.97 && Math.abs(_anchor.y) < 0.97;
    }
    if (!ok) { c.el.style.display = "none"; continue; }
    c.ax = (_anchor.x * 0.5 + 0.5) * w;
    c.ay = (-_anchor.y * 0.5 + 0.5) * h;
    shown.push(c);
  }
  if (!shown.length) return;
  // labels fan out from the middle of the labelled parts, keep clear of the stage's own boxes and of each other
  const cx = shown.reduce((t, c) => t + c.ax, 0) / shown.length;
  const cy = shown.reduce((t, c) => t + c.ay, 0) / shown.length;
  const stageBox = stageEl.getBoundingClientRect();
  const blocks = [document.querySelector(".stage-title"), $("dimension"), hudPreviewBox, $("inspect-hud"), errorEl]
    .filter((el) => !el.hidden).map((el) => el.getBoundingClientRect())
    .map((r) => ({ left: r.left - stageBox.left, right: r.right - stageBox.left, top: r.top - stageBox.top, bottom: r.bottom - stageBox.top }));
  shown.sort((p, q) => p.ay - q.ay);
  const placed = [];
  for (const c of shown) {
    c.el.style.display = "inline-flex";
    if (!c.w) c.w = c.el.offsetWidth || 96;
    let dx = c.ax - cx, dy = c.ay - cy;
    const len = Math.hypot(dx, dy);
    if (len < 1) { dx = 0; dy = -1; } else { dx /= len; dy /= len; }
    const half = c.w / 2 + 6;
    const bx = Math.max(half + 6, Math.min(w - half - 6, c.ax + dx * 84));
    let lo = 60, hi = h - 48, covered = false;
    for (const r of blocks) {
      if (bx + half < r.left || bx - half > r.right) continue;
      if (r.bottom - r.top > h * 0.45) covered = covered || (c.ay > r.top - 12 && c.ay < r.bottom + 12);
      else if (r.top < h / 2) lo = Math.max(lo, r.bottom + 14);
      else hi = Math.min(hi, r.top - 14);
    }
    if (covered || lo > hi) { c.el.style.display = "none"; continue; }
    let by = Math.max(lo, Math.min(hi, c.ay + dy * 56 - 12));
    for (let pass = 0; pass < 16; pass++) {
      const hit = placed.find((p) => Math.abs(p.bx - bx) < (p.w + c.w) / 2 + 10 && Math.abs(p.by - by) < 22);
      if (!hit) break;
      by = hit.by + 23 <= hi ? hit.by + 23 : Math.max(lo, hit.by - 23 * (pass + 1));
    }
    c.bx = bx;
    c.by = by;
    placed.push(c);
    const isSel = c.pid === s.selected;
    octx.strokeStyle = isSel ? "#f04d10" : "rgba(180, 198, 224, 0.55)";
    octx.lineWidth = isSel ? 1.8 : 1.1;
    octx.beginPath();
    octx.moveTo(c.ax, c.ay);
    octx.lineTo(bx, by);
    octx.stroke();
    octx.fillStyle = isSel ? "#f04d10" : "#ecf1f8";
    octx.beginPath();
    octx.arc(c.ax, c.ay, isSel ? 3.5 : 2.5, 0, Math.PI * 2);
    octx.fill();
    c.el.style.left = `${bx}px`;
    c.el.style.top = `${by}px`;
  }
}

// ---------------- project controls of the scenes (Model tab, below the standard block) ----------------
function buildSceneControls() {
  // car: display mount
  const updateMountCard = (id) => {
    const opt = plan.mount_options[id];
    $("mount-desc").innerHTML = `<strong>${opt.name}</strong><br>${opt.summary}<br><span class="muted">Display cables: ${opt.display_cable}</span>`;
  };
  updateMountCard("console_float");
  document.querySelectorAll("#mount-opts button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#mount-opts button").forEach((b) => b.classList.toggle("active", b === btn));
      carCtx.setMountOption(btn.dataset.mount);
      updateMountCard(btn.dataset.mount);
    };
  });

  // car: blinker and blind-spot simulator
  document.querySelectorAll("#sim-blinker button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#sim-blinker button").forEach((b) => b.classList.toggle("active", b === btn));
      carCtx.sim.blinker = btn.dataset.blink;
    };
  });
  document.querySelectorAll("#sim-target button[data-target]").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#sim-target button[data-target]").forEach((b) => b.classList.toggle("active", b === btn));
      carCtx.sim.targetType = btn.dataset.target;
    };
  });
  $("btn-target-side").onclick = () => {
    carCtx.sim.targetSide = carCtx.sim.targetSide === "L" ? "R" : "L";
    $("btn-target-side").textContent = `Side: ${carCtx.sim.targetSide === "L" ? "Left Lane" : "Right Lane"}`;
  };
  $("target-y").oninput = (e) => {
    carCtx.sim.autoDrive = false;
    $("sim-auto").checked = false;
    carCtx.sim.targetY = Number(e.target.value) / 10;
    $("target-y-out").textContent = `${carCtx.sim.targetY.toFixed(1)} m`;
  };
  $("speed-mph").oninput = (e) => {
    carCtx.sim.speedMph = Number(e.target.value);
    $("speed-out").textContent = `${e.target.value} mph`;
  };
  $("sim-auto").onchange = (e) => { carCtx.sim.autoDrive = e.target.checked; };
  $("sim-audio").onchange = (e) => {
    carCtx.sim.audioOn = e.target.checked;
    if (e.target.checked) carCtx.playPiezoBeep(3000, 0.08);
  };
  $("sim-night").onchange = (e) => { carCtx.sim.nightMode = e.target.checked; };
  $("sim-hud-pip").onchange = (e) => { hudPreviewBox.hidden = rfActive || !(sceneId === "car" && e.target.checked); };
  $("btn-tpms-beep").onclick = () => {
    const prev = carCtx.sim.audioOn;
    carCtx.sim.audioOn = true;
    carCtx.triggerTpmsChime();
    carCtx.sim.audioOn = prev;
  };
  document.querySelector(".hud-preview-bar span").textContent = `${enc.display.split(" ").slice(0, 2).join(" ")} · live UI`;

  // car: blueprint and harness layers
  $("car-xray").onchange = (e) => carCtx.setShellXray(e.target.checked);
  $("car-fov").onchange = (e) => carCtx.setFovVisible(e.target.checked);
  for (const k of ["cameras", "power", "signals", "alerts", "sensors", "rf"]) {
    $(`h-${k}`).onchange = (e) => carCtx.setHarnessVisible(k, e.target.checked);
  }
  document.querySelectorAll(".layer-swatch[data-system]").forEach((sw) => {
    sw.style.background = `#${CAR_SYSTEMS[sw.dataset.system].toString(16).padStart(6, "0")}`;
  });

  // carrier PCB: enclosure stack, copper layers, pinout
  $("pcb6-stack").onchange = (e) => {
    pcb6Ctx.setMountStackVisible(e.target.checked);
    $("enclosure-card").hidden = !e.target.checked;
    refreshScene();
    if (e.target.checked) applyView([0.30, -0.34, 0.26], [0, 0, -0.01], "Printed enclosure: bezel, housing, lid (+ display, Pi, PCB dummies)", 0.002, 10);
    else SCENES.pcb6.setView("iso");
  };
  const o = enc.overall_mm, b = enc.box_mm, pc = enc.pcb_constraints, dm = enc.display_mount, hw = enc.hardware, fit = facts.gates.enclosure;
  $("enclosure-card").innerHTML = `<strong>Printed enclosure for the ${enc.display} (${fit.passed}/${fit.total} fit checks pass)</strong><br>
    Overall ${facts.overall}, ${enc.proud_of_trim_mm} mm proud of the trim · rear box ${b.width} × ${b.height} mm, ${b.behind_plate} mm behind the plate (pocket ≥ ${b.clear_pocket_depth_needed} mm) · Pi ports face the ${enc.ports_face}. Mounted ${enc.mount}.<br>
    Display: ${dm.screws}; ear holes ${dm.ear_holes_mm.join(" × ")} mm (measure). Cables: ${dm.cable_slot}.<br>
    Openings into the box: ${facts.openings}.<br>
    Screws: ${hw.bezel_to_plate}; ${hw.lid_to_box}; ${hw.pcb_to_posts}; ${hw.pi_to_posts}. ${hw.inserts}.<br>
    Fan: ${hw.fan}.<br>
    Antenna: ${hw.antenna}.<br>
    <span class="muted">PCB keep-outs: parts ≤ ${pc.max_part_height_mm} mm · ${pc.fan_zone} · ${pc.sma_strip} · ${pc.corners}.</span><br>
    <a href="${ENC_DIR}README.md" target="_blank">Enclosure README</a> · STL: ${plan.enclosure.print_files.map((f) => `<a href="${f}" download>${f.split("/").pop().replace("print_", "").replace(".stl", "")}</a>`).join(" · ")}`;
  for (const r of plan.v1_v2_pinout) {
    const cls = r.match === "EXACT" ? "pass" : (r.match === "FIXED" ? "buy" : "info");
    const div = document.createElement("div");
    div.className = "wire-card";
    div.innerHTML = `<div class="wire-head"><strong class="wire-pin">${r.pin}</strong><span class="pill ${cls}">${r.match}</span></div><div class="muted">v1: ${r.v1}</div><div>v2: ${r.v2}</div>`;
    $("v1-v2-pinout").appendChild(div);
  }
  plan.pcb6_stackup.forEach((ly, idx) => {
    const row = document.createElement("label");
    row.className = "layer-row";
    row.title = ly.role;
    row.innerHTML = `<input type="checkbox" checked /><span class="layer-swatch"></span><span><b>${ly.layer}</b> · <span class="muted">${ly.role.slice(0, 44)}…</span></span>`;
    row.querySelector(".layer-swatch").style.background = ly.color;
    row.querySelector("input").onchange = (e) => pcb6Ctx.setLayerVisible(idx, e.target.checked);
    $("pcb6-layers").appendChild(row);
  });

  // printed parts: product and what is shown with it
  for (const [id, label] of partsCtx.list) {
    const btn = document.createElement("button");
    btn.textContent = label;
    btn.dataset.product = id;
    btn.onclick = () => { if (partsCtx.loaded) setPartsProduct(id); };
    $("parts-products").appendChild(btn);
  }
  for (const opt of ["bought", "context", "fov", "glow"]) {
    const box = $(`parts-${opt}`);
    box.checked = partsCtx.options[opt];
    box.onchange = (e) => {
      partsCtx.setOption(opt, e.target.checked);
      if (opt === "bought" || opt === "context") {
        renderPartList();
        buildCallouts();
      }
    };
  }

  // v1 panel: what the board is and where its files are
  const hwv1 = manifest.hardware;
  $("v1-card").innerHTML = `<strong>${manifest.vehicle}</strong><br>${manifest.subtitle}<br>
    ${hwv1.mcu} · ${hwv1.rf_primary} · ${hwv1.display}.<br>
    <span class="muted">The OLED, DevKit, CC1101 and encoder modules are not in the 3-D model. Renders, Gerbers, BOM and firmware: tab Renders.</span>`;
}

/** The printed-parts panel follows the product on stage. */
function syncPartsPanel() {
  const id = partsCtx.current;
  document.querySelectorAll("#parts-products button").forEach((b) => b.classList.toggle("active", b.dataset.product === id));
  $("parts-card").innerHTML = partsCtx.card(id);
}

// ---------------- project tabs ----------------
function buildWiringTab() {
  const bp = plan.vehicle_blueprint;
  $("bp-dl").className = "dl-wide";
  $("bp-dl").innerHTML = [
    ["Vehicle", bp.model],
    ["L × W × H", `${bp.length_mm} × ${bp.width_body_mm} × ${bp.height_mm} mm`],
    ["Mirror Span", `${bp.width_mirrors_mm} mm`],
    ["Wheelbase", `${bp.wheelbase_mm} mm`],
    ["Track F / R", `${bp.track_front_mm} / ${bp.track_rear_mm} mm`],
    ["Tires", bp.tire_size],
    ["Console Pocket", bp.console_pocket_mm],
    ["Display", bp.display_7in_mm],
    ["Display Mount", bp.display_mount_holes_mm],
    ["Enclosure", bp.enclosure_mm],
    ["2-Layer PCB", bp.carrier_pcb_mm],
  ].map(([k, v]) => `<dt>${k}</dt><dd>${v || "—"}</dd>`).join("");
  for (const w of plan.wiring_harness) {
    const div = document.createElement("div");
    div.className = "wire-card";
    div.innerHTML = `<strong>${w.name}</strong><div class="wire-meta">${w.cable}</div><div>${w.route}</div><div class="muted gap-top">Protection: ${w.protection}</div>`;
    $("wiring-list").appendChild(div);
  }
  const railTot = {};
  const rows = plan.power_budget.map((p) => {
    const r = (railTot[p.rail] = railTot[p.rail] || { typ: 0, peak: 0 });
    r.typ += p.typ_a;
    r.peak += p.peak_a;
    return `<dt>${p.load} <span class="muted">(${p.rail})</span></dt><dd>${p.typ_a.toFixed(2)} A / ${p.peak_a.toFixed(2)} A pk</dd>`;
  }).join("");
  const limits = { "5V_PI": "TPS54560B buck, 5 A", "5V_ESP": "TPS54560B buck, 1 A design", "12V_PROT": "4 A fuse" };
  const totals = Object.entries(railTot).map(([k, v]) =>
    `<dt><b>${k} total</b> <span class="muted">(${limits[k] || ""})</span></dt><dd class="rail-total">${v.typ.toFixed(2)} A / ${v.peak.toFixed(2)} A pk</dd>`).join("");
  $("power-list").innerHTML = `<dl>${rows}${totals}</dl>`;
}

function buildBomTab() {
  let source = "ALL";
  const bom = plan.system_bom;
  let invCount = 0, buyCost = 0, optCost = 0;
  for (const r of bom) {
    if (r.source === "INVENTORY") invCount++;
    else if (r.source === "BUY") buyCost += r.cost_usd || 0;
    else optCost += r.cost_usd || 0;
  }
  $("sys-bom-summary").innerHTML = `<b>${invCount}</b> core items reused from your lab inventory ($0) · Core Buy Est: <b>~$${buyCost}</b> (+shipping) · Optional Phase 2: <b>~$${optCost}</b>`;
  const render = () => {
    const q = $("sys-bom-search").value.trim().toLowerCase();
    $("sys-bom-list").innerHTML = "";
    for (const r of bom) {
      if (source !== "ALL" && r.source !== source) continue;
      if (q && !`${r.item} ${r.category} ${r.notes} ${r.source}`.toLowerCase().includes(q)) continue;
      const cls = r.source === "INVENTORY" ? "pass" : (r.source === "BUY" ? "buy" : "info");
      const badge = r.source === "INVENTORY" ? `IN LAB (×${r.inv_stock})` : (r.cost_usd ? `BUY ~$${r.cost_usd}` : "IN LAB (OPT)");
      const card = document.createElement("div");
      card.className = "wire-card";
      card.innerHTML = `<div class="wire-head"><strong>${r.item}</strong><span class="pill ${cls}">${badge}</span></div><div class="muted">${r.category} · Qty ${r.qty}</div><div>${r.notes}</div>`;
      $("sys-bom-list").appendChild(card);
    }
    if (!$("sys-bom-list").children.length) $("sys-bom-list").innerHTML = '<div class="muted">Nothing matches this filter.</div>';
  };
  document.querySelectorAll("#bom-filter-pills button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#bom-filter-pills button").forEach((b) => b.classList.toggle("active", b === btn));
      source = btn.dataset.src;
      render();
    };
  });
  $("sys-bom-search").oninput = render;
  render();
}

function buildChecksTab() {
  // generated gates: counted here from the reports, never typed
  const gate = plan.order_gate;
  const open = gate.filter((g) => g.status !== "done");
  const pms = plan.premortem;
  const fixed = pms.filter((p) => p.status_keys.includes("fixed")).length;
  const you = pms.filter((p) => p.status_keys.includes("you")).length;
  const report = (name, g) => `<span class="pill ${g.ok ? "pass" : "fail"}">${name} ${g.passed}/${g.total}</span>`;
  $("gate-summary").innerHTML = report("Enclosure · make_enclosure.py", facts.gates.enclosure) +
    report("Mounts · make_mounts.py", facts.gates.mounts) +
    `<span class="pill ${open.length ? "hold" : "pass"}">Order gate ${gate.length - open.length}/${gate.length}</span>` +
    `<span class="pill info">Premortem ${fixed}/${pms.length} fixed</span>`;

  $("gate-verdict").innerHTML = open.length
    ? `<b>v2 PCB: not yet.</b> ${gate.length - open.length} of ${gate.length} gates done; open: ${open.map((g) => g.id).join(", ")}. The v1 panel is orderable after one fix (ERC/DRC 0/0; its regulator's heatsink pour is split: audit V1-01) but has no place in the car if the 7" display takes the pocket.`
    : "<b>All gates green: the v2 PCB can be ordered.</b>";
  const GATE_PILL = { done: ["pass", "DONE"], you: ["buy", "YOU"], next: ["info", "NEXT"] };
  for (const g of gate) {
    const [cls, txt] = GATE_PILL[g.status] || ["pa", g.status];
    const div = document.createElement("div");
    div.className = "wire-card";
    div.innerHTML = `<div class="wire-head"><strong>${g.id} · ${g.needed}</strong><span class="pill ${cls}">${txt}</span></div><div class="muted">${g.detail}</div>`;
    $("gate-list").appendChild(div);
  }

  const STATUS_PILL = { fixed: ["pass", "FIXED"], you: ["buy", "YOU"], plan: ["info", "PLAN"], phase2: ["info", "PHASE 2"], accepted: ["pa", "ACCEPTED"] };
  const catSel = $("pm-category");
  ["", ...new Set(pms.map((p) => p.category))].forEach((c) => {
    catSel.add(new Option(c ? `${c} (${pms.filter((p) => p.category === c).length})` : `All groups (${pms.length})`, c));
  });
  let status = "all";
  $("pm-count").textContent = `${pms.length} items · ${fixed} fixed · ${you} need you`;
  const render = () => {
    const el = $("premortem-list");
    el.innerHTML = "";
    const shown = pms.filter((p) => (!catSel.value || p.category === catSel.value) && (status === "all" || p.status_keys.includes(status)));
    for (const pm of shown) {
      const pills = pm.status_keys.map((k) => `<span class="pill ${(STATUS_PILL[k] || ["pa"])[0]}">${(STATUS_PILL[k] || [0, k])[1]}</span>`).join(" ");
      const div = document.createElement("div");
      div.className = "wire-card";
      div.innerHTML = `<div class="wire-head"><strong>${pm.id} · ${pm.title}</strong><span class="pills">${pills}</span></div>
        <div class="muted">${pm.category} · Likely: ${pm.likelihood}${pm.cause ? ` · ${pm.cause}` : ""}</div>
        <div class="pm-fix">${pm.fix}</div>
        ${pm.status && pm.status !== "Fixed" ? `<div class="muted">Status: ${pm.status}</div>` : ""}`;
      el.appendChild(div);
    }
    if (!shown.length) el.innerHTML = '<div class="muted">Nothing in this filter.</div>';
  };
  catSel.onchange = render;
  document.querySelectorAll("#pm-status-pills button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#pm-status-pills button").forEach((b) => b.classList.toggle("active", b === btn));
      status = btn.dataset.st;
      render();
    };
  });
  render();
}

function buildRendersTab() {
  for (const r of manifest.studio_renders) {
    const b = document.createElement("button");
    b.className = "item-btn";
    b.innerHTML = `<span>${r.title}</span><span class="pill pass">PNG</span>`;
    b.onclick = () => showStudioImage(r.file, r.title);
    $("studio-list").appendChild(b);
  }
  for (const d of manifest.downloads) {
    const a = document.createElement("a");
    a.className = "item-btn";
    a.href = d.href;
    a.innerHTML = `<span>${d.label}</span><span class="pill pass">${d.badge}</span>`;
    $("dl-list").appendChild(a);
  }
  const hw = manifest.hardware, fw = manifest.firmware;
  const dl = (rows) => rows.map(([k, v]) => `<dt>${k}</dt><dd>${v || "—"}</dd>`).join("");
  $("hw-dl").className = "dl-wide";
  $("hw-dl").innerHTML = dl([["MCU", hw.mcu], ["Primary RF", hw.rf_primary], ["OLED Display", hw.display],
    ["Power Tree", hw.power], ["Wheel Sensors", hw.sensors], ["v1 Status", hw.status]]);
  $("fw-dl").classList.add("dl-wide");
  $("fw-dl").innerHTML = dl([["Framework", fw.framework], ["Source Path", fw.path], ["Capabilities", fw.modes]]);
  $("media-close").onclick = hideMedia;
  $("back-3d").onclick = hideMedia;
}

function buildChecklistTab() {
  const STORE_KEY = "yaris_ia_bsm_tpms_checklists_v2";   // the owner's ticks live under this key: do not rename it
  const GROUPS = { collect: "checklist_collect", buy: "checklist_buy", measure: "checklist_measure",
    bench: "checklist_bench", tools: "checklist_tools", steps: "build_steps" };
  let done = {};
  try { done = JSON.parse(localStorage.getItem(STORE_KEY) || "{}"); } catch { done = {}; }
  let group = "collect";
  const all = Object.values(GROUPS).flatMap((k) => plan[k]);

  const render = () => {
    for (const [g, k] of Object.entries(GROUPS)) {
      $(`chk-cnt-${g}`).textContent = `${plan[k].filter((x) => done[x.id]).length}/${plan[k].length}`;
    }
    const total = all.filter((x) => done[x.id]).length;
    $("chk-count").textContent = `${total} / ${all.length} done`;
    kit.setTabBadge("checklist", `${total}/${all.length}`);
    const list = plan[GROUPS[group]];
    const n = list.filter((x) => done[x.id]).length;
    const pct = list.length ? Math.round((n / list.length) * 100) : 0;
    $("chk-prog-bar").style.width = `${pct}%`;
    $("chk-group-count").textContent = `this list ${n}/${list.length}`;
    $("chk-prog-label").textContent = `${n} of ${list.length} completed (${pct}%) in this list. Saved automatically in this browser, per address (same port).`;
    const el = $("checklist-list");
    el.innerHTML = "";
    for (const it of list) {
      const card = document.createElement("div");
      card.className = `chk-item${done[it.id] ? " done" : ""}`;
      const meta = it.where || it.cost || it.phase || "";
      card.innerHTML = `<label class="chk-row"><input type="checkbox" ${done[it.id] ? "checked" : ""} /><div>
        ${meta ? `<div class="chk-meta"><span class="pill info">${meta}</span></div>` : ""}<div class="chk-title">${it.text}</div></div></label>`;
      card.querySelector("input").onchange = (e) => {
        done[it.id] = e.target.checked;
        try { localStorage.setItem(STORE_KEY, JSON.stringify(done)); } catch { kit.toast("This browser did not save the tick"); }
        render();
      };
      el.appendChild(card);
    }
  };
  document.querySelectorAll("#chk-subtabs button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#chk-subtabs button").forEach((b) => b.classList.toggle("active", b === btn));
      group = btn.dataset.chk;
      render();
    };
  });
  $("chk-reset").onclick = () => {
    const ticked = Object.values(done).filter(Boolean).length;
    if (ticked && !window.confirm(`Clear all ${ticked} ticked items in every checklist? This can't be undone.`)) return;
    done = {};
    try { localStorage.removeItem(STORE_KEY); } catch { kit.toast("This browser did not clear the saved ticks"); }
    render();
  };
  render();
}

// ---------------- RF bench: a project tab that takes the stage ----------------
function setRfActive(on) {
  rfActive = on;
  for (const el of [renderer.domElement, overlayEl, calloutLayer, document.querySelector(".stage-title"), $("dimension"), $("stage-foot")]) el.hidden = on;
  $("rf-stage").hidden = !on;
  tipEl.hidden = true;
  if (on) {
    clearError();
    setSummary("315 MHz RF bench · USRP B205mini TX ↔ ESP32 + E07-M1101D (CC1101) RX · needs serve_viewer.py for its /api/rf backend");
  }
  rfBenchCtx.setActive(on);
  refreshScene();
  if (!on) resize();
}

// ---------------- picking ----------------
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let downPos = null;

/** The pick id under the pointer, or null. */
function pickCurrent(clientX, clientY) {
  if (rfActive || !mediaEl.hidden || !SCENES.car) return null;
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const sc = cur();
  const cutOn = !sc.ownCut && st().cut !== "none";
  // Printed parts: only the products on show (the others hold ~0.5 M hidden triangles)
  const hits = raycaster.intersectObjects(sceneId === "parts" ? partsCtx.raycastRoots() : [sc.root], true);
  // The Raycaster ignores `visible`: skip anything hidden itself or under a hidden group, and what a cut took away.
  // Keep-out volumes are picked only when no part is behind the click.
  let fallback = null;
  for (const h of hits) {
    if (sceneId === "parts" && partsCtx.skipHit(h)) continue;   // cut away by the section, or see-through
    let obj = h.object, hidden = false, pid = null, low = false, whole = false;
    while (obj && obj !== sc.root) {
      if (!obj.visible) { hidden = true; break; }
      if (obj.userData.noClip) whole = true;
      if (!pid && obj.userData.pickId) {
        pid = obj.userData.pickId;
        low = Boolean(obj.userData.lowPriority);
      }
      obj = obj.parent;
    }
    if (hidden || !pid || (cutOn && !whole && clipPlane.distanceToPoint(h.point) < 0)) continue;
    if (!low) return pid;
    if (!fallback) fallback = pid;
  }
  return fallback;
}

renderer.domElement.addEventListener("pointermove", (e) => {
  const pid = pickCurrent(e.clientX, e.clientY);
  const it = pid && itemById(pid);
  if (!it) { tipEl.hidden = true; renderer.domElement.style.cursor = "grab"; return; }
  renderer.domElement.style.cursor = "pointer";
  tipEl.textContent = it.tip || it.name;
  tipEl.style.left = `${e.clientX + 14}px`;
  tipEl.style.top = `${e.clientY + 14}px`;
  tipEl.hidden = false;
});
renderer.domElement.addEventListener("pointerleave", () => { tipEl.hidden = true; });
renderer.domElement.addEventListener("pointerdown", (e) => { downPos = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener("pointerup", (e) => {
  if (!downPos || Math.hypot(e.clientX - downPos[0], e.clientY - downPos[1]) > 5) return;
  const pid = pickCurrent(e.clientX, e.clientY);
  if (pid && itemById(pid)) selectItem(pid, true);
});

window.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !SCENES.car) return;
  if (!mediaEl.hidden) hideMedia();
  else if (!rfActive) selectItem(null);
});

// ---------------- start ----------------
const PLAN_KEYS = ["project", "vehicle_blueprint", "mount_options", "v1_v2_pinout", "pcb6_stackup", "wiring_harness", "power_budget",
  "system_bom", "checklist_collect", "checklist_buy", "checklist_measure", "checklist_bench", "checklist_tools", "build_steps",
  "premortem", "order_gate", "enclosure"];
const MANIFEST_KEYS = ["vehicle", "subtitle", "dims_mm", "items", "bom", "studio_renders", "hardware", "firmware", "downloads"];

async function getJson(url) {
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    throw new Error(`${url}: ${err.message || err}`);
  }
}

async function init() {
  // Shared chrome (Viewer Standard v1): tabs, header tools, shortcuts, collapsible panel
  kit = initKit({
    project: "tpms",
    title: "Yaris iA BSM + TPMS v2",
    canvas: renderer.domElement,
    overlay: overlayEl,
    render: () => renderer.render(scene, camera),
    tabs: ["model", "parts", ["wiring", "Wiring"], ["bom", "BOM"], "checks", "renders", "checklist", ["rf", "RF Bench"]],
    onTab: (id, prev) => {
      if (id !== "renders") hideMedia();
      if (id === "rf") setRfActive(true);
      else if (prev === "rf") setRfActive(false);
    },
    shortcuts: [{ key: "S", label: "Next scene (car, carrier PCB, printed parts, v1 PCB)", run: nextScene }],
  });

  try {
    [manifest, plan, enc, mr] = await Promise.all([getJson("manifest.json"), getJson("system_plan.json"),
      getJson(`${ENC_DIR}enclosure_report.json`), getJson(`${ENC_DIR}mounts_report.json`)]);
  } catch (err) {
    fatal(`Could not load the viewer's data (${err.message}).\nStart the viewer with python3 04-viewer/serve_viewer.py (browsers block file:// pages). ` +
      "What writes each file: manifest.json: python3 04-viewer/make_viewer.py · system_plan.json: edited by hand, then python3 04-viewer/sync_plan.py · " +
      "enclosure_report.json: python3 01-hardware/enclosure/make_enclosure.py · mounts_report.json: python3 01-hardware/enclosure/make_mounts.py.");
    return;
  }
  const lacks = [...PLAN_KEYS.filter((k) => plan[k] === undefined).map((k) => `system_plan.json: "${k}"`),
    ...["console_float", "dash_top"].filter((k) => !plan.mount_options?.[k]).map((k) => `system_plan.json: "mount_options.${k}"`),
    ...["assembly", "print_files"].filter((k) => !plan.enclosure?.[k]).map((k) => `system_plan.json: "enclosure.${k}"`),
    ...MANIFEST_KEYS.filter((k) => manifest[k] === undefined).map((k) => `manifest.json: "${k}"`)];
  if (lacks.length) {
    fatal(`The viewer's data lacks ${lacks.join(", ")}.\nsystem_plan.json is edited by hand (restore the key from git), except "premortem", "order_gate" ` +
      "and \"enclosure\": python3 04-viewer/sync_plan.py writes those. manifest.json: python3 04-viewer/make_viewer.py. Then reload.");
    return;
  }
  try {
    facts = hardwareFacts(enc, mr);
  } catch (err) {
    fatal(err.message);
    return;
  }

  carCtx = createCarBlueprintScene(carRoot, { enc, mr, facts });
  pcb6Ctx = createPcb6Scene(pcb6Root, plan.pcb6_stackup, plan.enclosure, enc, facts);
  partsCtx = createProductsScene(partsRoot, { enc, mr, facts });
  rfBenchCtx = createRfBenchUI();
  buildScenes();
  wireStandardControls();
  buildSceneControls();
  buildWiringTab();
  buildBomTab();
  buildChecksTab();
  buildRendersTab();
  buildChecklistTab();
  await switchScene("car", { keepAddress: true });
  kit.ready();

  // what arrives later: the real printed parts in the car, the enclosure stack of the carrier scene
  carCtx.printedReady.then((err) => {
    if (sceneId === "car") refreshScene();
    if (err) {
      console.error(err);
      if (sceneId === "car") {
        showError(`The printed parts of the car scene did not load (${err.message || err}): plain boxes stand in for them. ` +
          "Regenerate them with python3 01-hardware/enclosure/make_enclosure.py and make_mounts.py, then reload.");
      }
    }
  });
  pcb6Ctx.ready.then(() => { if (sceneId === "pcb6") refreshScene(); });
  const wanted = new URLSearchParams(location.hash.replace(/^#/, "")).get("scene");
  if (wanted && wanted !== "car") {
    if (SCENES[wanted]) switchScene(wanted);
    else kit.toast(`There is no scene "${wanted}" in this viewer`);
  }

  let last = performance.now();
  function tick(now) {
    requestAnimationFrame(tick);
    const dt = Math.min(0.05, (now - last) * 0.001);
    last = now;
    if (rfActive) return;                            // the RF dashboard is on the stage

    if (sceneId === "car") {
      const status = carCtx.update(dt, now);
      if (carCtx.sim.autoDrive) {
        $("target-y").value = String(Math.round(carCtx.sim.targetY * 10));
        $("target-y-out").textContent = `${carCtx.sim.targetY.toFixed(1)} m`;
      }
      if (status.danger) {
        bsmStatePill.className = "pill fail";
        bsmStatePill.textContent = status.beepMuted ? "⚠ DANGER · LED (beep auto-muted)" : "⚠ DANGER · BEEP";
      } else if (status.hazard) {
        bsmStatePill.className = "pill pa";
        bsmStatePill.textContent = "HAZARD · SILENT";
      } else if (status.occL || status.occR) {
        bsmStatePill.className = "pill pa";
        bsmStatePill.textContent = status.speedGateOk ? `OCCUPIED (${status.occL ? "L" : "R"})` : "LOW SPD GATE";
      } else {
        bsmStatePill.className = "pill pass";
        bsmStatePill.textContent = "CLEAR";
      }
    } else if (sceneId === "parts" && partsCtx.loaded && mediaEl.hidden) {
      partsCtx.update(dt, now);
    }

    controls.autoRotate = spinOn && mediaEl.hidden;
    controls.update(dt);
    updateSelectionBoxes();
    renderer.render(scene, camera);
    updateCallouts();
  }
  requestAnimationFrame(tick);
}

init();
