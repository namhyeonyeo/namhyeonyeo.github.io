#!/usr/bin/env node
/**
 * Public-repo guard. This repository publishes sanitized production evidence,
 * so the cheapest failure to prevent is an identifier slipping back in.
 *
 *   node scripts/check-sensitive.mjs
 *
 * Scans every tracked text file for:
 *   - private keys, kubeconfig credentials, bearer/JWT tokens, literal passwords
 *   - customer identifiers (SENSITIVE_TERMS secret / untracked .sensitive-terms)
 *   - IPv4 addresses outside the documentation ranges (RFC 5737), loopback,
 *     unspecified and netmasks — real addresses must be replaced with
 *     192.0.2.x / 198.51.100.x / 203.0.113.x before commit.
 * A line can opt out with the marker `sensitive-check: allow` and a reason.
 */
import { execSync } from 'node:child_process';
import { readFileSync, existsSync } from 'node:fs';

const files = execSync('git ls-files -z', { encoding: 'utf8' }).split('\0').filter(Boolean)
  .filter((f) => !/\.(png|jpe?g|gif|ico|woff2?|pdf)$/i.test(f) && f !== 'scripts/check-sensitive.mjs' && f !== '.sensitive-terms');

// Customer identifiers can't be listed in a public repo without leaking them,
// so they come from the SENSITIVE_TERMS secret in CI and from an untracked
// .sensitive-terms file locally (one term per line, case-insensitive).
const termSource = [
  process.env.SENSITIVE_TERMS || '',
  existsSync('.sensitive-terms') ? readFileSync('.sensitive-terms', 'utf8') : '',
].join('\n');
const terms = [...new Set(termSource.split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#')))];
if (!terms.length) console.warn('⚠ no customer terms configured (SENSITIVE_TERMS / .sensitive-terms) — identifier rule skipped');

const RULES = [
  ['private key', /-----BEGIN [A-Z ]*PRIVATE KEY-----/],
  ['kubeconfig credential', /(client-key-data|client-certificate-data|certificate-authority-data):\s*[A-Za-z0-9+/=]{40,}/],
  ['JWT / bearer token', /\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\./],
  ['GitHub / cloud token', /\b(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[0-9A-Z]{16})\b/],
  // literal password values; ${VAR}, <placeholder>, REDACTED and empty are fine
  ['literal password', /\b(password|passwd|pwd)\s*[:=]\s*["']?(?!\$\{|\$\(|<|REDACTED|redacted|\*{3,}|["']?\s*$)[^\s"'#]{4,}/i],
  ...terms.map((t) => [`customer identifier "${t}"`, new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i')]),
];

const ALLOWED_IP = (ip) => {
  const o = ip.split('.').map(Number);
  if (o.some((n) => n > 255)) return true; // version strings like 1.29.300.1
  return (o[0] === 192 && o[1] === 0 && o[2] === 2)
    || (o[0] === 198 && o[1] === 51 && o[2] === 100)
    || (o[0] === 203 && o[1] === 0 && o[2] === 113)
    || o[0] === 127 || ip === '0.0.0.0' || o[0] === 255;
};

const hits = [];
for (const f of files) {
  let text;
  try { text = readFileSync(f, 'utf8'); } catch { continue; }
  if (text.includes('\0')) continue;
  text.split('\n').forEach((line, i) => {
    if (line.includes('sensitive-check: allow')) return;
    for (const [name, re] of RULES) if (re.test(line)) hits.push(`${f}:${i + 1}  ${name}`);
    for (const [ip] of line.matchAll(/(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])/g)) {
      if (!ALLOWED_IP(ip)) hits.push(`${f}:${i + 1}  non-documentation IPv4 ${ip}`);
    }
  });
}
if (hits.length) {
  console.error(`✗ ${hits.length} potential sensitive value(s):`);
  hits.forEach((h) => console.error('  ' + h));
  process.exit(1);
}
console.log(`✓ ${files.length} tracked files clean (${RULES.length} rules + IPv4 ranges)`);
