import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  // Match Next.js imports when exercising route handlers directly.
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
});
