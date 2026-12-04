/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#0a0d19',
        sidebar: '#0e121f',
        card: '#121826',
        panel: '#0b0e17',
        border: '#20293a',
        'nav-active': '#141e34',
        accent: {
          blue: '#4e81ee',
          red: '#e14f62',
          green: '#55b685',
          yellow: '#e9a23b',
          orange: '#e97b35',
        }
      }
    },
  },
  plugins: [],
}
