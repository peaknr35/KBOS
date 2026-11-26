// KBOS for Obsidian: ask your second brain, send notes into its knowledge base, save memories, insert today's briefing.
// Uses Obsidian's requestUrl (no CORS issues) against your KBOS server's normal REST API.
import { App, Editor, MarkdownView, Modal, Notice, Plugin, PluginSettingTab, Setting, TFile, requestUrl } from "obsidian";

interface KbosSettings {
  url: string;
  token: string;
  useWeb: boolean;
}
const DEFAULTS: KbosSettings = { url: "http://127.0.0.1:8787", token: "", useWeb: true };

export default class KbosPlugin extends Plugin {
  settings: KbosSettings = DEFAULTS;

  async onload() {
    this.settings = { ...DEFAULTS, ...(await this.loadData()) };
    this.addSettingTab(new KbosSettingTab(this.app, this));
    this.addRibbonIcon("brain", "Ask KBOS", () => new AskModal(this.app, this, null).open());

    this.addCommand({ id: "ask", name: "Ask KBOS (answer inserted at cursor)", editorCallback: (editor) => new AskModal(this.app, this, editor, editor.getSelection()).open() });
    this.addCommand({ id: "send-note", name: "Send current note to KBOS knowledge base", checkCallback: (checking) => {
      const file = this.app.workspace.getActiveFile();
      if (!file || file.extension !== "md") return false;
      if (!checking) this.sendNote(file);
      return true;
    } });
    this.addCommand({ id: "remember", name: "Remember selection in KBOS", editorCallback: async (editor) => {
      const text = editor.getSelection().trim();
      if (!text) return new Notice("Select the text to remember first");
      const d = await this.api("/api/memory", { text, kind: "note" });
      new Notice(d.action === "accept" ? "KBOS remembered it" : `KBOS: ${d.action} — ${d.reason}`);
    } });
    this.addCommand({ id: "today", name: "Insert today's KBOS briefing", editorCallback: async (editor) => {
      const b = await this.api("/api/memory/today");
      const lines = [`## ${b.date}`, `**Focus:** ${b.suggested_focus}`, ""];
      if (b.calendar.length) lines.push("### Calendar", ...b.calendar.map((e: any) => `- ${String(e.start).slice(11, 16)} ${e.title}`), "");
      if (b.open_threads.length) lines.push("### Open threads", ...b.open_threads.map((t: any) => `- [ ] ${t.content}`), "");
      if (b.pending_questions.length) lines.push("### Waiting for me", ...b.pending_questions.map((q: any) => `- ${q.question}`), "");
      editor.replaceSelection(lines.join("\n"));
    } });
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  async api(path: string, body?: unknown): Promise<any> {
    const res = await requestUrl({
      url: this.settings.url.replace(/\/$/, "") + path,
      method: body === undefined ? "GET" : "POST",
      contentType: "application/json",
      body: body === undefined ? undefined : JSON.stringify(body),
      headers: { "X-KBOS-Client": "obsidian", ...(this.settings.token ? { Authorization: `Bearer ${this.settings.token}` } : {}) },
      throw: false,
    });
    if (res.status >= 400) {
      const msg = (() => { try { return res.json.detail || res.text; } catch { return res.text; } })();
      new Notice(`KBOS error ${res.status}: ${msg}`);
      throw new Error(String(msg));
    }
    return path === "/api/chat" ? res.text : res.json;
  }

  async sendNote(file: TFile) {
    const text = await this.app.vault.cachedRead(file);
    const r = await this.api("/api/knowledge/notes", { title: file.basename, text, source: "obsidian", source_id: file.path });
    new Notice(`KBOS: ${r.result} (${r.chunks} passages)`);
  }

  /** /api/chat streams SSE; requestUrl returns it whole, so parse the final `done` event. */
  async ask(question: string): Promise<{ answer: string; citations: any[] }> {
    const raw: string = await this.api("/api/chat", { message: question, use_web: this.settings.useWeb });
    let done: any = null;
    for (const block of raw.split(/\n\n/)) {
      const data = block.split("\n").find((l) => l.startsWith("data:"));
      if (!data) continue;
      const ev = JSON.parse(data.slice(5));
      if (ev.type === "done") done = ev;
      if (ev.type === "error") throw new Error(ev.message);
    }
    return { answer: done?.answer ?? "", citations: done?.citations ?? [] };
  }
}

class AskModal extends Modal {
  constructor(app: App, private plugin: KbosPlugin, private editor: Editor | null, private initial = "") {
    super(app);
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.createEl("h3", { text: "Ask KBOS" });
    const input = contentEl.createEl("textarea", { attr: { rows: "3", style: "width:100%" } });
    input.value = this.initial;
    const out = contentEl.createDiv({ attr: { style: "margin-top:12px;white-space:pre-wrap;max-height:50vh;overflow:auto" } });
    const btn = contentEl.createEl("button", { text: "Ask", cls: "mod-cta", attr: { style: "margin-top:8px" } });
    const go = async () => {
      btn.disabled = true;
      out.setText("Thinking… (searching your notes)");
      try {
        const { answer, citations } = await this.plugin.ask(input.value.trim());
        const sources = citations.map((c: any) => `- [${c.id}] ${c.title}${c.location?.startsWith("http") ? ` (${c.location})` : ""}`).join("\n");
        const md = `> [!question] ${input.value.trim()}\n\n${answer}${sources ? `\n\n**Sources**\n${sources}` : ""}\n`;
        const editor = this.editor ?? this.app.workspace.getActiveViewOfType(MarkdownView)?.editor;
        if (editor) {
          editor.replaceSelection(md);
          this.close();
          new Notice("KBOS answer inserted");
        } else {
          out.setText(md);
        }
      } catch (e: any) {
        out.setText(`Error: ${e.message}`);
      } finally {
        btn.disabled = false;
      }
    };
    btn.onclick = go;
    input.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) go(); });
    input.focus();
  }

  onClose() {
    this.contentEl.empty();
  }
}

class KbosSettingTab extends PluginSettingTab {
  constructor(app: App, private plugin: KbosPlugin) {
    super(app, plugin);
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    new Setting(containerEl).setName("KBOS server URL").setDesc("Where your KBOS API runs").addText((t) =>
      t.setValue(this.plugin.settings.url).onChange(async (v) => { this.plugin.settings.url = v.trim(); await this.plugin.saveSettings(); }));
    new Setting(containerEl).setName("API token").setDesc("KBOS_API_TOKEN from your .env (stored in this vault's plugin data)").addText((t) => {
      t.inputEl.type = "password";
      t.setValue(this.plugin.settings.token).onChange(async (v) => { this.plugin.settings.token = v.trim(); await this.plugin.saveSettings(); });
    });
    new Setting(containerEl).setName("Web fallback").setDesc("Let KBOS search the web when your notes don't cover a question").addToggle((t) =>
      t.setValue(this.plugin.settings.useWeb).onChange(async (v) => { this.plugin.settings.useWeb = v; await this.plugin.saveSettings(); }));
  }
}
