// The cloud realtime voice (M48, voice/live.py): the mic streams to KBOS, KBOS relays it to Gemini Live and sends back
// only the speech it allows. This file is just audio plumbing: what gets said, and whether, is decided on the server.
import { url } from "./api";
import { useSettings } from "../store/settings";

const RATE_IN = 16000;
const RATE_OUT = 24000;

export type LiveEvent =
  | { type: "ready"; model: string; seconds: number }
  | { type: "heard"; text: string }
  | { type: "turn"; transcript: string; op: string; reply: string; task: any; live: any[]; ready: any[] }
  | { type: "stop"; why: string }
  | { type: "spoken"; task: { id: string; version: number } | null }
  | { type: "refused" | "closing" | "error"; reason?: string; message?: string };

export class LiveVoice {
  private ws: WebSocket | null = null;
  private mic: { ctx: AudioContext; stream: MediaStream; node: ScriptProcessorNode } | null = null;
  private out: AudioContext | null = null;
  private playAt = 0;
  private sources: AudioBufferSourceNode[] = [];
  private receipt: { id: string; version: number } | null = null;

  constructor(private onEvent: (e: LiveEvent) => void, private onReceipt: (task: { id: string; version: number }) => void) {}

  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
    const u = url("/api/voice/live");
    const ws = new WebSocket((u.startsWith("http") ? u : location.origin + u).replace(/^http/, "ws"));
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    this.out = new AudioContext({ sampleRate: RATE_OUT });
    ws.onopen = () => ws.send(JSON.stringify({ type: "hello", token: useSettings.getState().apiToken || "" }));
    ws.onmessage = (m) => (typeof m.data === "string" ? this.event(JSON.parse(m.data)) : this.play(m.data as ArrayBuffer));
    ws.onclose = () => this.stop(false);
    const ctx = new AudioContext({ sampleRate: RATE_IN });
    const node = ctx.createScriptProcessor(2048, 1, 1);
    node.onaudioprocess = (e) => {
      if (ws.readyState !== WebSocket.OPEN) return;
      const f = e.inputBuffer.getChannelData(0);
      const pcm = new Int16Array(f.length);
      for (let i = 0; i < f.length; i++) pcm[i] = Math.max(-1, Math.min(1, f[i])) * 0x7fff;
      ws.send(pcm.buffer);
    };
    ctx.createMediaStreamSource(stream).connect(node);
    node.connect(ctx.destination);
    this.mic = { ctx, stream, node };
  }

  private event(e: LiveEvent) {
    if (e.type === "stop") this.hush();
    if (e.type === "spoken" && e.task) { this.receipt = e.task; this.drained(); }
    this.onEvent(e);
  }

  private play(buf: ArrayBuffer) {
    if (!this.out) return;
    const pcm = new Int16Array(buf);
    const b = this.out.createBuffer(1, pcm.length, RATE_OUT);
    const ch = b.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 0x8000;
    const src = this.out.createBufferSource();
    src.buffer = b;
    src.connect(this.out.destination);
    this.playAt = Math.max(this.playAt, this.out.currentTime);
    src.start(this.playAt);
    this.playAt += b.duration;
    src.onended = () => { this.sources = this.sources.filter((s) => s !== src); this.drained(); };
    this.sources.push(src);
  }

  /** The playback receipt goes out only once every chunk of that reply has actually played. */
  private drained() {
    if (this.receipt && this.sources.length === 0) { this.onReceipt(this.receipt); this.receipt = null; }
  }

  get speaking() { return this.sources.length > 0; }

  /** Stop speaking here (the server already dropped the rest). Never cancels work. */
  hush() {
    this.sources.forEach((s) => { s.onended = null; try { s.stop(); } catch { /* already ended */ } });
    this.sources = [];
    this.receipt = null;
    this.playAt = 0;
  }

  /** The stop button: speech only. */
  stopTalking() { this.hush(); this.send({ type: "stop" }); }

  playResult(task_id: string, version: number) { this.send({ type: "play", task_id, version }); }

  private send(m: object) { if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(m)); }

  stop(close = true) {
    this.hush();
    if (this.mic) { this.mic.node.disconnect(); this.mic.stream.getTracks().forEach((t) => t.stop()); this.mic.ctx.close(); }
    this.mic = null;
    this.out?.close();
    this.out = null;
    if (close) this.ws?.close();
    this.ws = null;
  }
}
