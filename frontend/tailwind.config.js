/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ivory: {
          50: "#FDFCF9",
          100: "#FAF9F5",
          200: "#F3F1EA",
          300: "#E4E1D8",
          400: "#CFCAC0",
        },
        forest: {
          50: "#EEF5F1",
          100: "#D8E8DF",
          200: "#B1D1C0",
          500: "#2D6A4F",
          600: "#23533D",
          700: "#1B4332",
          800: "#133024",
        },
        emerald: {
          50: "#ECFDF5",
          100: "#D1FAE5",
          600: "#059669",
          700: "#047857",
        },
        teal: {
          50: "#F0FDFA",
          600: "#0D9488",
          700: "#0F766E",
        },
        slateb: {
          50: "#EFF6FA",
          500: "#3B6E8C",
          600: "#2E5870",
        },
        charcoal: {
          900: "#1C2421",
          700: "#37423D",
          500: "#5A6660",
          400: "#7A8680",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      boxShadow: {
        card: "0 1px 3px 0 rgba(28, 36, 33, 0.05), 0 1px 2px -1px rgba(28, 36, 33, 0.03)",
        elevated: "0 6px 20px -4px rgba(28, 36, 33, 0.08), 0 2px 6px -2px rgba(28, 36, 33, 0.04)",
      },
    },
  },
  plugins: [],
};
