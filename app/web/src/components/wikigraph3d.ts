// WikiGraph3D — the wiki's link graph as a 3D map you can turn, zoom and walk (three.js, lazy-loaded).
// Imperative on purpose, like the brain: one canvas, one RAF loop. React gives it a subgraph (setGraph) and gets
// hover / click back. Positions come from a small force layout: linked pages pull together, all pages push apart.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

export interface GNode { slug: string; title: string; type: string; degree: number; role: "center" | "near" | "hub" }
export interface GEdge { a: string; b: string; kind: "out" | "in" | "both" | "near" | "hub" }
interface Opts { onHover?: (slug: string | null) => void; onClick?: (slug: string) => void }

export const TYPE_COLOR: Record<string, string> = {
  project: "#7dd3fc", entity: "#f0abfc", concept: "#fcd34d", source: "#94a3b8", answer: "#86efac", overview: "#fda4af",
};
const EDGE_COLOR: Record<GEdge["kind"], string> = { out: "#fcd34d", in: "#7dd3fc", both: "#86efac", near: "#64748b", hub: "#94a3b8" };

export class WikiGraph3D {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(50, 1, 0.5, 4000);
  private controls: OrbitControls;
  private nodesMesh?: THREE.InstancedMesh;
  private edgeLines?: THREE.LineSegments;
  private nodes: GNode[] = [];
  private edges: GEdge[] = [];
  private pos: THREE.Vector3[] = [];
  private radius: number[] = [];
  private index = new Map<string, number>();
  private hover = -1;
  private labels: HTMLDivElement[] = [];
  private labelled: number[] = [];
  private raf = 0;
  private ro: ResizeObserver;
  private down = { x: 0, y: 0 };
  private resumeRotateAt = 0;
  private ray = new THREE.Raycaster();
  private lastPick = 0;

  constructor(private host: HTMLElement, private labelLayer: HTMLElement, private opts: Opts = {}) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    host.appendChild(this.renderer.domElement);
    this.scene.fog = new THREE.Fog(0x05070d, 120, 520);             // farther pages fade: depth you can read
    this.scene.add(new THREE.HemisphereLight(0xdbeafe, 0x0b1020, 1.1));
    const key = new THREE.PointLight(0xffffff, 1.4, 0, 0);
    key.position.set(120, 160, 200);
    this.scene.add(key);
    this.camera.position.set(0, 40, 260);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.autoRotate = true;
    this.controls.autoRotateSpeed = 0.6;
    this.controls.addEventListener("start", () => { this.controls.autoRotate = false; this.resumeRotateAt = Infinity; });
    this.controls.addEventListener("end", () => { this.resumeRotateAt = performance.now() + 8000; });
    const el = this.renderer.domElement;
    el.addEventListener("pointerdown", this.onDown);
    el.addEventListener("pointerup", this.onUp);
    el.addEventListener("pointermove", this.onMove);
    el.addEventListener("pointerleave", this.onLeave);
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
    this.resize();
    this.loop();
  }

  /** Show this subgraph. The page in role "center" (if any) is pinned in the middle; the camera frames the result. */
  setGraph(nodes: GNode[], edges: GEdge[]) {
    this.nodes = nodes;
    this.index = new Map(nodes.map((n, i) => [n.slug, i]));
    this.edges = edges.filter((e) => this.index.has(e.a) && this.index.has(e.b));
    this.hover = -1;
    this.layout();
    this.buildNodes();
    this.buildEdges();
    this.buildLabels();
    this.frame();
  }

  // ------------------------------------------------------------------ layout (deterministic force simulation)
  private layout() {
    const n = this.nodes.length;
    const golden = Math.PI * (3 - Math.sqrt(5));
    this.pos = this.nodes.map((_, i) => {                       // even start on a sphere (Fibonacci), no randomness
      const y = n > 1 ? 1 - (i / (n - 1)) * 2 : 0, r = Math.sqrt(1 - y * y), t = golden * i;
      return new THREE.Vector3(Math.cos(t) * r, y, Math.sin(t) * r).multiplyScalar(40 + 12 * Math.cbrt(n));
    });
    this.radius = this.nodes.map((d) => (d.role === "center" ? 6 : 1.6 + Math.min(4.4, Math.sqrt(d.degree) * 0.45)));
    const center = this.nodes.findIndex((d) => d.role === "center");
    const pairs = this.edges.map((e) => [this.index.get(e.a)!, this.index.get(e.b)!] as const);
    const vel = this.pos.map(() => new THREE.Vector3());
    const tmp = new THREE.Vector3();
    const steps = n > 150 ? 220 : 300;
    for (let s = 0; s < steps; s++) {
      const cool = 1 - s / steps;
      for (let i = 0; i < n; i++) {                               // everything pushes apart
        for (let j = i + 1; j < n; j++) {
          tmp.subVectors(this.pos[i], this.pos[j]);
          const d2 = Math.max(tmp.lengthSq(), 1);
          tmp.multiplyScalar(900 / (d2 * Math.sqrt(d2)));
          vel[i].add(tmp); vel[j].sub(tmp);
        }
      }
      for (const [a, b] of pairs) {                               // links pull together, toward ~34 units
        tmp.subVectors(this.pos[b], this.pos[a]);
        const d = Math.max(tmp.length(), 0.01);
        tmp.multiplyScalar(((d - 34) / d) * 0.04);
        vel[a].add(tmp); vel[b].sub(tmp);
      }
      for (let i = 0; i < n; i++) {
        vel[i].addScaledVector(this.pos[i], -0.004);              // gentle pull to the middle keeps islands in view
        vel[i].clampLength(0, 6 * cool + 0.3);
        if (i === center) { this.pos[i].set(0, 0, 0); vel[i].set(0, 0, 0); continue; }
        this.pos[i].add(vel[i]);
        vel[i].multiplyScalar(0.6);
      }
    }
  }

  // ------------------------------------------------------------------ drawing
  private buildNodes() {
    if (this.nodesMesh) { this.scene.remove(this.nodesMesh); this.nodesMesh.geometry.dispose(); (this.nodesMesh.material as THREE.Material).dispose(); }
    if (!this.nodes.length) { this.nodesMesh = undefined; return; }
    const geo = new THREE.SphereGeometry(1, 18, 14);
    const mat = new THREE.MeshLambertMaterial({ emissive: 0x1e293b, emissiveIntensity: 0.6 });
    const mesh = new THREE.InstancedMesh(geo, mat, this.nodes.length);
    this.nodes.forEach((_, i) => mesh.setColorAt(i, this.nodeColor(i)));
    this.nodesMesh = mesh;
    this.placeNodes();
    this.scene.add(mesh);
  }

  private nodeColor(i: number) {
    const c = new THREE.Color(TYPE_COLOR[this.nodes[i].type] || "#cbd5e1");
    return this.nodes[i].role === "center" ? c.lerp(new THREE.Color("#ffffff"), 0.35) : c;
  }

  private placeNodes() {
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3();
    this.nodes.forEach((_, i) => {
      const r = this.radius[i] * (i === this.hover ? 1.6 : 1);
      this.nodesMesh!.setMatrixAt(i, m.compose(this.pos[i], q, s.set(r, r, r)));
    });
    this.nodesMesh!.instanceMatrix.needsUpdate = true;
  }

  private buildEdges() {
    if (this.edgeLines) { this.scene.remove(this.edgeLines); this.edgeLines.geometry.dispose(); (this.edgeLines.material as THREE.Material).dispose(); }
    const pts: number[] = [];
    for (const e of this.edges) {
      const a = this.pos[this.index.get(e.a)!], b = this.pos[this.index.get(e.b)!];
      pts.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(new Float32Array(this.edges.length * 6), 3));
    this.edgeLines = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.75 }));
    this.scene.add(this.edgeLines);
    this.colorEdges();
  }

  /** Links of the hovered page light up; with nothing hovered, links keep their kind's colour at a quieter level. */
  private colorEdges() {
    if (!this.edgeLines) return;
    const col = this.edgeLines.geometry.getAttribute("color") as THREE.BufferAttribute;
    const arr = col.array as Float32Array, c = new THREE.Color();
    const hv = this.hover >= 0 ? this.nodes[this.hover].slug : null;
    this.edges.forEach((e, k) => {
      const lit = hv !== null && (e.a === hv || e.b === hv);
      c.set(lit ? "#ffffff" : EDGE_COLOR[e.kind]).multiplyScalar(hv === null ? (e.kind === "near" || e.kind === "hub" ? 0.55 : 0.9) : lit ? 1 : 0.18);
      arr.set([c.r, c.g, c.b, c.r, c.g, c.b], k * 6);
    });
    col.needsUpdate = true;
  }

  private buildLabels() {
    this.labels.forEach((l) => l.remove());
    // name the pages that matter here: the centre, the most-connected ones (more when focused on one page)
    const order = this.nodes.map((_, i) => i).sort((a, b) =>
      (this.nodes[b].role === "center" ? 1e9 : this.nodes[b].degree) - (this.nodes[a].role === "center" ? 1e9 : this.nodes[a].degree));
    this.labelled = order.slice(0, this.nodes.some((d) => d.role === "center") ? 28 : 18);
    this.labels = this.labelled.map((i) => {
      const el = document.createElement("div");
      const d = this.nodes[i];
      el.textContent = d.title.length > 34 ? d.title.slice(0, 33) + "…" : d.title;
      Object.assign(el.style, {
        position: "absolute", left: "0", top: "0", pointerEvents: "none", whiteSpace: "nowrap", fontSize: d.role === "center" ? "14px" : "11.5px",
        fontWeight: d.role === "center" ? "700" : "500", color: "var(--text, #e2e8f0)", textShadow: "0 1px 4px #000, 0 0 2px #000",
        transition: "opacity .2s",
      } as CSSStyleDeclaration);
      this.labelLayer.appendChild(el);
      return el;
    });
  }

  /** Fit the camera to the graph and point it at the middle. */
  private frame() {
    let r = 30;
    for (const p of this.pos) r = Math.max(r, p.length());
    this.controls.target.set(0, 0, 0);
    const dir = this.camera.position.clone().normalize();
    if (dir.lengthSq() < 0.5) dir.set(0, 0.15, 1).normalize();
    this.camera.position.copy(dir.multiplyScalar(r * 2.1 + 40));
    this.controls.update();
  }

  // ------------------------------------------------------------------ interaction
  private pick(ev: PointerEvent): number {
    if (!this.nodesMesh) return -1;
    const rect = this.renderer.domElement.getBoundingClientRect();
    const v = new THREE.Vector2(((ev.clientX - rect.left) / rect.width) * 2 - 1, -((ev.clientY - rect.top) / rect.height) * 2 + 1);
    this.ray.setFromCamera(v, this.camera);
    const hit = this.ray.intersectObject(this.nodesMesh, false)[0];
    return hit?.instanceId ?? -1;
  }

  private onDown = (ev: PointerEvent) => { this.down = { x: ev.clientX, y: ev.clientY }; };
  private onUp = (ev: PointerEvent) => {
    if (Math.hypot(ev.clientX - this.down.x, ev.clientY - this.down.y) > 5) return;   // a drag turned the map, not a click
    const i = this.pick(ev);
    if (i >= 0) this.opts.onClick?.(this.nodes[i].slug);
  };
  private onMove = (ev: PointerEvent) => {
    const now = performance.now();
    if (now - this.lastPick < 40) return;
    this.lastPick = now;
    const i = this.pick(ev);
    if (i === this.hover) return;
    this.hover = i;
    this.renderer.domElement.style.cursor = i >= 0 ? "pointer" : "grab";
    this.placeNodes();
    this.colorEdges();
    this.opts.onHover?.(i >= 0 ? this.nodes[i].slug : null);
  };
  private onLeave = () => {
    if (this.hover < 0) return;
    this.hover = -1;
    this.placeNodes();
    this.colorEdges();
    this.opts.onHover?.(null);
  };

  // ------------------------------------------------------------------ loop
  private resize() {
    const w = this.host.clientWidth || 600, h = this.host.clientHeight || 420;
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = "100%";
    this.renderer.domElement.style.height = "100%";
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  private loop = () => {
    this.raf = requestAnimationFrame(this.loop);
    if (!this.controls.autoRotate && performance.now() > this.resumeRotateAt) this.controls.autoRotate = true;
    this.controls.update();
    const fog = this.scene.fog as THREE.Fog, d = this.camera.position.distanceTo(this.controls.target);
    fog.near = d * 0.75; fog.far = d * 2.2;                     // depth cue that follows the zoom: the far side dims
    this.renderer.render(this.scene, this.camera);
    this.placeLabels();
  };

  private placeLabels() {
    const w = this.host.clientWidth, h = this.host.clientHeight, v = new THREE.Vector3();
    const camDist = this.camera.position.distanceTo(this.controls.target);
    this.labelled.forEach((i, k) => {
      const el = this.labels[k];
      v.copy(this.pos[i]).project(this.camera);
      const behind = v.z > 1;
      const depth = this.camera.position.distanceTo(this.pos[i]);
      const fade = Math.max(0.25, Math.min(1, 1.35 - (depth - camDist * 0.6) / (camDist * 1.2)));
      el.style.opacity = behind ? "0" : i === this.hover || this.nodes[i].role === "center" ? "1" : fade.toFixed(2);
      el.style.transform = `translate(${((v.x + 1) / 2) * w + this.radius[i] + 6}px, ${((1 - v.y) / 2) * h - 8}px)`;
    });
  }

  dispose() {
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
    const el = this.renderer.domElement;
    el.removeEventListener("pointerdown", this.onDown);
    el.removeEventListener("pointerup", this.onUp);
    el.removeEventListener("pointermove", this.onMove);
    el.removeEventListener("pointerleave", this.onLeave);
    this.labels.forEach((l) => l.remove());
    this.controls.dispose();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose?.();
      (m.material as THREE.Material | undefined)?.dispose?.();
    });
    this.renderer.dispose();
    el.remove();
  }
}
