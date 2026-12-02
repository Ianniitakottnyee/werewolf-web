// Build tanpa Vite (untuk lingkungan tanpa internet): memakai esbuild yang sudah terpasang.
// Hasil: dist/index.html + dist/assets/app.js + dist/assets/app.css  (identik fungsinya dengan `vite build`).
//   node scripts/build-local.mjs
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const tools = process.env.NODE_TOOLS || '/opt/npm-tools/node_modules';
const require = createRequire(path.join(tools, 'x.js'));
const esbuild = require('esbuild');

const dist = path.join(root, 'dist');
fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(path.join(dist, 'assets'), { recursive: true });

const res = await esbuild.build({
  entryPoints: [path.join(root, 'src/main.tsx')],
  bundle: true,
  minify: true,
  format: 'iife',
  target: 'es2020',
  jsx: 'automatic',
  nodePaths: [tools],
  outdir: path.join(dist, 'assets'),
  entryNames: 'app',
  define: { 'process.env.NODE_ENV': '"production"' },
  loader: { '.css': 'css' },
  logLevel: 'info',
  metafile: true,
});

let html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
html = html
  .replace('<!--LOCAL_CSS-->', '<link rel="stylesheet" href="./assets/app.css" />')
  .replace('<!--LOCAL_JS-->', '<script src="./assets/app.js" defer></script>')
  .replace(/\s*<script type="module" src="\/src\/main.tsx" data-dev-only><\/script>/, '');
fs.writeFileSync(path.join(dist, 'index.html'), html);
// Seperti `vite build`: isi folder public/ (mis. public/audio/*.mp3) disalin apa adanya ke dist/.
const pub = path.join(root, 'public');
if (fs.existsSync(pub)) fs.cpSync(pub, dist, { recursive: true });
console.log('OK ->', dist, Object.keys(res.metafile.outputs).map((o) => path.basename(o)).join(', '));
