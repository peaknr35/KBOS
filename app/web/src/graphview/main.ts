// The graph.html viewer for `kbos graphify`: one offline page, three.js bundled in (vite.graphview.config.ts →
// app/src/kbos/graphify/viewer.js). Reads window.KBOS_GRAPH (written by graphify/html.py), lays the project out in 3D
// (each community gets its own region, a small force layout inside it), and lets you search, filter edge types,
// hover, and click a node to see its links with their provenance and the file:line they came from.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

type RawNode = [string, string, string, string, number, number, number, string];   // id label kind file line community degree summary
type RawEdge = [number, number, number, number, string];                           // src dst type confidence(1 = extracted) evidence
interface Data {
  name: string; root: string; built_at: string; total_nodes: number; total_edges: number;
  types: string[]; communities: { id: number; label: string }[]; nodes: RawNode[]; edges: RawEdge[];
}
declare global { interface Window { KBOS_GRAPH: Data } }

const KIND_COLOR: Record<string, string> = {
  file: "#94a3b8", script: "#a3e635", doc: "#fda4af", module: "#7dd3fc", class: "#f0abfc", function: "#7dd3fc",
  method: "#38bdf8", table: "#fcd34d", view: "#fbbf24", package: "#c4b5fd", command: "#bef264", image: "#5eead4",
  media: "#2dd4bf", concept: "#fb923c", wiki_page: "#86efac", section: "#fecdd3", folder: "#64748b",
};
const TYPE_COLOR: Record<string, string> = {
  imports: "#7dd3fc", calls: "#fcd34d", defines: "#475569", inherits: "#f0abfc", contains: "#334155",
  defines_table: "#fbbf24", references_table: "#fbbf24", reads_table: "#fde68a", writes_table: "#f97316",
  runs: "#a3e635", links_to: "#fda4af", mentions: "#e879f9", documents: "#86efac",
  explains: "#fb923c", implements: "#fb923c", related_to: "#fdba74", depicts: "#5eead4",
};
const PALETTE = ["#7dd3fc", "#f0abfc", "#fcd34d", "#86efac", "#fda4af", "#c4b5fd", "#5eead4", "#fdba74", "#a3e635",
  "#f9a8d4", "#93c5fd", "#fde68a", "#6ee7b7", "#d8b4fe", "#fca5a5", "#67e8f9"];

const D = window.KBOS_GRAPH;
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const N = D.nodes.length;
const nbr: number[][] = D.nodes.map(() => []);                 // edge indexes per node
D.edges.forEach((e, k) => { nbr[e[0]].push(k); nbr[e[1]].push(k); });

// ------------------------------------------------------------------ layout
function layout(): THREE.Vector3[] {
  const pos = D.nodes.map(() => new THREE.Vector3());
  const groups = new Map<number, number[]>();
  D.nodes.forEach((n, i) => { const c = n[5] >= 0 ? n[5] : -1; (groups.get(c) || groups.set(c, []).get(c)!).push(i); });
  const order = [...groups.entries()].sort((a, b) => b[1].length - a[1].length);
  const golden = Math.PI * (3 - Math.sqrt(5));
  const locals = order.map(([, members]) => forces(members, 14 + 7 * Math.cbrt(members.length)));
  const size = locals.map((l) => l.reduce((m, p) => Math.max(m, p.length()), 10));
  // the biggest community sits in the middle; the others on a shell far enough out that regions don't overlap
  const R = size[0] + (size[1] || 0) * 1.2 + 30;
  order.forEach(([, members], gi) => {
    const k = gi - 1, n = order.length - 1;
    const y = n > 1 ? 1 - (k / (n - 1)) * 2 : 0, r = Math.sqrt(1 - y * y), t = golden * k;
    const centre = gi === 0 ? new THREE.Vector3() : new THREE.Vector3(Math.cos(t) * r, y, Math.sin(t) * r).multiplyScalar(R + size[gi]);
    members.forEach((m, j) => pos[m].copy(centre).add(locals[gi][j]));
  });
  return pos;
}

function forces(members: number[], spread: number): THREE.Vector3[] {
  const n = members.length, at = new Map(members.map((m, k) => [m, k]));
  const golden = Math.PI * (3 - Math.sqrt(5));
  const p = members.map((_, i) => {
    const y = n > 1 ? 1 - (i / (n - 1)) * 2 : 0, r = Math.sqrt(1 - y * y), t = golden * i;
    return new THREE.Vector3(Math.cos(t) * r, y, Math.sin(t) * r).multiplyScalar(spread);
  });
  if (n < 2 || n > 900) return p;
  const pairs: [number, number][] = [];
  members.forEach((m, a) => nbr[m].forEach((k) => {
    const o = D.edges[k][0] === m ? D.edges[k][1] : D.edges[k][0], b = at.get(o);
    if (b !== undefined && b > a) pairs.push([a, b]);
  }));
  const vel = p.map(() => new THREE.Vector3()), tmp = new THREE.Vector3();
  const steps = n > 300 ? 90 : 160;
  for (let s = 0; s < steps; s++) {
    const cool = 1 - s / steps;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      tmp.subVectors(p[i], p[j]);
      const d2 = Math.max(tmp.lengthSq(), 1);
      tmp.multiplyScalar(260 / (d2 * Math.sqrt(d2)));
      vel[i].add(tmp); vel[j].sub(tmp);
    }
    for (const [a, b] of pairs) {
      tmp.subVectors(p[b], p[a]);
      const d = Math.max(tmp.length(), 0.01);
      tmp.multiplyScalar(((d - 12) / d) * 0.05);
      vel[a].add(tmp); vel[b].sub(tmp);
    }
    for (let i = 0; i < n; i++) {
      vel[i].addScaledVector(p[i], -0.01);
      vel[i].clampLength(0, 4 * cool + 0.2);
      p[i].add(vel[i]);
      vel[i].multiplyScalar(0.6);
    }
  }
  return p;
}

// ------------------------------------------------------------------ scene
const host = $("map"), labelLayer = $("labels");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
host.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x05070d, 200, 900);
scene.add(new THREE.HemisphereLight(0xdbeafe, 0x0b1020, 1.1));
const key = new THREE.PointLight(0xffffff, 1.3, 0, 0); key.position.set(200, 260, 320); scene.add(key);
const camera = new THREE.PerspectiveCamera(50, 1, 0.5, 8000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.dampingFactor = 0.08; controls.autoRotate = true; controls.autoRotateSpeed = 0.4;
controls.addEventListener("start", () => { controls.autoRotate = false; });

const pos = layout();
const radius = D.nodes.map((n) => 1.3 + Math.min(5, Math.sqrt(n[6]) * 0.45));
const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 14, 10),
  new THREE.MeshLambertMaterial({ emissive: 0x1e293b, emissiveIntensity: 0.6 }), Math.max(N, 1));
scene.add(mesh);

const edgeGeo = new THREE.BufferGeometry();
const edgePts = new Float32Array(D.edges.length * 6), edgeCol = new Float32Array(D.edges.length * 6);
D.edges.forEach((e, k) => {
  const a = pos[e[0]], b = pos[e[1]];
  edgePts.set([a.x, a.y, a.z, b.x, b.y, b.z], k * 6);
});
edgeGeo.setAttribute("position", new THREE.BufferAttribute(edgePts, 3));
edgeGeo.setAttribute("color", new THREE.BufferAttribute(edgeCol, 3));
const lines = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.8 }));
scene.add(lines);

// ------------------------------------------------------------------ state + drawing
let colorBy: "kind" | "community" = "kind";
let hover = -1, selected = -1;
const typeOn = new Set(D.types.filter((t) => t !== "contains" && t !== "defines"));
let showInferred = true;
let matches = new Set<number>();

function nodeColor(i: number): THREE.Color {
  const n = D.nodes[i];
  const c = new THREE.Color(colorBy === "kind" ? KIND_COLOR[n[2]] || "#cbd5e1" : n[5] >= 0 ? PALETTE[n[5] % PALETTE.length] : "#475569");
  const focus = selected >= 0 ? selected : hover;
  if (matches.size && !matches.has(i)) c.multiplyScalar(0.25);
  else if (focus >= 0 && i !== focus && !nbr[focus].some((k) => D.edges[k][0] === i || D.edges[k][1] === i)) c.multiplyScalar(0.3);
  return c;
}

function draw() {
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3();
  for (let i = 0; i < N; i++) {
    const r = radius[i] * (i === hover || i === selected ? 1.7 : matches.has(i) ? 1.4 : 1);
    mesh.setMatrixAt(i, m.compose(pos[i], q, s.set(r, r, r)));
    mesh.setColorAt(i, nodeColor(i));
  }
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  const focus = selected >= 0 ? selected : hover, c = new THREE.Color();
  D.edges.forEach((e, k) => {
    const type = D.types[e[2]], inferred = e[3] < 1;
    const visible = typeOn.has(type) && (showInferred || !inferred);
    const lit = focus >= 0 && (e[0] === focus || e[1] === focus);
    if (!visible && !lit) c.setRGB(0, 0, 0);
    else {
      c.set(TYPE_COLOR[type] || "#94a3b8");
      const across = D.nodes[e[0]][5] !== D.nodes[e[1]][5];          // links between regions stay quiet until asked
      c.multiplyScalar(focus >= 0 ? (lit ? 1 : 0.05) : (inferred ? 0.18 : 0.42) * (across ? 0.45 : 1));
    }
    edgeCol.set([c.r, c.g, c.b, c.r, c.g, c.b], k * 6);
  });
  (edgeGeo.getAttribute("color") as THREE.BufferAttribute).needsUpdate = true;
}

// labels: the biggest hubs, plus whatever is hovered or selected
const labelled = D.nodes.map((_, i) => i).sort((a, b) => D.nodes[b][6] - D.nodes[a][6]).slice(0, 24);
const labelEls = new Map<number, HTMLDivElement>();
function label(i: number) {
  if (labelEls.has(i)) return;
  const el = document.createElement("div");
  el.className = "lbl";
  el.textContent = D.nodes[i][1].length > 36 ? D.nodes[i][1].slice(0, 35) + "…" : D.nodes[i][1];
  labelLayer.appendChild(el);
  labelEls.set(i, el);
}
labelled.forEach(label);

function placeLabels() {
  const w = host.clientWidth, h = host.clientHeight, v = new THREE.Vector3();
  labelEls.forEach((el, i) => {
    const keep = labelled.includes(i) || i === hover || i === selected;
    if (!keep) { el.remove(); labelEls.delete(i); return; }
    v.copy(pos[i]).project(camera);
    el.style.opacity = v.z > 1 ? "0" : i === hover || i === selected ? "1" : "0.8";
    el.style.transform = `translate(${((v.x + 1) / 2) * w + radius[i] + 6}px, ${((1 - v.y) / 2) * h - 8}px)`;
  });
}

// ------------------------------------------------------------------ panels
// Elements are built, never parsed from HTML text: strings only ever become text nodes, so nothing needs escaping.
type Child = Node | string | number | null | undefined | false;
function el<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> & { cls?: string; bg?: string } = {},
  ...children: Child[]): HTMLElementTagNameMap[K] {
  const { cls, bg, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  if (cls) node.className = cls;
  if (bg) node.style.background = bg;
  for (const c of children) if (c !== null && c !== undefined && c !== false) node.append(typeof c === "number" ? String(c) : c);
  return node;
}
const nodes = (xs: Child[]): (Node | string)[] =>
  xs.filter((x): x is Node | string | number => x !== null && x !== undefined && x !== false).map((x) => (typeof x === "number" ? String(x) : x));
function where(i: number) { const n = D.nodes[i]; return n[3] ? `${n[3]}${n[4] ? ":" + n[4] : ""}` : n[0]; }
const jump = (i: number, ...children: Child[]) => el("a", { onclick: () => select(i, true) }, ...children);

function showDetails(i: number) {
  const box = $("details");
  if (i < 0) { box.hidden = true; return; }
  const n = D.nodes[i];
  const groups = new Map<string, HTMLLIElement[]>();
  for (const k of nbr[i]) {
    const e = D.edges[k], out = e[0] === i, other = out ? e[1] : e[0];
    const g = `${D.types[e[2]]} ${out ? "→" : "←"}`;
    const prov = e[3] < 1 ? el("span", { cls: "inf" }, `INFERRED ${e[3].toFixed(1)}`) : el("span", { cls: "ext" }, "EXTRACTED");
    (groups.get(g) || groups.set(g, []).get(g)!).push(el("li", {}, jump(other, D.nodes[other][1]), " ", prov, el("div", { cls: "ev" }, e[4])));
  }
  const comm = D.communities.find((c) => c.id === n[5]);
  box.replaceChildren(...nodes([
    el("button", { cls: "x", onclick: () => select(-1), ariaLabel: "Close" }, "×"),
    el("h2", {}, n[1]),
    el("div", { cls: "meta" }, el("span", { cls: "chip", bg: KIND_COLOR[n[2]] || "#cbd5e1" }, n[2]), " ", where(i)),
    n[7] ? el("p", {}, n[7]) : null,
    comm ? el("div", { cls: "meta" }, `community: ${comm.label}`) : null,
    ...[...groups.entries()].flatMap(([g, items]) => [
      el("h3", {}, g, " ", el("small", {}, items.length)),
      el("ul", {}, ...items.slice(0, 40), items.length > 40 ? el("li", {}, `… ${items.length - 40} more`) : null),
    ]),
  ]));
  box.hidden = false;
}

function select(i: number, fly = false) {
  selected = i;
  if (i >= 0) label(i);
  showDetails(i);
  draw();
  if (fly && i >= 0) {
    const dir = camera.position.clone().sub(controls.target).normalize();
    controls.target.copy(pos[i]);
    camera.position.copy(pos[i]).addScaledVector(dir, 170);
  }
}

function legend() {
  const used = new Set(D.edges.map((e) => D.types[e[2]]));
  $("types").replaceChildren(...D.types.filter((t) => used.has(t)).map((t) => el("label", {},
    el("input", { type: "checkbox", checked: typeOn.has(t), onchange: (ev: Event) => {
      (ev.target as HTMLInputElement).checked ? typeOn.add(t) : typeOn.delete(t);
      draw();
    } }),
    el("i", { bg: TYPE_COLOR[t] || "#94a3b8" }), t)));
}

$("title").textContent = D.name;
$("stats").textContent = `${D.total_nodes.toLocaleString()} nodes · ${D.total_edges.toLocaleString()} edges` +
  (D.total_nodes > N ? ` (showing the ${N.toLocaleString()} most connected)` : "") + ` · built ${D.built_at.slice(0, 16).replace("T", " ")}`;
legend();
$<HTMLSelectElement>("colorby").onchange = (ev) => { colorBy = (ev.target as HTMLSelectElement).value as "kind" | "community"; draw(); };
$<HTMLInputElement>("inferred").onchange = (ev) => { showInferred = (ev.target as HTMLInputElement).checked; draw(); };
$<HTMLInputElement>("search").oninput = (ev) => {
  const q = (ev.target as HTMLInputElement).value.trim().toLowerCase();
  matches = new Set();
  if (q.length >= 2) D.nodes.forEach((n, i) => { if (n[1].toLowerCase().includes(q) || n[3].toLowerCase().includes(q)) matches.add(i); });
  const list = [...matches].sort((a, b) => D.nodes[b][6] - D.nodes[a][6]).slice(0, 12);
  $("results").replaceChildren(...list.map((i) => jump(i, D.nodes[i][1], " ", el("small", {}, where(i)))));
  draw();
};

// ------------------------------------------------------------------ interaction + loop
const ray = new THREE.Raycaster();
const tip = $("tip");
function pick(ev: PointerEvent): number {
  const rect = renderer.domElement.getBoundingClientRect();
  ray.setFromCamera(new THREE.Vector2(((ev.clientX - rect.left) / rect.width) * 2 - 1, -((ev.clientY - rect.top) / rect.height) * 2 + 1), camera);
  return ray.intersectObject(mesh, false)[0]?.instanceId ?? -1;
}
let down = { x: 0, y: 0 }, lastPick = 0;
renderer.domElement.addEventListener("pointerdown", (ev) => { down = { x: ev.clientX, y: ev.clientY }; });
renderer.domElement.addEventListener("pointerup", (ev) => {
  if (Math.hypot(ev.clientX - down.x, ev.clientY - down.y) > 5) return;
  select(pick(ev));
});
renderer.domElement.addEventListener("pointermove", (ev) => {
  const now = performance.now();
  if (now - lastPick < 40) return;
  lastPick = now;
  const i = pick(ev);
  tip.hidden = i < 0;
  if (i >= 0) {
    tip.replaceChildren(el("b", {}, D.nodes[i][1]), el("br"), `${D.nodes[i][2]} · ${where(i)}`);
    tip.style.transform = `translate(${ev.clientX + 14}px, ${ev.clientY + 10}px)`;
  }
  if (i === hover) return;
  if (hover >= 0 && hover !== selected) labelEls.get(hover)?.remove();
  hover = i;
  if (i >= 0) label(i);
  renderer.domElement.style.cursor = i >= 0 ? "pointer" : "grab";
  if (selected < 0) draw();
});

function resize() {
  const w = host.clientWidth || 800, h = host.clientHeight || 600;
  renderer.setSize(w, h, false);
  renderer.domElement.style.width = "100%"; renderer.domElement.style.height = "100%";
  camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(host);
resize();
let far = 60;
for (const p of pos) far = Math.max(far, p.length());
camera.position.set(0, far * 0.3, far * 2.2 + 40);
draw();
(function loop() {
  requestAnimationFrame(loop);
  controls.update();
  const fog = scene.fog as THREE.Fog, d = camera.position.distanceTo(controls.target);
  fog.near = d * 0.8; fog.far = d * 2.6;
  renderer.render(scene, camera);
  placeLabels();
})();
