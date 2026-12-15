/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#2563eb", dark: "#1e40af", light: "#3b82f6" },
      },
      boxShadow: {
        card: "0 16px 40px rgba(2, 6, 23, 0.10)",
      },
      keyframes: {
        float: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-18px)" },
        },
      },
      animation: { float: "float 7s ease-in-out infinite" },
    },
  },
  plugins: [],
};
