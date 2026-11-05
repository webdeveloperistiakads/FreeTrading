// Assembles the upload for server.md §5 from a finished `npm run build`.
// Usage: npm run package:release            (Linux x64 target, the usual cPanel host)
import { execFileSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const root = join(import.meta.dirname, '..');
const standalone = join(root, '.next', 'standalone');
const pad = (value) => String(value).padStart(2, '0');
const now = new Date();
const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}`;
const stage = join(root, 'release', stamp);
const archive = join(root, 'release', `freya-frontend-${stamp}.zip`);

if (!existsSync(join(standalone, 'server.js'))) {
  console.error('No standalone build found. Run npm run build first.');
  process.exit(1);
}

mkdirSync(stage, { recursive: true });
cpSync(standalone, stage, { recursive: true, verbatimSymlinks: true });
cpSync(join(root, '.next', 'static'), join(stage, '.next', 'static'), { recursive: true });
cpSync(join(root, 'public'), join(stage, 'public'), { recursive: true });
// Passenger hosts restart the app when this file is touched (server.md §5).
mkdirSync(join(stage, 'tmp'), { recursive: true });

// Variables belong in the cPanel Node.js App screen, so nothing from a local env file may ship.
for (const name of readdirSync(stage)) {
  if (name.startsWith('.env')) rmSync(join(stage, name), { force: true });
}

// The build copies the sharp binary for this machine. A Windows build would fail on a Linux host the first
// time next/image optimises a real product photo, so the Linux binaries are swapped in here.
const imgDir = join(stage, 'node_modules', '@img');
const sharpManifest = join(stage, 'node_modules', 'sharp', 'package.json');
if (existsSync(sharpManifest) && process.platform !== 'linux') {
  const { version } = JSON.parse(readFileSync(sharpManifest, 'utf8'));
  const temp = mkdtempSync(join(tmpdir(), 'freya-sharp-'));
  const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm';
  execFileSync(
    npm,
    ['install', `sharp@${version}`, '--os=linux', '--cpu=x64', '--libc=glibc', '--no-save', '--ignore-scripts', '--prefix', temp],
    { stdio: 'ignore', shell: process.platform === 'win32' },
  );
  rmSync(imgDir, { recursive: true, force: true });
  cpSync(join(temp, 'node_modules', '@img'), imgDir, { recursive: true });
  rmSync(temp, { recursive: true, force: true });
  console.log(`Swapped in Linux x64 sharp ${version}: ${readdirSync(imgDir).join(', ')}`);
}

// Windows tar writes forward-slash zip entries, which Linux unzip and cPanel File Manager need.
execFileSync('tar', ['-a', '-c', '-f', archive, '-C', stage, '.'], { stdio: 'inherit' });
console.log(`Release ready: ${archive}`);

