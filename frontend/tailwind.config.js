/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          "SF Pro Text",
          "Inter",
          "system-ui",
          "sans-serif",
        ],
      },
      colors: {
        // Apple-style neutral glass palette.
        glass: {
          bg: "rgba(255,255,255,0.55)",
          border: "rgba(255,255,255,0.6)",
        },
      },
      backdropBlur: {
        glass: "20px",
      },
      boxShadow: {
        glass: "0 8px 32px rgba(0,0,0,0.12)",
        float: "0 12px 48px rgba(0,0,0,0.18)",
      },
    },
  },
  plugins: [],
};
