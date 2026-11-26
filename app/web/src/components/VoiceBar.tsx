import { useEffect, useRef, useState } from "react";
import { Loader2, Mic, MicOff, Play, Radio, Square, Volume2, X } from "lucide-react";
import { api } from "../lib/api";
import { onActivity } from "../brain/feed";
import { LiveVoice, type LiveEvent } from "../lib/liveVoice";
import { toast } from "./ui";

type LedgerTask = { id: string; version: number; objective: string; status: string; kind: string; result: string };
type Turn = { transcript: string; op: string; reply: string; speak: string; audio: string | null; task: LedgerTask | null;
  live: LedgerTask[]; ready: LedgerTask[] };
type VoiceState = { on: boolean; engine: string; speech: { stt: boolean; tts: boolean; install: string }; live: LedgerTask[]; ready: LedgerTask[];
  listening?: boolean; realtime?: { ready: boolean; why: string | null; model: string } };

const LOUD = 0.045;        // mic level that counts as speaking (hands-free)
const QUIET_MS = 1200;     // this much silence ends a turn

/** Talk to KBOS (M48). Tap the mic to speak (tap again to send), or turn on hands-free: it starts when you talk and
 *  sends when you pause; talking over it stops its voice (barge-in). "Stop talking" only stops speech; "Cancel" on a
 *  task stops the work. Everything it heard and is doing stays on screen. With the cloud voice on ([voice] engine =
 *  "gemini_live"), **Live** streams to Gemini Live through KBOS: it hears you mid-sentence and you can talk over it. */
export function VoiceBar() {
  const [st, setSt] = useState<VoiceState | null>(null);
  const [rec, setRec] = useState(false);
  const [busy, setBusy] = useState(false);
  const [handsFree, setHandsFree] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [last, setLast] = useState<Turn | null>(null);
  const media = useRef<{ stream: MediaStream; rec: MediaRecorder; chunks: Blob[] } | null>(null);
  const audioEl = useRef<HTMLAudioElement | null>(null);
  const vad = useRef<{ ctx: AudioContext; stream: MediaStream; raf: number } | null>(null);
  const liveRef = useRef<LiveVoice | null>(null);
  const [liveOn, setLiveOn] = useState(false);
  const [heard, setHeard] = useState("");

  const load = () => api<VoiceState>("/api/voice").then(setSt).catch(() => {});   // quiet on purpose: the voice bar is an extra; it keeps its last state if this can't be read
  useEffect(() => {
    load();
    return onActivity((e) => {
      if (e.type === "voice" && e.data?.op === "stop") stopSpeaking(false);
      if (["voice", "done", "board"].includes(e.type)) load();
    });
  }, []); // eslint-disable-line
  useEffect(() => () => { endHandsFree(); stopSpeaking(false); liveRef.current?.stop(); }, []); // eslint-disable-line

  function onLive(e: LiveEvent) {
    if (e.type === "heard") setHeard(e.text);
    else if (e.type === "turn") {
      setHeard("");
      setLast({ transcript: e.transcript, op: e.op, reply: e.reply, speak: "", audio: null, task: e.task, live: e.live, ready: e.ready });
      setSt((s) => (s ? { ...s, live: e.live, ready: e.ready } : s));
    } else if (e.type === "spoken") setSpeaking(false);
    else if (e.type === "stop") setSpeaking(false);
    else if (e.type === "refused" || e.type === "closing" || e.type === "error") {
      toast(e.reason || e.message || "the live voice stopped", e.type === "closing" ? undefined : "bad");
      if (e.type !== "error") endLive();
    }
  }
  async function startLive() {
    endHandsFree();
    const lv = new LiveVoice(onLive, (task) => api("/api/voice/played", { body: { task_id: task.id, version: task.version } }).then(load).catch(() => {}));   // quiet on purpose: a best-effort 'played' receipt; nothing for the owner to act on
    try { await lv.start(); liveRef.current = lv; setLiveOn(true); }
    catch { lv.stop(); toast("Microphone access was denied", "bad"); }
  }
  function endLive() { liveRef.current?.stop(); liveRef.current = null; setLiveOn(false); setHeard(""); }

  function stopSpeaking(tell = true) {
    liveRef.current?.stopTalking();
    audioEl.current?.pause();
    audioEl.current = null;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setSpeaking(false);
    if (tell) api("/api/voice/stop", { method: "POST" }).catch(() => {});   // quiet on purpose: best-effort; playback has already stopped in this browser
  }

  function say(text: string, audio: string | null, receipt?: { task_id: string; version: number }) {
    stopSpeaking(false);
    if (!text) return;
    const done = () => { setSpeaking(false); if (receipt) api("/api/voice/played", { body: receipt }).then(load).catch(() => {}); };   // quiet on purpose: a best-effort 'played' receipt; nothing for the owner to act on
    setSpeaking(true);
    if (audio) {
      const el = new Audio(`data:audio/wav;base64,${audio}`);
      audioEl.current = el;
      el.onended = done;
      el.play().catch(() => setSpeaking(false));
    } else if ("speechSynthesis" in window) {
      const u = new SpeechSynthesisUtterance(text);
      u.onend = done;
      window.speechSynthesis.speak(u);
    } else setSpeaking(false);
  }

  async function send(form: FormData) {
    setBusy(true);
    try {
      const t = await api<Turn>("/api/voice/turn", { form });
      setLast(t);
      setSt((s) => (s ? { ...s, live: t.live, ready: t.ready } : s));
      if (t.op === "stop") stopSpeaking(false);
      else say(t.speak, t.audio, t.task && t.task.kind === "answer" ? { task_id: t.task.id, version: t.task.version } : undefined);
    } catch (e: any) { toast(e.message, "bad"); }
    setBusy(false);
  }

  async function startRec() {
    if (!navigator.mediaDevices?.getUserMedia) { toast("This browser can't use the microphone", "bad"); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      const r = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      r.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
      r.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunks, { type: r.mimeType || "audio/webm" });
        if (blob.size < 2000) return;              // a click, not speech
        const f = new FormData();
        f.append("audio", blob, (r.mimeType || "").includes("ogg") ? "turn.ogg" : "turn.webm");
        send(f);
      };
      r.start();
      media.current = { stream, rec: r, chunks };
      setRec(true);
    } catch { toast("Microphone access was denied", "bad"); }
  }
  function stopRec() { media.current?.rec.stop(); media.current = null; setRec(false); }

  async function startHandsFree() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      const ctx = new AudioContext();
      const an = ctx.createAnalyser();
      an.fftSize = 1024;
      ctx.createMediaStreamSource(stream).connect(an);
      const buf = new Float32Array(an.fftSize);
      let quietSince = 0;
      const tick = () => {
        an.getFloatTimeDomainData(buf);
        const level = Math.sqrt(buf.reduce((a, x) => a + x * x, 0) / buf.length);
        const now = performance.now();
        if (level > LOUD) {
          quietSince = 0;
          if (audioEl.current || window.speechSynthesis?.speaking) stopSpeaking(false);   // barge-in
          if (!media.current && !busyRef.current) startRec();
        } else if (media.current) {
          quietSince ||= now;
          if (now - quietSince > QUIET_MS) stopRec();
        }
        vad.current!.raf = requestAnimationFrame(tick);
      };
      vad.current = { ctx, stream, raf: requestAnimationFrame(tick) };
      setHandsFree(true);
    } catch { toast("Microphone access was denied", "bad"); }
  }
  function endHandsFree() {
    if (vad.current) { cancelAnimationFrame(vad.current.raf); vad.current.stream.getTracks().forEach((t) => t.stop()); vad.current.ctx.close(); }
    vad.current = null;
    if (media.current) stopRec();
    setHandsFree(false);
  }
  const busyRef = useRef(false);
  busyRef.current = busy;

  if (!st || !st.on) return null;
  const cancel = (t: LedgerTask) => api<{ reply: string }>("/api/voice/cancel", { body: { task_id: t.id, version: t.version } })
    .then((r) => { toast(r.reply); load(); }).catch((e) => toast(e.message, "bad"));

  return (
    <div className="voicebar" aria-label="Talk to KBOS">
      <div className="voicebar-row">
        {st.realtime?.ready && (
          <button className={`btn btn-sm ${liveOn ? "btn-primary" : ""}`} onClick={() => (liveOn ? endLive() : startLive())} aria-pressed={liveOn}
            title={`Live: ${st.realtime.model} hears you while you talk; talk over it to stop it. Uses your daily budget.`}>
            <Radio size={14} /> {liveOn ? "End live" : "Live"}
          </button>
        )}
        <button className={`btn btn-sm ${rec ? "btn-primary" : ""}`} onClick={() => (rec ? stopRec() : startRec())} disabled={busy || handsFree || liveOn}
          aria-pressed={rec} title={rec ? "Send" : "Talk"}>
          {busy ? <Loader2 size={14} className="spin" /> : rec ? <Square size={14} /> : <Mic size={14} />} {rec ? "Send" : busy ? "Thinking" : "Talk"}
        </button>
        <button className={`btn btn-sm btn-ghost ${handsFree ? "on" : ""}`} onClick={() => (handsFree ? endHandsFree() : startHandsFree())} aria-pressed={handsFree} disabled={liveOn}
          title="Hands-free: it listens while this is on; talking over it stops its voice">
          {handsFree ? <MicOff size={14} /> : <Volume2 size={14} />} {handsFree ? "Stop listening" : "Hands-free"}
        </button>
        {(speaking || liveOn) && <button className="btn btn-sm" onClick={() => stopSpeaking()} title="Stops my voice, not the work"><Square size={13} /> Stop talking</button>}
        {st.listening && <span className="small muted" title="kbos listen is running on this PC">● The PC is listening for its wake word</span>}
        {st.engine === "gemini_live" && !st.realtime?.ready && st.realtime?.why && <span className="small muted">Cloud voice is off: {st.realtime.why}</span>}
        {!st.speech.stt && !liveOn && <span className="small muted" title={st.speech.install}>Local speech isn't installed yet: {st.speech.install}</span>}
      </div>
      {liveOn && heard && <div className="voicebar-turn"><p><span className="muted">Hearing:</span> {heard}</p></div>}
      {last && (
        <div className="voicebar-turn">
          <p><span className="muted">You:</span> {last.transcript || "…"}</p>
          {last.reply && <p><span className="muted">KBOS:</span> {last.reply}</p>}
        </div>
      )}
      {(st.live.length > 0 || st.ready.length > 0) && (
        <ul className="voicebar-tasks">
          {st.live.map((t) => (
            <li key={`${t.id}-${t.version}`}>
              <Loader2 size={12} className="spin" aria-hidden /> <span>{t.objective.split("\n")[0]}{t.version > 1 ? ` (v${t.version})` : ""}</span>
              <button className="btn btn-sm btn-ghost" onClick={() => cancel(t)} title="Stops this work"><X size={12} /> Cancel</button>
            </li>
          ))}
          {st.ready.map((t) => (
            <li key={`${t.id}-${t.version}`} className="ready">
              <span>Ready: {t.objective.split("\n")[0]}</span>
              <button className="btn btn-sm" onClick={() => (liveRef.current ? liveRef.current.playResult(t.id, t.version) : say(t.result, null, { task_id: t.id, version: t.version }))}><Play size={12} /> Play</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
