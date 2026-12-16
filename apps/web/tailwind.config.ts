import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0D0D0D",
        surface: "#1A1A2E",
        card: "#16213E",
        elevated: "#1E2A4A",
        text: "#F0F0F0",
        muted: "#64748B",
        "text-secondary": "#A0AEC0",
        border: "#26334D",
        primary: { DEFAULT: "#BEFF00", fg: "#0D0D0D" },
        secondary: { DEFAULT: "#00D4AA", fg: "#0D0D0D" },
        accent: { DEFAULT: "#FFB800", fg: "#0D0D0D" },
        danger: { DEFAULT: "#FF6B6B", fg: "#0D0D0D" },
        purple: "#A78BFA",
        blue: "#60A5FA",
      },
      fontFamily: {
        sans: ['"Inter"', "system-ui", "sans-serif"],
        display: ['"Poppins"', "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      borderRadius: {
        sm: "8px",
        DEFAULT: "12px",
        md: "16px",
        lg: "20px",
        xl: "24px",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
export default config;
