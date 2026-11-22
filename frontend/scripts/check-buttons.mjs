/** Static check: no raw buttons or button-styled links outside LiquidButton. Run from /frontend: node scripts/check-buttons.mjs */
import fs from "node:fs";
import path from "node:path";

const EXEMPT = [
  { file: "components/ai/panels.tsx", pattern: /role="switch"/, why: "on/off switch (form control)" },
  { file: "components/ai/panels.tsx", pattern: /aria-pressed=\{settings\.accent/, why: "colour swatch (form control)" },
];
const files = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p);
    else if (p.endsWith(".tsx")) files.push(p);
  }
})("src");

const left = [];
for (const f of files) {
  const norm = f.replaceAll("\\", "/");
  if (norm.endsWith("ui/LiquidButton.tsx")) continue;
  fs.readFileSync(f, "utf8").split("\n").forEach((line, i) => {
    const raw = /<button[\s>]/.test(line) || /\bclassName="[^"]*\bbtn\b/.test(line) ||
      (/<(Link|a)\s[^>]*className="[^"]*(bg-brand|bg-strong|rounded-control)/.test(line)) ||
      /(Dialog\.Close|Primitive\.Trigger)\s+className=/.test(line);
    if (!raw) return;
    const ex = EXEMPT.find((x) => norm.endsWith(x.file) && x.pattern.test(line));
    if (ex) console.log(`exempt  ${norm}:${i + 1}  ${ex.why}`);
    else left.push(`${norm}:${i + 1}  ${line.trim().slice(0, 110)}`);
  });
}
console.log(left.length ? "LEFT:\n" + left.join("\n") : "LEFT: (empty)");
process.exit(left.length ? 1 : 0);
