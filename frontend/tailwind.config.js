/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)"]
      },
      colors: Object.fromEntries(
        ["canvas", "sidebar", "surface", "elevated", "border", "accent", "text", "muted", "danger", "success", "warning"]
          .map(name => [name, `rgb(var(--color-${name}) / <alpha-value>)`])
      ),
      borderRadius: { control: "var(--radius-control)", card: "var(--radius-card)" },
      spacing: Object.fromEntries(
        [0, 25, 50, 75, 100, 200, 300, 400, 500, 600, 700, 800, 900]
          .map(name => [`space-${name}`, `var(--space-${name})`])
      )
    }
  },
  plugins: []
};
