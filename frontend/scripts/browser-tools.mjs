import { createRequire } from 'node:module';
import { resolve } from 'node:path';

// Reuse externally installed browser tooling without adding application dependencies.
const require = createRequire(
  process.env.FREYA_BROWSER_TOOLS
    ? resolve(process.env.FREYA_BROWSER_TOOLS, 'package.json')
    : new URL('../package.json', import.meta.url),
);

export const { chromium } = require('playwright-core');
export const axePath = () => require.resolve('axe-core/axe.min.js');
