import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";

// Bring-your-own API keys. Kept in memory by default; saved to localStorage ONLY if the user opts in.
// They are sent per request as X-Provider-Key and never stored by the server.
interface KeysState {
  keys: Record<string, string>; // provider name → key
  remember: boolean;
  setKey: (provider: string, key: string) => void;
  removeKey: (provider: string) => void;
  replaceAll: (keys: Record<string, string>) => void;
  setRemember: (v: boolean) => void;
  clear: () => void;
}

export const useKeys = create<KeysState>()(
  persist(
    (set) => ({
      keys: {},
      remember: false,
      setKey: (provider, key) => set((s) => ({ keys: { ...s.keys, [provider]: key.trim() } })),
      removeKey: (provider) =>
        set((s) => {
          const keys = { ...s.keys };
          delete keys[provider];
          return { keys };
        }),
      replaceAll: (keys) => set({ keys }),
      setRemember: (remember) => set({ remember }),
      clear: () => set({ keys: {} }),
    }),
    {
      name: "kbos.keys",
      storage: createJSONStorage(() => localStorage),
      // Only persist keys when the user explicitly chose "remember in this browser".
      partialize: (s) => (s.remember ? { keys: s.keys, remember: true } : { keys: {}, remember: false }),
    },
  ),
);
