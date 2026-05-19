import { useState } from "react";

interface ApiKeyInputProps {
  apiKey: string;
  onApiKeyChange: (key: string) => void;
}

export default function ApiKeyInput({ apiKey, onApiKeyChange }: ApiKeyInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="flex items-center gap-2">
      <label className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium whitespace-nowrap">
        API Key
      </label>
      <div className="relative flex-1">
        <input
          type={visible ? "text" : "password"}
          value={apiKey}
          onChange={(e) => onApiKeyChange(e.target.value)}
          placeholder="Bearer JWT token..."
          className="w-full bg-terminal-surface border border-terminal-border rounded px-3 py-1.5 text-xs font-mono text-terminal-bright placeholder:text-terminal-muted/40 focus:outline-none focus:border-trade-green/50 transition-colors"
        />
      </div>
      <button
        onClick={() => setVisible(!visible)}
        className="text-terminal-muted hover:text-terminal-bright transition-colors text-xs px-1"
        title={visible ? "Hide API key" : "Show API key"}
      >
        {visible ? (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" />
            <line x1="1" y1="1" x2="23" y2="23" />
          </svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
            <circle cx="12" cy="12" r="3" />
          </svg>
        )}
      </button>
    </div>
  );
}
