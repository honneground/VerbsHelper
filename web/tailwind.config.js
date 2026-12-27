/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        m3: {
          primary: 'rgb(var(--m3-primary) / <alpha-value>)',
          'on-primary': 'rgb(var(--m3-on-primary) / <alpha-value>)',
          'primary-container': 'rgb(var(--m3-primary-container) / <alpha-value>)',
          'on-primary-container': 'rgb(var(--m3-on-primary-container) / <alpha-value>)',

          secondary: 'rgb(var(--m3-secondary) / <alpha-value>)',
          'on-secondary': 'rgb(var(--m3-on-secondary) / <alpha-value>)',
          'secondary-container': 'rgb(var(--m3-secondary-container) / <alpha-value>)',
          'on-secondary-container': 'rgb(var(--m3-on-secondary-container) / <alpha-value>)',

          tertiary: 'rgb(var(--m3-tertiary) / <alpha-value>)',
          'on-tertiary': 'rgb(var(--m3-on-tertiary) / <alpha-value>)',
          'tertiary-container': 'rgb(var(--m3-tertiary-container) / <alpha-value>)',
          'on-tertiary-container': 'rgb(var(--m3-on-tertiary-container) / <alpha-value>)',

          card: 'rgb(var(--m3-card) / <alpha-value>)',
          surface: 'rgb(var(--m3-surface) / <alpha-value>)',
          'on-surface': 'rgb(var(--m3-on-surface) / <alpha-value>)',
          'surface-variant': 'rgb(var(--m3-surface-variant) / <alpha-value>)',
          'on-surface-variant': 'rgb(var(--m3-on-surface-variant) / <alpha-value>)',

          'surface-container-lowest': 'rgb(var(--m3-surface-container-lowest) / <alpha-value>)',
          'surface-container-low': 'rgb(var(--m3-surface-container-low) / <alpha-value>)',
          'surface-container': 'rgb(var(--m3-surface-container) / <alpha-value>)',
          'surface-container-high': 'rgb(var(--m3-surface-container-high) / <alpha-value>)',
          'surface-container-highest': 'rgb(var(--m3-surface-container-highest) / <alpha-value>)',

          outline: 'rgb(var(--m3-outline) / <alpha-value>)',
          'outline-variant': 'rgb(var(--m3-outline-variant) / <alpha-value>)',

          success: 'rgb(var(--m3-success) / <alpha-value>)',
          'success-container': 'rgb(var(--m3-success-container) / <alpha-value>)',
          'on-success-container': 'rgb(var(--m3-on-success-container) / <alpha-value>)',

          error: 'rgb(var(--m3-error) / <alpha-value>)',
          'error-container': 'rgb(var(--m3-error-container) / <alpha-value>)',
          'on-error-container': 'rgb(var(--m3-on-error-container) / <alpha-value>)',

          amber: 'rgb(var(--m3-amber) / <alpha-value>)',
          'amber-container': 'rgb(var(--m3-amber-container) / <alpha-value>)',
          'on-amber-container': 'rgb(var(--m3-on-amber-container) / <alpha-value>)'
        }
      }
    }
  },
  plugins: []
};
