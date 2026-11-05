// Usage: npm run package:release (configure build-time NEXT_PUBLIC_* values first).
import { execFileSync } from 'node:child_process';
import {
  cpSync,
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import { createRequire } from 'node:module';
import { join, resolve, sep } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm';
const runNpm = (args) =>
  execFileSync(npm, args, {
    cwd: root,
    stdio: 'inherit',
    shell: process.platform === 'win32',
  });

runNpm(['ci']);
runNpm(['run', 'build']);

const standalone = join(root, '.next', 'standalone');
const { config } = JSON.parse(readFileSync(join(root, '.next', 'required-server-files.json'), 'utf8'));
if (config.output !== 'standalone' || config.images.unoptimized !== true) {
  throw new Error('This release requires standalone output and the documented unoptimized image fallback.');
}
cpSync(join(root, '.next', 'static'), join(standalone, '.next', 'static'), { recursive: true });
cpSync(join(root, 'public'), join(standalone, 'public'), { recursive: true });

const pad = (value) => String(value).padStart(2, '0');
const now = new Date();
const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}`;
const release = join(root, 'release');
const stage = join(release, stamp);
const archive = join(release, `release-${stamp}.zip`);
mkdirSync(release, { recursive: true });
if (existsSync(stage) || existsSync(archive))
  throw new Error(`Release ${stamp} already exists; try next minute.`);
cpSync(standalone, stage, { recursive: true, dereference: true });
mkdirSync(join(stage, 'tmp'), { recursive: true });

function removeFromStage(relative) {
  const target = resolve(stage, relative);
  if (!target.startsWith(`${stage}${sep}`)) throw new Error('Refusing removal outside the release stage.');
  rmSync(target, { recursive: true, force: true });
}

// Runtime secrets belong in cPanel; never ship local environment files.
for (const name of readdirSync(stage)) {
  if (name.startsWith('.env')) removeFromStage(name);
}
// Image optimisation is disabled, so no Windows sharp binary is needed on Linux.
removeFromStage('node_modules/sharp');
removeFromStage('node_modules/@img');

// Keep cPanel's optional NPM install from pulling the full source application's dependencies.
writeFileSync(
  join(stage, 'package.json'),
  `${JSON.stringify(
    {
      name: 'freya-frontend-release',
      private: true,
      scripts: { start: 'node server.js' },
      engines: { node: '>=20' },
    },
    null,
    2,
  )}\n`,
);

const require = createRequire(import.meta.url);
require('@next/env').loadEnvConfig(root, false);
const publicVariables = Object.fromEntries(
  [
    'NEXT_PUBLIC_SITE_URL',
    'NEXT_PUBLIC_API_URL',
    'NEXT_PUBLIC_USE_MOCKS',
    'NEXT_PUBLIC_DEFAULT_LOCALE',
    'NEXT_PUBLIC_NOINDEX',
    'NEXT_PUBLIC_GTM_ID',
  ].map((name) => [name, process.env[name] ?? '']),
);
writeFileSync(
  join(stage, 'release-info.json'),
  `${JSON.stringify(
    {
      release: stamp,
      imagesUnoptimized: true,
      publicVariables,
    },
    null,
    2,
  )}\n`,
);

// bsdtar on Windows writes ZIPs including .next; other platforms use the zip utility.
if (process.platform === 'win32') {
  execFileSync('tar', ['-a', '-c', '-f', archive, '-C', stage, '.'], { stdio: 'inherit' });
} else {
  execFileSync('zip', ['-q', '-r', archive, '.'], { cwd: stage, stdio: 'inherit' });
}
console.log(`Release ready: ${archive} (${statSync(archive).size.toLocaleString('en-US')} bytes)`);
