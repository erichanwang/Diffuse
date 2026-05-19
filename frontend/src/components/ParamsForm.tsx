import type { OptionParams } from "../types";

interface ParamsFormProps {
  params: OptionParams;
  onChange: (params: OptionParams) => void;
  disabled: boolean;
}

type FieldMeta =
  | {
      key: "option_type" | "scheme";
      label: string;
      type: "select";
      options: { value: string; label: string }[];
    }
  | {
      key: Exclude<keyof OptionParams, "option_type" | "scheme">;
      label: string;
      type?: "number";
      min?: number;
      max?: number;
      step?: number;
    };

const FIELD_META: FieldMeta[] = [
  {
    key: "option_type",
    label: "Type",
    type: "select",
    options: [
      { value: "european_call", label: "EUR Call" },
      { value: "european_put", label: "EUR Put" },
      { value: "american_put", label: "AM Put" },
      { value: "barrier_call", label: "Bar Call" },
      { value: "barrier_put", label: "Bar Put" },
    ],
  },
  { key: "S0", label: "Spot", min: 1, step: 1 },
  { key: "K", label: "Strike", min: 1, step: 1 },
  { key: "sigma", label: "Vol (σ)", min: 0.01, max: 5, step: 0.05 },
  { key: "T", label: "Expiry (T)", min: 0.01, max: 50, step: 0.1 },
  { key: "r", label: "Rate (r)", min: -0.1, max: 0.5, step: 0.005 },
  { key: "q", label: "Div (q)", min: 0, max: 0.5, step: 0.005 },
  {
    key: "scheme",
    label: "Scheme",
    type: "select",
    options: [
      { value: "cn", label: "CN" },
      { value: "ftcs", label: "FTCS" },
      { value: "btcs", label: "BTCS" },
    ],
  },
  { key: "N_x", label: "Nx", min: 50, max: 5000, step: 50 },
  { key: "N_t", label: "Nt", min: 50, max: 5000, step: 50 },
];

export default function ParamsForm({ params, onChange, disabled }: ParamsFormProps) {
  return (
    <div className="grid grid-cols-5 gap-x-3 gap-y-2">
      {FIELD_META.map((field) => (
        <div key={field.key} className="flex flex-col gap-0.5">
          <label className="text-[9px] uppercase tracking-[0.15em] text-terminal-muted font-medium">
            {field.label}
          </label>
          {field.type === "select" ? (
            <select
              value={params[field.key] as string}
              onChange={(e) => {
                onChange({ ...params, [field.key]: e.target.value });
              }}
              disabled={disabled}
              className="bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[11px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50 transition-colors appearance-none cursor-pointer disabled:opacity-50"
            >
              {field.options.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          ) : (
            <input
              type="number"
              value={params[field.key] as number}
              onChange={(e) => {
                const v = parseFloat(e.target.value);
                if (!isNaN(v)) {
                  onChange({ ...params, [field.key]: v });
                }
              }}
              min={field.min}
              max={field.max}
              step={field.step}
              disabled={disabled}
              className="bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[11px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50 transition-colors disabled:opacity-50 tabular-nums"
            />
          )}
        </div>
      ))}
    </div>
  );
}
