import { Cpu } from "lucide-react";
import { useSettings } from "../store/settings";
import { useKeys } from "../store/keys";

/** Provider + model switcher shown in composers. Marks providers that need a key you haven't given yet. */
export function ModelPicker() {
  const { config, provider, model, set } = useSettings();
  const keys = useKeys((s) => s.keys);
  if (!config) return null;
  const current = provider || config.default_provider;
  const info = config.providers.find((p) => p.name === current);
  const ready = (p: (typeof config.providers)[number]) => p.allowed && (p.configured || !p.needs_key || !!keys[p.name]);
  return (
    <span className="pill" title="Model">
      <Cpu size={13} />
      <select
        value={current}
        onChange={(e) => set({ provider: e.target.value === config.default_provider ? "" : e.target.value, model: "" })}
        aria-label="Provider"
      >
        {config.providers.map((p) => (
          <option key={p.name} value={p.name} disabled={!p.allowed}>
            {p.name}{p.local ? " (local)" : ""}{ready(p) ? "" : " — add key"}
          </option>
        ))}
      </select>
      {info && info.models.length > 1 && (
        <select value={model || info.model} onChange={(e) => set({ model: e.target.value === info.model ? "" : e.target.value })} aria-label="Model">
          {info.models.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      )}
    </span>
  );
}
