// BrainScene — a living, anatomical point-cloud brain (three.js). Imperative on purpose: one canvas, one RAF loop.
// React talks to it through brainBus actions (fire / signal / pulse / alert) and a few methods (focus, setMaturity).
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { PATHWAYS, REGIONS, REGION, TOKEN_IN_COLOR, TOKEN_OUT_COLOR, UNITS, type BrainAction, type RegionId } from "./regions";

const IDS = REGIONS.map((r) => r.id);
const MAX_LINKS = 1500;   // wiki links drawn at most (an even sample of the real ones)
const IDX = Object.fromEntries(IDS.map((id, i) => [id, i])) as Record<RegionId, number>;
const DEEP = new Set<RegionId>(["thalamus", "hippocampus", "cingulate", "basal_ganglia"]);
const CEREBRAL = IDS.filter((id) => id !== "cerebellum" && id !== "brainstem");

const POINT_VERT = /* glsl */ `
  attribute float size;
  attribute vec3 color;
  varying vec3 vColor;
  uniform float uScale;
  void main() {
    vColor = color;
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = size * uScale / -mv.z;
    gl_Position = projectionMatrix * mv;
  }`;
const POINT_FRAG = /* glsl */ `
  varying vec3 vColor;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float core = smoothstep(0.5, 0.0, d);
    float a = core * core;
    if (a < 0.01) discard;
    gl_FragColor = vec4(vColor * a, a);
  }`;

function glowMaterial(scale: number) {
  return new THREE.ShaderMaterial({
    vertexShader: POINT_VERT,
    fragmentShader: POINT_FRAG,
    uniforms: { uScale: { value: scale } },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
}

/** Where a region sits; mirrored regions get a side (+1 right / −1 left). */
function anchor(id: RegionId, side = 1): THREE.Vector3 {
  const [x, y, z] = REGION[id].center;
  return new THREE.Vector3(REGION[id].mirrored ? Math.abs(x) * side : x, y, z);
}

interface Signal { active: boolean; a: THREE.Vector3; b: THREE.Vector3; m: THREE.Vector3; t: number; speed: number; color: THREE.Color }

export interface SceneOptions {
  lowPower?: boolean;
  onRegionClick?: (id: RegionId) => void;
  /** A lit neuron was clicked: it is neuron `n` of the `of` lit neurons in `region` (the server maps it to the item). */
  onNeuronClick?: (region: RegionId, n: number, of: number) => void;
  onFiring?: (levels: Partial<Record<RegionId, number>>) => void;
}

export class BrainScene {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private composer?: EffectComposer;
  private raf = 0;
  private clock = new THREE.Clock();
  private ro: ResizeObserver;

  private neurons!: THREE.Points;
  private nRegion!: Uint8Array;
  private nBase!: Float32Array;
  private nSpark!: Float32Array;
  private nSize!: Float32Array;
  private glows!: THREE.Points;
  private glowRegions: RegionId[] = [];
  private nReal!: Uint8Array;            // 1 = this neuron stands for a real stored item
  private litCount = new Int32Array(IDS.length);
  private selectedNeuron = -1;
  private hoverNeuron = -1;
  private hoverT = 0;
  private downAt: [number, number] = [0, 0];
  private tip!: HTMLDivElement;
  private links: [number, number][] = [];   // wiki [[links]] between Knowledge items (item indices)
  private linkLines?: THREE.LineSegments;
  private byRegion: number[][] = IDS.map(() => []);
  private signals: Signal[] = [];
  private sigPoints!: THREE.Points;

  private level = new Float32Array(IDS.length);
  private counts = new Float32Array(IDS.length);
  private alert = new Float32Array(IDS.length);
  private colors = IDS.map((id) => new THREE.Color(REGION[id].color));
  private labels = new Map<RegionId, { el: HTMLDivElement; pct: HTMLSpanElement; count: HTMLElement }>();
  private pulseT = 0;
  private reportT = 0;
  private resumeRotateAt = 0;
  private focusTarget: THREE.Vector3 | null = null;
  private focusId: RegionId | null = null;          // the region the user focused (its label stays visible)
  linkStats = { drawn: 0, total: 0 };                 // wiki links drawn vs in the graph (big wikis are sampled)

  constructor(private container: HTMLElement, private labelLayer: HTMLElement, private opts: SceneOptions = {}) {
    const low = !!opts.lowPower;
    this.renderer = new THREE.WebGLRenderer({ antialias: !low, alpha: true, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, low ? 1 : 2));
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    container.appendChild(this.renderer.domElement);

    this.camera = new THREE.PerspectiveCamera(50, 1, 0.01, 100);
    this.camera.position.set(2.4, 0.9, 2.6);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.controls, { enableDamping: true, dampingFactor: 0.06, rotateSpeed: 0.5, autoRotate: true, autoRotateSpeed: 0.35, minDistance: 1.6, maxDistance: 7, enablePan: false });
    this.controls.target.set(0, 0.05, -0.05);

    this.buildNeurons(low ? 2600 : 7200);
    this.buildGlows();
    this.buildPathways();
    this.buildSignals(low ? 140 : 320);
    this.buildLabels();

    if (!low) {
      this.composer = new EffectComposer(this.renderer);
      this.composer.addPass(new RenderPass(this.scene, this.camera));
      this.composer.addPass(new UnrealBloomPass(new THREE.Vector2(256, 256), 0.85, 0.55, 0.12));
    }

    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(container);
    this.resize();
    this.renderer.domElement.addEventListener("click", this.onClick);
    this.renderer.domElement.addEventListener("pointermove", this.onMove);
    this.renderer.domElement.addEventListener("pointerdown", (e) => {
      this.downAt = [e.clientX, e.clientY];
      this.resumeRotateAt = performance.now() + 8000;
    });
    this.tip = document.createElement("div");
    this.tip.className = "neuron-tip";
    this.labelLayer.appendChild(this.tip);
    this.loop();
  }

  // ---------------------------------------------------------------- construction
  private buildNeurons(total: number) {
    const pos: number[] = [];
    const region: number[] = [];
    const nC = Math.round(total * 0.8), nCb = Math.round(total * 0.14), nBs = total - nC - nCb;
    const v = new THREE.Vector3();

    for (let i = 0; i < nC; i++) {
      const side = i % 2 ? 1 : -1;
      const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2;
      const s = Math.sqrt(1 - u * u);
      const dir = new THREE.Vector3(s * Math.cos(th), u, s * Math.sin(th));
      const cortex = Math.random() < 0.78;
      let r = cortex ? 0.86 + Math.random() * 0.14 : Math.cbrt(Math.random()) * 0.85;
      // gyri & sulci: folds on the cortical surface
      if (cortex) r *= 1 + 0.05 * Math.sin(11 * th + 3 * u) * Math.sin(9 * u + 2 * th) + 0.025 * Math.sin(23 * th * u);
      v.set(dir.x * 0.47 * r, dir.y * 0.6 * r, dir.z * 1.02 * r);
      v.x += side * 0.47;
      v.y += 0.22;
      if (v.y < -0.3) v.y = -0.3 + (v.y + 0.3) * 0.45; // flatter underside
      // temporal lobe: lower sides bulge outward and forward
      if (v.y < 0.05 && Math.abs(v.x) > 0.55) { v.x *= 1.06; v.z += 0.05; }
      if (side * v.x < 0.035) v.x = side * (0.035 + Math.random() * 0.02); // longitudinal fissure
      pos.push(v.x, v.y, v.z);
      region.push(IDX[this.nearestCerebral(v, cortex ? r : 0.5)]);
    }
    for (let i = 0; i < nCb; i++) {
      const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, s = Math.sqrt(1 - u * u);
      const r = 0.75 + Math.random() * 0.25;
      const y = u * 0.24 * r;
      const fol = 1 + 0.06 * Math.sin(y * 70); // folia
      pos.push(s * Math.cos(th) * 0.56 * r * fol, -0.5 + y, -0.78 + s * Math.sin(th) * 0.3 * r * fol);
      region.push(IDX.cerebellum);
    }
    for (let i = 0; i < nBs; i++) {
      const t = Math.random(), a = Math.random() * Math.PI * 2, rad = (0.13 - t * 0.05) * Math.sqrt(Math.random());
      pos.push(Math.cos(a) * rad, -0.3 - t * 0.78, -0.22 - t * 0.16 + Math.sin(a) * rad);
      region.push(IDX.brainstem);
    }

    const n = region.length;
    this.nRegion = Uint8Array.from(region);
    this.nReal = new Uint8Array(n);
    region.forEach((r, i) => this.byRegion[r].push(i));
    for (const list of this.byRegion) {                  // shuffle so lit neurons spread across the whole region
      for (let i = list.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [list[i], list[j]] = [list[j], list[i]];
      }
    }
    this.nBase = new Float32Array(n).map(() => 0.55 + Math.random() * 0.45);
    this.nSpark = new Float32Array(n);
    this.nSize = new Float32Array(n).map(() => 1.2 + Math.random() * 1.4);
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute("size", new THREE.BufferAttribute(this.nSize.slice(), 1));
    this.neurons = new THREE.Points(g, glowMaterial(30));
    this.scene.add(this.neurons);
  }

  private nearestCerebral(p: THREE.Vector3, depth: number): RegionId {
    let best: RegionId = "prefrontal", bestD = Infinity;
    for (const id of CEREBRAL) {
      if (DEEP.has(id) && depth > 0.84) continue; // cortex points can't belong to deep nuclei
      const c = anchor(id, p.x >= 0 ? 1 : -1);
      const midline = !REGION[id].mirrored && Math.abs(REGION[id].center[0]) < 0.01;
      const dx = (p.x - c.x) * (midline ? 0.45 : 1), dy = p.y - c.y, dz = p.z - c.z;
      const d = dx * dx + dy * dy + dz * dz * 0.85 - (DEEP.has(id) ? 0.02 : 0);
      if (d < bestD) { bestD = d; best = id; }
    }
    return best;
  }

  private buildGlows() {
    const pos: number[] = [];
    for (const r of REGIONS) {
      const sides = r.mirrored ? [1, -1] : [1];
      for (const s of sides) {
        const a = anchor(r.id, s);
        pos.push(a.x, a.y, a.z);
        this.glowRegions.push(r.id);
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(pos.length), 3));
    g.setAttribute("size", new THREE.BufferAttribute(new Float32Array(pos.length / 3), 1));
    this.glows = new THREE.Points(g, glowMaterial(30));
    this.scene.add(this.glows);
  }

  private curve(a: THREE.Vector3, b: THREE.Vector3, jitter = 0): THREE.Vector3 {
    const m = a.clone().add(b).multiplyScalar(0.5);
    m.y += 0.18 + a.distanceTo(b) * 0.12;
    m.x *= 0.7;
    if (jitter) m.add(new THREE.Vector3((Math.random() - 0.5) * jitter, (Math.random() - 0.5) * jitter, (Math.random() - 0.5) * jitter));
    return m;
  }

  private buildPathways() {
    const pts: THREE.Vector3[] = [];
    for (const [f, t] of PATHWAYS) {
      for (const s of REGION[f].mirrored || REGION[t].mirrored ? [1, -1] : [1]) {
        const a = anchor(f, s), b = anchor(t, s);
        const c = new THREE.QuadraticBezierCurve3(a, this.curve(a, b), b).getPoints(24);
        for (let i = 0; i < c.length - 1; i++) pts.push(c[i], c[i + 1]);
      }
    }
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    const m = new THREE.LineBasicMaterial({ color: 0x3b5bdb, transparent: true, opacity: 0.11, blending: THREE.AdditiveBlending, depthWrite: false });
    this.scene.add(new THREE.LineSegments(g, m));
  }

  private buildSignals(n: number) {
    for (let i = 0; i < n; i++) this.signals.push({ active: false, a: new THREE.Vector3(), b: new THREE.Vector3(), m: new THREE.Vector3(), t: 0, speed: 1, color: new THREE.Color() });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3).fill(-50), 3));
    g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute("size", new THREE.BufferAttribute(new Float32Array(n).fill(5.5), 1));
    this.sigPoints = new THREE.Points(g, glowMaterial(30));
    this.scene.add(this.sigPoints);
  }

  private buildLabels() {
    for (const r of REGIONS) {
      const el = document.createElement("div");
      el.className = "region-label";
      el.style.setProperty("--c", r.color);
      el.innerHTML = `<b>${r.role}</b><small></small>`;
      const pct = document.createElement("span");
      pct.textContent = "0%";
      el.querySelector("b")!.appendChild(pct);
      const count = el.querySelector("small") as HTMLElement;
      el.addEventListener("click", () => this.opts.onRegionClick?.(r.id));
      this.labelLayer.appendChild(el);
      this.labels.set(r.id, { el, pct, count });
    }
  }

  // ---------------------------------------------------------------- public API
  apply(a: BrainAction) {
    if (a.kind === "fire") this.level[IDX[a.region]] = Math.min(1, this.level[IDX[a.region]] + a.amount);
    else if (a.kind === "signal") for (let i = 0; i < (a.count ?? 3); i++) this.spawn(a.from, a.to, a.color, i * 0.06);
    else if (a.kind === "tokens") {
      // Context IN flows thalamus → brainstem (the model); generation OUT flows brainstem → the region that asked.
      const n = (t: number) => (t > 0 ? Math.max(1, Math.min(40, Math.round(Math.sqrt(t) / 3))) : 0);
      for (let i = 0; i < n(a.tokensIn); i++) this.spawn("thalamus", "brainstem", TOKEN_IN_COLOR, i * 0.04);
      for (let i = 0; i < n(a.tokensOut); i++) this.spawn("brainstem", a.region, TOKEN_OUT_COLOR, 0.5 + i * 0.04);
    } else if (a.kind === "pulse") { this.pulseT = 1; for (let i = 0; i < IDS.length; i++) this.level[i] = Math.min(1, this.level[i] + 0.45); }
    else if (a.kind === "alert") this.alert[IDX[a.region]] = 1;
  }

  /** Real item counts per region. One lit neuron = one item (or N items once a region is full); the rest is anatomy. */
  setCounts(c: Partial<Record<RegionId, number>>) {
    for (const [id, v] of Object.entries(c)) {
      const i = IDX[id as RegionId];
      this.counts[i] = v ?? 0;
      const idx = this.byRegion[i];
      const lit = Math.min(idx.length, Math.round(v ?? 0));
      this.litCount[i] = lit;
      idx.forEach((n, k) => (this.nReal[n] = k < lit ? 1 : 0));
    }
    this.buildLinks();
  }

  /** Wiki links between Knowledge items (indices in the Knowledge region's item order; wiki pages come first). */
  setLinks(pairs: [number, number][]) {
    this.links = pairs;
    this.buildLinks();
  }

  /** Highlight a neuron by (region, n), e.g. the item open in the reader. null clears it. */
  highlight(region: RegionId | null, n = -1) {
    this.selectedNeuron = region && n >= 0 && n < this.litCount[IDX[region]] ? this.byRegion[IDX[region]][n] : -1;
    this.buildLinks();                                    // a clicked Knowledge dot shows its own links
  }

  /** Highlight the neuron that stands for item `item` of `region` (e.g. a wiki page opened from the Wiki screen). */
  highlightItem(region: RegionId, item: number) {
    this.selectedNeuron = item >= 0 ? this.neuronForItem(region, item) : -1;
    this.buildLinks();
  }

  private neuronForItem(region: RegionId, item: number): number {
    const i = IDX[region], lit = this.litCount[i], total = this.counts[i];
    if (!lit || item >= total) return -1;
    const rank = total <= lit ? item : Math.min(lit - 1, Math.floor((item * lit) / total));
    return this.byRegion[i][rank];
  }

  private buildLinks() {
    if (this.linkLines) {
      this.scene.remove(this.linkLines);
      this.linkLines.geometry.dispose();
      (this.linkLines.material as THREE.Material).dispose();
      this.linkLines = undefined;
    }
    this.linkStats = { drawn: 0, total: this.links.length };
    // Links show only when asked for: a clicked Knowledge dot shows its own links; focusing the Knowledge region shows
    // an overview. Otherwise none, so the brain stays calm.
    const sel = this.selectedNeuron >= 0 && this.nRegion[this.selectedNeuron] === IDX.temporal ? this.selectedNeuron : -1;
    const overview = sel < 0 && this.focusId === "temporal";
    if (!this.links.length || (sel < 0 && !overview)) return;
    const pos = this.neurons.geometry.getAttribute("position") as THREE.BufferAttribute;
    const pts: number[] = [];
    // A big wiki has tens of thousands of links; drawn all at once with additive light they melt into one glow, so the
    // overview is an even sample of real links (every k-th), fainter as the sample grows.
    const stride = overview ? Math.max(1, Math.ceil(this.links.length / MAX_LINKS)) : 1;
    for (let e = 0; e < this.links.length && pts.length / 6 < MAX_LINKS; e += stride) {
      const [a, b] = this.links[e];
      const na = this.neuronForItem("temporal", a), nb = this.neuronForItem("temporal", b);
      if (na < 0 || nb < 0 || na === nb) continue;
      if (sel >= 0 && na !== sel && nb !== sel) continue;
      pts.push(pos.getX(na), pos.getY(na), pos.getZ(na), pos.getX(nb), pos.getY(nb), pos.getZ(nb));
    }
    if (!pts.length) return;
    this.linkStats.drawn = pts.length / 6;
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    const opacity = 0.32 * Math.min(1, Math.max(0.15, 300 / this.linkStats.drawn));
    const m = new THREE.LineBasicMaterial({ color: REGION.temporal.color, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false });
    this.linkLines = new THREE.LineSegments(g, m);
    this.scene.add(this.linkLines);
  }

  focus(id: RegionId | null) {
    this.focusTarget = id ? anchor(id, 1) : new THREE.Vector3(0, 0.05, -0.05);
    const changed = this.focusId !== id;
    this.focusId = id;
    if (changed) this.buildLinks();                       // focusing Knowledge shows the link overview
    this.resumeRotateAt = performance.now() + (id ? 9000 : 0);
  }

  dispose() {
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
    this.renderer.domElement.removeEventListener("click", this.onClick);
    this.renderer.domElement.removeEventListener("pointermove", this.onMove);
    this.tip?.remove();
    this.controls.dispose();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose?.();
      (m.material as THREE.Material | undefined)?.dispose?.();
    });
    this.composer?.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
    this.labels.forEach(({ el }) => el.remove());
  }

  // ---------------------------------------------------------------- internals
  private spawn(from: RegionId, to: RegionId, color?: string, delay = 0) {
    const sig = this.signals.find((s) => !s.active);
    if (!sig) return;
    const side = Math.random() < 0.5 ? 1 : -1;
    sig.active = true;
    sig.a.copy(anchor(from, side));
    sig.b.copy(anchor(to, side));
    sig.m.copy(this.curve(sig.a, sig.b, 0.25));
    sig.t = -delay;
    sig.speed = 0.7 + Math.random() * 0.7;
    sig.color.set(color || REGION[to].color).multiplyScalar(1.6);
  }

  /** The lit neuron under the pointer (screen distance <= 9px), as region + rank among that region's lit neurons. */
  private pick(clientX: number, clientY: number): { region: RegionId; n: number; of: number; idx: number } | null {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const mx = clientX - rect.left, my = clientY - rect.top;
    const pos = this.neurons.geometry.getAttribute("position") as THREE.BufferAttribute;
    const v = new THREE.Vector3();
    let best: { region: RegionId; n: number; of: number; idx: number } | null = null, bestD = 9, bestZ = Infinity;
    for (let r = 0; r < IDS.length; r++) {
      const lit = this.litCount[r], list = this.byRegion[r];
      for (let k = 0; k < lit; k++) {
        const i = list[k];
        v.set(pos.getX(i), pos.getY(i), pos.getZ(i)).project(this.camera);
        if (v.z > 1) continue;
        const d = Math.hypot(((v.x + 1) / 2) * rect.width - mx, ((1 - v.y) / 2) * rect.height - my);
        // nearest on screen; among near-ties, the one closest to the camera
        if (d < bestD - 1.5 || (d < bestD + 1.5 && v.z < bestZ)) { bestD = Math.min(bestD, d); bestZ = v.z; best = { region: IDS[r], n: k, of: lit, idx: i }; }
      }
    }
    return best;
  }

  private onMove = (e: PointerEvent) => {
    const now = performance.now();
    if (e.buttons || now - this.hoverT < 70) return;
    this.hoverT = now;
    const hit = this.pick(e.clientX, e.clientY);
    this.hoverNeuron = hit ? hit.idx : -1;
    this.renderer.domElement.style.cursor = hit ? "pointer" : "";
    if (hit) {
      const rect = this.renderer.domElement.getBoundingClientRect();
      const total = this.counts[IDX[hit.region]];
      const item = total <= hit.of ? hit.n : Math.floor((hit.n * total) / hit.of);
      this.tip.textContent = `${REGION[hit.region].role} · ${item + 1} of ${Math.round(total).toLocaleString()} ${UNITS[hit.region]} — click to open`;
      this.tip.style.transform = `translate(${e.clientX - rect.left + 14}px, ${e.clientY - rect.top + 10}px)`;
      this.tip.style.setProperty("--c", REGION[hit.region].color);
      this.tip.classList.add("on");
    } else this.tip.classList.remove("on");
  };

  private onClick = (e: MouseEvent) => {
    if (Math.hypot(e.clientX - this.downAt[0], e.clientY - this.downAt[1]) > 5) return; // that was a drag (rotate)
    const hit = this.pick(e.clientX, e.clientY);
    if (hit) {
      this.selectedNeuron = hit.idx;
      this.resumeRotateAt = performance.now() + 15000;
      this.opts.onNeuronClick?.(hit.region, hit.n, hit.of);
      return;
    }
    const rect = this.renderer.domElement.getBoundingClientRect();
    let best: RegionId | null = null, bestD = 70;
    for (const r of REGIONS) {
      const p = anchor(r.id, 1).project(this.camera);
      const x = ((p.x + 1) / 2) * rect.width, y = ((1 - p.y) / 2) * rect.height;
      const d = Math.hypot(x - (e.clientX - rect.left), y - (e.clientY - rect.top));
      if (d < bestD) { bestD = d; best = r.id; }
    }
    if (best) this.opts.onRegionClick?.(best);
  };

  private resize() {
    const w = this.container.clientWidth || 1, h = this.container.clientHeight || 1;
    this.camera.aspect = w / h;
    // keep the whole brain in frame on narrow (phone) screens
    this.camera.fov = w / h < 0.8 ? 72 : 50;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h, false);
    this.composer?.setSize(w, h);
    const scale = h * this.renderer.getPixelRatio() * 0.012;
    for (const p of [this.neurons, this.glows, this.sigPoints]) (p.material as THREE.ShaderMaterial).uniforms.uScale.value = scale;
  }

  private loop = () => {
    this.raf = requestAnimationFrame(this.loop);
    const dt = Math.min(this.clock.getDelta(), 0.05);
    const now = performance.now();
    const time = now / 1000;

    // activity only comes from real events; with nothing happening the brain rests (no fake idle motion)
    for (let i = 0; i < IDS.length; i++) {
      this.level[i] *= Math.exp(-dt / 1.4);
      this.alert[i] *= Math.exp(-dt / 2.2);
    }
    this.pulseT *= Math.exp(-dt / 0.6);

    this.updateNeurons(dt);
    this.updateGlows(time);
    this.updateSignals(dt);

    if (this.focusTarget) {
      this.controls.target.lerp(this.focusTarget, 0.06);
      if (this.controls.target.distanceTo(this.focusTarget) < 0.01) this.focusTarget = null;
    }
    this.controls.autoRotate = now > this.resumeRotateAt;
    this.controls.update();
    this.composer ? this.composer.render() : this.renderer.render(this.scene, this.camera);
    this.updateLabels(now);
  };

  private updateNeurons(dt: number) {
    const col = this.neurons.geometry.getAttribute("color") as THREE.BufferAttribute;
    const size = this.neurons.geometry.getAttribute("size") as THREE.BufferAttribute;
    const c = col.array as Float32Array, s = size.array as Float32Array;
    const decay = Math.exp(-dt / 0.25);
    for (let i = 0; i < this.nRegion.length; i++) {
      const r = this.nRegion[i];
      const L = this.level[r];
      let sp = this.nSpark[i] * decay;
      const real = this.nReal[i];
      if (real && Math.random() < L * L * 0.06) sp = 1; // only real items fire — firing = that region is being used
      this.nSpark[i] = sp;
      const b = real
        ? this.nBase[i] * (0.42 + 0.55 * L + 0.4 * this.pulseT) + sp * 1.35 + this.alert[r] * 0.5
        : 0.05 + 0.2 * L + this.alert[r] * 0.15; // anatomy scaffold: dim structure, shows which region is working
      const k = this.colors[r];
      const sel = i === this.selectedNeuron ? 1 : 0, hov = i === this.hoverNeuron ? 1 : 0;
      const bb = b + sel * 1.6 + hov * 0.9;
      c[i * 3] = k.r * bb + sel * 0.6; c[i * 3 + 1] = k.g * bb + sel * 0.6; c[i * 3 + 2] = k.b * bb + sel * 0.6;
      s[i] = this.nSize[i] * (1 + sp * 1.3) * (1 + sel * 2.2 + hov * 1.1);
    }
    col.needsUpdate = true;
    size.needsUpdate = true;
  }

  private updateGlows(time: number) {
    const col = this.glows.geometry.getAttribute("color") as THREE.BufferAttribute;
    const size = this.glows.geometry.getAttribute("size") as THREE.BufferAttribute;
    this.glowRegions.forEach((id, j) => {
      const i = IDX[id], L = this.level[i], a = this.alert[i];
      const blink = a > 0.05 ? 0.5 + 0.5 * Math.sin(time * 12) : 0;
      const b = (this.counts[i] > 0 ? 0.12 : 0.04) + L * 0.7 + a * blink; // empty regions barely glow
      const k = a > 0.05 ? new THREE.Color("#fbbf24") : this.colors[i];
      (col.array as Float32Array).set([k.r * b, k.g * b, k.b * b], j * 3);
      (size.array as Float32Array)[j] = 26 + L * 46 + a * 30;
    });
    col.needsUpdate = true;
    size.needsUpdate = true;
  }

  private updateSignals(dt: number) {
    const pos = this.sigPoints.geometry.getAttribute("position") as THREE.BufferAttribute;
    const col = this.sigPoints.geometry.getAttribute("color") as THREE.BufferAttribute;
    const p = pos.array as Float32Array, c = col.array as Float32Array;
    this.signals.forEach((s, i) => {
      if (!s.active) { p[i * 3 + 1] = -50; return; }
      s.t += dt * s.speed;
      if (s.t >= 1) {
        s.active = false;
        p[i * 3 + 1] = -50;
        return;
      }
      if (s.t < 0) { p[i * 3 + 1] = -50; return; }
      const t = s.t, u = 1 - t;
      p[i * 3] = u * u * s.a.x + 2 * u * t * s.m.x + t * t * s.b.x;
      p[i * 3 + 1] = u * u * s.a.y + 2 * u * t * s.m.y + t * t * s.b.y;
      p[i * 3 + 2] = u * u * s.a.z + 2 * u * t * s.m.z + t * t * s.b.z;
      const fade = Math.sin(Math.PI * t);
      c[i * 3] = s.color.r * fade; c[i * 3 + 1] = s.color.g * fade; c[i * 3 + 2] = s.color.b * fade;
    });
    pos.needsUpdate = true;
    col.needsUpdate = true;
  }

  private updateLabels(now: number) {
    const w = this.renderer.domElement.clientWidth, h = this.renderer.domElement.clientHeight;
    const report = now - this.reportT > 200;
    const levels: Partial<Record<RegionId, number>> = {};
    const hoverRegion = this.hoverNeuron >= 0 ? IDS[this.nRegion[this.hoverNeuron]] : null;
    for (const r of REGIONS) {
      const l = this.labels.get(r.id)!;
      const p = anchor(r.id, 1).project(this.camera);
      // A label shows only while its region is doing something (firing, needs you) or is hovered / focused. All twelve
      // at once pile up in the middle and repeat the region list beside the brain.
      const ri = IDX[r.id];
      const active = this.level[ri] > 0.05 || this.alert[ri] > 0.1 || r.id === this.focusId || r.id === hoverRegion;
      const visible = p.z < 1 && active;
      l.el.style.opacity = visible ? "1" : "0";
      l.el.style.pointerEvents = visible ? "" : "none";
      l.el.style.transform = `translate(${((p.x + 1) / 2) * w}px, ${((1 - p.y) / 2) * h}px) translate(-50%, -130%)`;
      const L = this.level[IDX[r.id]];
      l.el.classList.toggle("hot", L > 0.3);
      l.el.classList.toggle("alert", this.alert[IDX[r.id]] > 0.1);
      if (report) {
        const c = this.counts[IDX[r.id]];
        l.pct.textContent = ` ${(L * 100).toFixed(0)}%`;
        const ls = this.linkStats;
        l.el.title = `${c.toLocaleString()} ${UNITS[r.id]} · firing ${(L * 100).toFixed(0)}%` +
          (r.id === "temporal" && ls.total ? ` · ${ls.drawn ? `showing ${ls.drawn.toLocaleString()} of` : "click to see"} ${ls.total.toLocaleString()} wiki links` : "");
        l.count.textContent = `${c.toLocaleString()} ${UNITS[r.id]}`;
        levels[r.id] = L;
      }
    }
    if (report) {
      this.reportT = now;
      this.opts.onFiring?.(levels);
    }
  }
}
