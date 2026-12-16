/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#0a1628",
          900: "#0f1e3a",
          800: "#16294f",
          700: "#1e3a5f",
        },
        electric: {
          DEFAULT: "#3b82f6",
          dark: "#2563eb",
        },
        teal: "#14b8a6",
        signal: "#10b981",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
