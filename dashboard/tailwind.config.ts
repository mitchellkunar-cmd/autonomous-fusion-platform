import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: "#1A1F2E",
          card: "#242938",
          elevated: "#2D3348",
        },
        border: {
          DEFAULT: "#2D3348",
          hover: "#3B4560",
        },
        accent: {
          DEFAULT: "#3B82F6",
          hover: "#2563EB",
        },
        success: "#10B981",
        warning: "#F59E0B",
        danger: "#EF4444",
        text: {
          primary: "#F1F5F9",
          secondary: "#CBD5E1",
          muted: "#94A3B8",
          faint: "#64748B",
        },
      },
      fontFamily: {
        body: ['"Source Sans Pro"', "sans-serif"],
        heading: ['"Noto Sans"', "sans-serif"],
        mono: ['"JetBrains Mono"', '"Fira Code"', "Consolas", "monospace"],
      },
      borderRadius: {
        card: "4px",
        btn: "6px",
      },
      spacing: {
        "card-pad": "24px",
        "card-gap": "16px",
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(0, 0, 0, 0.2)",
      },
    },
  },
  plugins: [],
};

export default config;
