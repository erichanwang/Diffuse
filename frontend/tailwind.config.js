/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        mono: ["'JetBrains Mono'", "'Fira Code'", "'Consolas'", "monospace"],
        sans: ["'Inter'", "system-ui", "sans-serif"],
      },
      colors: {
        terminal: {
          bg: "#0a0a0f",
          surface: "#111118",
          border: "#1e1e2a",
          muted: "#525268",
          text: "#9ca3af",
          bright: "#e5e7eb",
        },
        trade: {
          green: "#00e676",
          "green-dim": "#00c853",
          red: "#ff1744",
          "red-dim": "#d50000",
          amber: "#ffab00",
        },
      },
    },
  },
  plugins: [],
}

