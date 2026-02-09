/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#FFFFFF", // Clean White
        surface: "#F8F9FA",    // Light Gray Surface
        surface_hover: "#F1F3F4",
        primary: "#4285F4",    // Google Blue
        secondary: "#EA4335",  // Google Red
        accent: "#FBBC04",     // Google Yellow
        success: "#34A853",    // Google Green
        text_main: "#202124",  // Near Black
        text_w: "#ffffff"  // Near Black
      },
      fontFamily: {
        sans: ['Product Sans', 'Inter', 'sans-serif'],
      },
      boxShadow: {
        'floating': '0 4px 24px rgba(66, 133, 244, 0.15)', // Blue tint shadow
        'card': '0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24)',
      }
    },
  },
  plugins: [],
}
