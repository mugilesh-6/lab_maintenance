/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        emerald: {
          deep: '#0d551f',
          sidebar: '#d30f9c',
          primary: '#1D5B49',
          hover: '#cd249a',
          soft: '#E7EFEA',
        },
        gold: {
          DEFAULT: '#C6A76A',
          light: '#DFCBA0',
          dark: '#A48548',
          soft: '#F6F0E3',
        },
        canvas: {
          DEFAULT: '#F7F6F0',
          dark: '#0E1714',
        },
        surface: {
          DEFAULT: '#FFFFFF',
          dark: '#15221E',
          elevated: '#1B2B26',
        },
        ink: {
          DEFAULT: '#26332D',
          secondary: '#718078',
          dark: '#E8ECE9',
          'dark-secondary': '#94A59C',
        },
        line: {
          DEFAULT: '#E4E7E1',
          dark: '#22362F',
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(15, 61, 49, 0.04), 0 4px 14px rgba(15, 61, 49, 0.03)',
        'card-hover': '0 4px 18px rgba(15, 61, 49, 0.08)',
        modal: '0 20px 50px rgba(15, 61, 49, 0.18)',
      },
    },
  },
  plugins: [],
};
