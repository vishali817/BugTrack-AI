/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eef2ff',
          100: '#e0e7ff',
          500: '#6366f1',
          600: '#4f46e5',
          700: '#4338ca',
        },
        status: {
          open: '#3b82f6',
          inprogress: '#f59e0b',
          resolved: '#10b981',
          closed: '#6b7280',
        },
        priority: {
          low: '#10b981',
          medium: '#3b82f6',
          high: '#f97316',
          critical: '#ef4444',
        },
        severity: {
          minor: '#10b981',
          moderate: '#eab308',
          major: '#f97316',
          critical: '#dc2626',
        }
      },
    },
  },
  plugins: [],
};
