// Fails when en and bn message files differ in file names, keys, or ICU placeholders (lang.md §3).
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const root = join(import.meta.dirname, '..', 'src', 'i18n', 'messages');

function flatten(value, prefix = '') {
  return Object.entries(value).flatMap(([key, child]) => {
    const path = prefix ? `${prefix}.${key}` : key;
    return typeof child === 'object' && child !== null ? flatten(child, path) : [[path, String(child)]];
  });
}

const load = (locale, file) => new Map(flatten(JSON.parse(readFileSync(join(root, locale, file), 'utf8'))));
const placeholders = (text) => [...text.matchAll(/\{(\w+)/g)].map((match) => match[1]).sort().join();

const enFiles = readdirSync(join(root, 'en')).sort();
const bnFiles = readdirSync(join(root, 'bn')).sort();
const problems = [];

if (enFiles.join() !== bnFiles.join()) problems.push(`File lists differ: en=[${enFiles}] bn=[${bnFiles}]`);

let total = 0;
for (const file of enFiles.filter((name) => bnFiles.includes(name))) {
  const en = load('en', file);
  const bn = load('bn', file);
  total += en.size;
  for (const key of en.keys()) if (!bn.has(key)) problems.push(`Missing in bn/${file}: ${key}`);
  for (const key of bn.keys()) if (!en.has(key)) problems.push(`Extra in bn/${file}: ${key}`);
  for (const [key, text] of en) {
    if (bn.has(key) && placeholders(text) !== placeholders(bn.get(key))) {
      problems.push(`Placeholders differ in ${file}: ${key}`);
    }
  }
}

if (problems.length > 0) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log(`i18n:check passed: ${total} keys in ${enFiles.length} files match across en and bn.`);

