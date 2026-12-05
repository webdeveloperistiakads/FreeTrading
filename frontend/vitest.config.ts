import { defineConfig } from "vitest/config";
import path from "node:path";

// Same aliases as tsconfig.json "paths" (more specific ones first).
export default defineConfig({
  resolve: {
    alias: [
      { find: "@/mock", replacement: path.resolve(__dirname, "mock") },
      { find: "@/content", replacement: path.resolve(__dirname, "content") },
      { find: "@/messages", replacement: path.resolve(__dirname, "messages") },
      { find: "@", replacement: path.resolve(__dirname, "src") },
    ],
  },
  // tsconfig keeps JSX for Next to compile; the tests compile it here.
  oxc: { jsx: { runtime: "automatic" } },
  test: { include: ["tests/**/*.test.{ts,tsx}"] },
});
