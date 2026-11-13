// Plan-driven disk code-window decoder for any of the shipped modules.
//
// Reads .tooling/r1-code-window-generic/plan.json:
//   { "module": "Game.dll",
//     "out": "docs/reverse-client/<dir>",
//     "windows": [ { "id": "...", "rva": "0x...", "length": 123 } ] }
// Each window is decoded by dumpbin from a synthetic PE built in a temp dir.
// Read-only: the original artifact is opened O_RDONLY and never handed to the
// tool; nothing is executed; no callee is followed.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const self = fileURLToPath(import.meta.url), root = path.resolve(path.dirname(self), '../..');
assert.equal(root.toLowerCase(), 'c:\\users\\zhuzi\\documents\\grim-dynasty');

const tool = 'D:/Microsoft Visual Studio/2022/BuildTools/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64/dumpbin.exe';
const planPath = path.join(root, '.tooling/r1-code-window-generic/plan.json');
const temp = path.join(root, '.tooling/r1-code-window-generic-temp');
const base = 0x180000000n;
const MAX_WINDOWS = 6, MAX_LENGTH = 512;
const hash = b => createHash('sha256').update(b).digest('hex'), hex = n => '0x' + n.toString(16);

function normal(p, file = false) {
  let first = true;
  for (let c = path.resolve(p);;) {
    const s = fs.lstatSync(c); assert(!s.isSymbolicLink(), 'Redirected path refused');
    assert(first && file ? s.isFile() : s.isDirectory());
    assert.equal(fs.realpathSync.native(c).toLowerCase(), c.toLowerCase(), 'Redirected ancestor refused');
    const parent = path.dirname(c); if (parent === c) return; c = parent; first = false;
  }
}
function absent(p) { try { fs.lstatSync(p); } catch (e) { if (e.code === 'ENOENT') return; throw e; } assert.fail('Existing output preserved: ' + p); }

const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
const moduleName = plan.module || 'Engine.dll';
const original = 'D:/Steam/steamapps/common/Grim Dawn/x64/' + moduleName;
normal(original, true);
const raw = fs.readFileSync(original);
const originalHash = hash(raw);

// parse PE headers manually so we can map RVA -> file offset
const peOff = raw.readUInt32LE(0x3c);
const nSections = raw.readUInt16LE(peOff + 6);
const sizeOpt = raw.readUInt16LE(peOff + 20);
const optOff = peOff + 24;
const imageBase = Number(raw.readBigUInt64LE(optOff + 24));
const sections = [];
for (let i = 0; i < nSections; i++) {
  const o = optOff + sizeOpt + i * 40;
  const name = raw.subarray(o, o + 8).toString('ascii').replace(/\0.*$/, '');
  const vs = raw.readUInt32LE(o + 8), rva = raw.readUInt32LE(o + 12);
  const rs = raw.readUInt32LE(o + 16), file = raw.readUInt32LE(o + 20);
  sections.push({name, vs, rva, rs, file});
}
function rvaToOffset(rva) {
  for (const s of sections) {
    if (rva >= s.rva && rva < s.rva + Math.max(s.vs, s.rs)) return s.file + (rva - s.rva);
  }
  return null;
}

assert.ok(Array.isArray(plan.windows) && plan.windows.length > 0 && plan.windows.length <= MAX_WINDOWS,
  '1..' + MAX_WINDOWS + ' windows');

const outDir = path.join(root, plan.out);
fs.mkdirSync(outDir, {recursive: true});
const results = {schema: 'grim-dynasty-r1-code-window-generic-v1', module: moduleName,
  moduleSize: raw.length, moduleSha256: originalHash, out: plan.out, windows: [], failures: []};

for (const w of plan.windows) {
  const rva = Number(BigInt(w.rva));
  const length = w.length;
  assert.ok(Number.isInteger(length) && length > 0 && length <= MAX_LENGTH, 'bad length ' + length);
  const off = rvaToOffset(rva);
  assert.ok(off !== null, 'rva not mapped: ' + w.rva);
  const bytes = raw.subarray(off, off + length);
  assert.equal(bytes.length, length, 'short window');
  // build a synthetic PE that contains only those bytes at a known RVA
  const winDir = path.join(temp, w.id);
  fs.rmSync(winDir, {recursive: true, force: true});
  fs.mkdirSync(winDir, {recursive: true});
  const synthRva = 0x1000;
  const headers = Buffer.alloc(0x600);
  headers.write('MZ', 0);
  headers.writeUInt32LE(0x80, 0x3c);
  headers.write('PE\0\0', 0x80);
  headers.writeUInt16LE(0x8664, 0x84);             // machine x64
  headers.writeUInt16LE(1, 0x86);                  // 1 section
  headers.writeUInt16LE(0x00f0, 0x94);             // SizeOfOptionalHeader (PE32+ standard)
  headers.writeUInt16LE(0x0022, 0x96);             // executable | large address aware
  const so = 0x98;
  headers.writeUInt16LE(0x20b, so);                // PE32+
  headers.writeUInt32LE(bytes.length, so + 16);    // SizeOfCode
  headers.writeBigUInt64LE(BigInt(base), so + 24); // ImageBase
  headers.writeUInt32LE(0x1000, so + 32);          // SectionAlignment
  headers.writeUInt32LE(0x200, so + 36);           // FileAlignment
  headers.writeUInt32LE(0x3000, so + 56);           // SizeOfImage
  headers.writeUInt32LE(0x600, so + 60);           // SizeOfHeaders
  headers.writeUInt16LE(0x0022, so + 68);          // Characteristics
  const sec = 0x98 + 0x00f0;   // section table follows the PE32+ optional header
  headers.write('.text\0\0\0', sec);
  headers.writeUInt32LE(bytes.length, sec + 8);    // VirtualSize
  headers.writeUInt32LE(synthRva, sec + 12);       // VirtualAddress
  headers.writeUInt32LE(Math.ceil(bytes.length / 0x200) * 0x200, sec + 16);
  headers.writeUInt32LE(0x600, sec + 20);   // PointerToRawData
  headers.writeUInt32LE(0x60000020, sec + 36);     // code | execute | read
  const body = Buffer.alloc(Math.ceil(bytes.length / 0x200) * 0x200);
  bytes.copy(body, 0);
  const pe = Buffer.concat([headers, body]);
  const pePath = path.join(winDir, 'win.exe');
  fs.writeFileSync(pePath, pe);
  const r = spawnSync(tool, ['/nologo', '/disasm', '/section:.text', pePath], {encoding: 'utf8'});
  assert.equal(r.status, 0, 'dumpbin failed: ' + (r.stderr || ''));
  const rows = [];
  const seen = new Set();
  for (const line of r.stdout.split(/\r?\n/)) {
    const m = line.match(/^\s+([0-9A-F]{16}):\s+((?:[0-9A-F]{2}\s+)+)\s*([a-z].*)$/);
    if (!m) continue;
    const synthAddr = BigInt('0x' + m[1]);
    const delta = synthAddr - (BigInt(base) + BigInt(synthRva));
    if (delta < 0n || delta >= BigInt(bytes.length)) continue;
    const addr = BigInt(base) + BigInt(rva) + delta;
    if (seen.has(addr.toString())) continue;
    seen.add(addr.toString());
    rows.push({address: hex(addr), instruction: m[3].trim()});
  }
  rows.sort((a, b) => (BigInt(a.address) < BigInt(b.address) ? -1 : 1));
  results.windows.push({id: w.id, rva: hex(BigInt(rva)), length, rows: rows.length, instructions: rows});
}

fs.writeFileSync(path.join(outDir, 'inspection.json'), JSON.stringify(results, null, 1));
console.log(JSON.stringify({status: 'decoded', module: moduleName,
  windows: results.windows.map(w => ({id: w.id, rows: w.rows}))}));
