import type { Config } from "tailwindcss";

const color = (token: string) => `rgb(var(--${token}) / <alpha-value>)`;
const tone = (token: string) => ({
  DEFAULT: color(token),
  fg: color(`${token}-foreground`),
  foreground: color(`${token}-foreground`),
});

const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: color("background"),
        foreground: color("foreground"),
        card: color("card"),
        bg: color("background"),
        surface: color("card"),
        text: color("foreground"),
        muted: color("muted-foreground"),
        subtle: color("muted"),
        border: color("border"),
        overlay: color("overlay"),
        primary: tone("primary"),
        secondary: tone("secondary"),
        accent: tone("accent"),
        destructive: tone("destructive"),
        danger: tone("destructive"),
      },
      fontFamily: {
        sans: ["var(--font-noto)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
export default config;
