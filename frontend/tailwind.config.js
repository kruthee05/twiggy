/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ube: "#A594F9",
        lavender: "#E5D9F2",
        wasabi: "#96E072",
        papaya: "#FF8A5B",
        custard: "#FFF5E4",
        midnight: "#1E1A34",
        plum: "#2A2244",
        genie: {
          light: "#F5F0BB",
          purple: "#735DA5",
          dark: "#0F0C20"
        }
      },
      fontFamily: {
        sans: ['Plus Jakarta Sans', 'Inter', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
