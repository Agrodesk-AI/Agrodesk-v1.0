import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#FAFAF7",
        surface: "#FFFFFF",
        "surface-variant": "#F4F4F0",
        text: "#1A1A1A",
        "on-surface": "#1A1A1A",
        "on-surface-variant": "#6B7280",
        muted: "#6B7280",
        border: "#E5E7EB",
        primary: {
          DEFAULT: "#1F4D2B",
          fg: "#FFFFFF",
          50: "#F0F7F2",
          100: "#D6EBD9",
          200: "#A8D5B0",
          300: "#6BB87A",
          400: "#3E8A4F",
          500: "#1F4D2B",
          600: "#1A4024",
          700: "#15331D",
          800: "#102616",
          900: "#0B1A0F",
        },
        secondary: {
          DEFAULT: "#97BC62",
          fg: "#1A1A1A",
        },
        accent: {
          DEFAULT: "#F2A900",
          fg: "#1A1A1A",
        },
        danger: {
          DEFAULT: "#C0392B",
          fg: "#FFFFFF",
        },
        forest: {
          DEFAULT: "#1F2A05",
          50: "#F5F7EE",
          100: "#E8EDDA",
          200: "#D1DBB5",
          300: "#B3C384",
          400: "#8FA854",
          500: "#6B8D2E",
          600: "#547120",
          700: "#3D5416",
          800: "#2A3A0E",
          900: "#1F2A05",
        },
        lime: {
          50: "#F7FEE7",
          100: "#ECFCCB",
          200: "#D9F99D",
          300: "#BEF264",
          400: "#A3E635",
          500: "#84CC16",
        },
        warning: {
          DEFAULT: "#F59E0B",
          fg: "#1A1A1A",
        },
        sidebar: {
          DEFAULT: "hsl(var(--sidebar-background))",
          foreground: "hsl(var(--sidebar-foreground))",
          primary: "hsl(var(--sidebar-primary))",
          "primary-foreground": "hsl(var(--sidebar-primary-foreground))",
          accent: "hsl(var(--sidebar-accent))",
          "accent-foreground": "hsl(var(--sidebar-accent-foreground))",
          border: "hsl(var(--sidebar-border))",
          ring: "hsl(var(--sidebar-ring))",
        },
      },
      fontFamily: {
        sans: ['var(--font-noto)', "system-ui", "sans-serif"],
        headline: ['var(--font-noto)', "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      fontSize: {
        "display-lg": ["3rem", { lineHeight: "1.2", fontWeight: "700", letterSpacing: "-0.02em" }],
        "headline-lg": ["2rem", { lineHeight: "1.3", fontWeight: "700" }],
        "headline-md": ["1.5rem", { lineHeight: "1.4", fontWeight: "700" }],
        "title-lg": ["1.375rem", { lineHeight: "1.75rem", fontWeight: "600" }],
        "title-md": ["1.125rem", { lineHeight: "1.5rem", fontWeight: "600" }],
        "body-lg": ["1.125rem", { lineHeight: "1.6", fontWeight: "400" }],
        "body-md": ["1rem", { lineHeight: "1.6", fontWeight: "400" }],
        "label-lg": ["0.875rem", { lineHeight: "1.25rem", fontWeight: "500", letterSpacing: "0.006em" }],
        "label-md": ["0.8125rem", { lineHeight: "1.125rem", fontWeight: "500" }],
        "label-sm": ["0.6875rem", { lineHeight: "1rem", fontWeight: "500", letterSpacing: "0.03em" }],
      },
      spacing: {
        "gutter-xs": "4px",
        "gutter-sm": "8px",
        "gutter-md": "16px",
        "gutter-lg": "24px",
        "gutter-xl": "40px",
        "gutter-2xl": "64px",
        "rail-w": "64px",
      },
      borderRadius: {
        xl: "12px",
        "2xl": "16px",
      },
      boxShadow: {
        card: "0 1px 3px 0 rgb(0 0 0 / 0.04), 0 1px 2px -1px rgb(0 0 0 / 0.04)",
        "card-hover": "0 4px 12px 0 rgb(0 0 0 / 0.08), 0 2px 4px -2px rgb(0 0 0 / 0.04)",
        tactile: "0 2px 0 0 rgb(0 0 0 / 0.08)",
      },
      keyframes: {
        wiggle: {
          "0%, 100%": { transform: "rotate(0deg) scale(1)" },
          "25%": { transform: "rotate(-10deg) scale(1.1)" },
          "75%": { transform: "rotate(10deg) scale(1.1)" },
        },
        "fade-in-up": {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        wiggle: "wiggle 0.4s cubic-bezier(0.34, 1.56, 0.64, 1)",
        "fade-in-up": "fade-in-up 0.3s ease-out",
      },
      transitionTimingFunction: {
        spring: "cubic-bezier(0.34, 1.56, 0.64, 1)",
      },
      maxWidth: {
        dashboard: "1440px",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
export default config;
