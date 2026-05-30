/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{js,jsx,ts,tsx}", "./public/index.html"],
  theme: {
    extend: {
      colors: {
        background: "#F9F9F8",
        surface: "#FFFFFF",
        "surface-subtle": "#F4F4F3",
        border: "#EBEBEA",
        "border-focus": "#D4D4D3",
        "text-primary": "#1A1A1A",
        "text-secondary": "#737373",
        "text-tertiary": "#A3A3A3",
        accent: "#BF5745",
        "accent-hover": "#A64A39",
        "accent-subtle": "#F7EBE8",
        "status-recording": "#E34234",
        "status-processing": "#E59434",
        "status-success": "#327A59",
      },
      fontFamily: {
        sans: ['"Cabinet Grotesk"', '"Inter"', "system-ui", "sans-serif"],
        body: ['"Inter"', "system-ui", "sans-serif"],
        serif: ['"Cormorant Garamond"', "Georgia", "serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      letterSpacing: {
        widest: "0.2em",
      },
      boxShadow: {
        card: "0 4px 24px rgba(0,0,0,0.02)",
        hover: "0 8px 32px rgba(0,0,0,0.04)",
        chat: "-4px 0 24px rgba(0,0,0,0.02)",
      },
      animation: {
        "fade-in": "fadeIn 0.4s ease-out",
        "slide-up": "slideUp 0.5s cubic-bezier(0.16, 1, 0.3, 1)",
        "pulse-dot": "pulseDot 1.6s ease-in-out infinite",
      },
      keyframes: {
        fadeIn: { "0%": { opacity: 0 }, "100%": { opacity: 1 } },
        slideUp: {
          "0%": { opacity: 0, transform: "translateY(8px)" },
          "100%": { opacity: 1, transform: "translateY(0)" },
        },
        pulseDot: {
          "0%, 100%": { opacity: 1, transform: "scale(1)" },
          "50%": { opacity: 0.6, transform: "scale(0.9)" },
        },
      },
    },
  },
  plugins: [],
};
