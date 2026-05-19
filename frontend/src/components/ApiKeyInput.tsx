import { useRef, useState } from "react";

interface ApiKeyInputProps {
  apiKey: string;
  onApiKeyChange: (key: string) => void;
}

export default function ApiKeyInput({ apiKey, onApiKeyChange }: ApiKeyInputProps) {
  const [visible, setVisible] = useState(false);
  const [focused, setFocused] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const hasKey = apiKey.trim().length > 0;

  return (
    <div className="flex items-center gap-2 group">
      <label className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium whitespace-nowrap group-focus-within:text-trade-green/70 transition-colors">
        API Key
      </label>
      <div className="relative flex-1">
        <input
          ref={inputRef}
          type={visible ? "text" : "password"}
          value={apiKey}
          onChange={(e) => onApiKeyChange(e.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          placeholder="Paste your JWT token..."
          className={`w-full bg-terminal-surface border rounded px-3 py-1.5 text-xs font-mono text-terminal-bright placeholder:text-terminal-muted/30 focus:outline-none transition-all ${
            focused
              ? "border-trade-green/60 shadow-[0_0_8px_rgba(0,230,118,0.08)]"
              : hasKey
                ? "border-trade-green/40"
                : "border-terminal-border"
          }`}
        />
        {/* Status dot */}
        {hasKey && (
          <span className="absolute right-2.5 top-1/2 -translate-y-1/2 w-1.5 h-1.5 rounded-full bg-trade-green/70" />
        )}
      </div>
      <button
        onClick={() => {
          setVisible(!visible);
          // Keep focus on input after toggle
          if (inputRef.current) {
            inputRef.current.focus();
          }
        }}
        className="text-terminal-muted hover:text-terminal-bright transition-colors text-xs px-1 hover:scale-110 active:scale-95"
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
