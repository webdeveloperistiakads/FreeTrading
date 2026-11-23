/** Renders page 1 of a PDF to a PNG with pdf.js (no system tools needed). node scripts/render-pdf.mjs in.pdf out.png */
import fs from "node:fs";
import http from "node:http";
import { chromium } from "@playwright/test";
const [, , input, output] = process.argv;
const data = fs.readFileSync(input);
const files = { "/pdf.mjs": "node_modules/pdfjs-dist/build/pdf.mjs", "/pdf.worker.mjs": "node_modules/pdfjs-dist/build/pdf.worker.mjs" };
const server = http.createServer((req, res) => {
  if (req.url === "/doc.pdf") { res.setHeader("content-type", "application/pdf"); return res.end(data); }
  if (files[req.url]) { res.setHeader("content-type", "text/javascript"); return res.end(fs.readFileSync(files[req.url])); }
  res.setHeader("content-type", "text/html"); res.end(`<body style="margin:0;background:#888"><canvas id=c></canvas><script type=module>
  import * as pdfjs from "/pdf.mjs"; pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.mjs";
  const pdf = await pdfjs.getDocument("/doc.pdf").promise; const page = await pdf.getPage(1); const vp = page.getViewport({ scale: 1.6 });
  const c = document.getElementById("c"); c.width = vp.width; c.height = vp.height; await page.render({ canvasContext: c.getContext("2d"), viewport: vp }).promise; document.title = "done:" + pdf.numPages;</script>`);
}).listen(0);
const port = server.address().port;
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1000, height: 1400 } });
await p.goto(`http://localhost:${port}/`); await p.waitForFunction(() => document.title.startsWith("done"), null, { timeout: 30000 });
console.log("pages:", (await p.title()).replace("done:", ""));
await p.locator("canvas").screenshot({ path: output }); await b.close(); server.close();
