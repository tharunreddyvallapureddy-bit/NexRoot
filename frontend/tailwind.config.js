/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        nex: {
          bg: '#0B1120',
          sidebar: '#111827',
          card: '#172033',
          border: '#1E293B',
          blue: '#3B82F6',
          green: '#10B981',
          amber: '#F59E0B',
          red: '#EF4444',
          text: '#F8FAFC',
          muted: '#94A3B8',
        },
      },
    },
  },
  plugins: [],
};
