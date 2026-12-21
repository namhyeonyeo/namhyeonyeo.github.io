#!/usr/bin/env node
/**
 * Internal link check over the built site.
 *
 *   node build.mjs && node scripts/check-links.mjs
 *
 * Every root-relative or relative href/src in dist/**.html must resolve to a
 * file in dist/, and a #fragment pointing at another page must match an id
 * there. External links are left to the weekly scheduled run (they flake).
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { join, dirname, relative, resolve } from 'node:path';

const DIST = resolve(process.argv[2] || 'dist');
if (!existsSync(DIST)) { console.error(`✗ ${DIST} not found — run node build.mjs first`); process.exit(2); }

const walk = (d) => readdirSync(d).flatMap((n) => {
  const p = join(d, n);
  return statSync(p).isDirectory() ? walk(p) : [p];
});
const html = walk(DIST).filter((p) => p.endsWith('.html'));
const idCache = new Map();
const idsOf = (file) => {
  if (!idCache.has(file)) {
    const src = readFileSync(file, 'utf8');
    idCache.set(file, new Set([...src.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1])));
  }
  return idCache.get(file);
};
const target = (from, ref) => {
  const path = ref.startsWith('/') ? join(DIST, ref) : join(dirname(from), ref);
  if (existsSync(path) && statSync(path).isFile()) return path;
  const index = join(path, 'index.html');
  return existsSync(index) ? index : null;
};

let checked = 0;
const broken = [];
for (const file of html) {
  const src = readFileSync(file, 'utf8');
  for (const [, ref] of src.matchAll(/\s(?:href|src)="([^"]+)"/g)) {
    if (/^(https?:|mailto:|tel:|data:|javascript:)/i.test(ref) || ref.startsWith('//')) continue;
    const [pathPart, frag] = ref.split('#');
    checked++;
    const dest = pathPart === '' ? file : target(file, decodeURI(pathPart.split('?')[0]));
    if (!dest) { broken.push(`${relative(DIST, file)} → ${ref} (missing)`); continue; }
    if (frag && dest.endsWith('.html') && !idsOf(dest).has(decodeURIComponent(frag))) {
      broken.push(`${relative(DIST, file)} → ${ref} (no #${frag})`);
    }
  }
}
if (broken.length) {
  console.error(`✗ ${broken.length} broken internal link(s) of ${checked}:`);
  broken.forEach((b) => console.error('  ' + b));
  process.exit(1);
}
console.log(`✓ ${checked} internal links across ${html.length} pages resolve`);
