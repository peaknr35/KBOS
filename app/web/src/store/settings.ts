import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { AppConfig } from "../lib/types";

// Per-browser preferences (localStorage). Server config (mode, providers) is fetched, never stored here.
interface SettingsState {
  serverUrl: string; // "" = same origin (served by FastAPI or proxied by Vite)
  apiToken: string; // KBOS_API_TOKEN, for reaching your server from other devices
  provider: string; // selected provider ("" = server default)
  model: string; // selected model ("" = provider default)
  useWeb: boolean;
  theme: "dark" | "light" | "system";
  config: AppConfig | null;
  set: (p: Partial<SettingsState>) => void;
}

export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      serverUrl: "",
      apiToken: "",
      provider: "",
      model: "",
      useWeb: true,
      theme: "dark",
      config: null,
      set: (p) => set(p),
    }),
    { name: "kbos.settings", partialize: ({ config: _c, set: _s, ...rest }) => rest },
  ),
);
