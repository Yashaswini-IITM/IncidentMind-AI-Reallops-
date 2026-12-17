export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
      colors: {
        navy: "#0B1120", card: "#111827", line: "#1F2937", primary: "#8B5CF6", accent: "#22D3EE",
        success: "#10B981", warn: "#F59E0B", danger: "#EF4444", ink: "#F8FAFC", muted: "#94A3B8",
      },
    },
  },
  plugins: [],
};
