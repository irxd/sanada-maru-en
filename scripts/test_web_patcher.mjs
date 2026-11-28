// Run the web patcher's code (docs/patcher/core.js, vcdiff.js, title.js) under Node against the local files:
// identify every original, apply every patch and check the SHA-1 of the result against the manifest.
//
//   node scripts/test_web_patcher.mjs [patches folder]      (default docs/patcher/patches)
//
// Needs Node 20+ (fs.openAsBlob gives a lazily read Blob, like a picked File in the browser). Reads:
//   decrypted/app/PCSG00954/<path>, decrypted/patch/PCSG00954/<path>   originals (game 1.00, update 1.05)
//   dump/eboot/{app,patch}/PCSG00954/eboot.bin.elf                     FAGDec eboots of 1.00 and 1.05
//   dump/app/PCSG00954/sce_sys/param.sfo                               for the title step
// Nothing is written: the patched output is only hashed.
import { openAsBlob } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const P = (rel) => new URL('file:///' + join(ROOT, 'docs/patcher', rel).replace(/\\/g, '/')).href;
const { identify, needed, patchFile } = await import(P('core.js'));
const { renameSfo, titleFileKind, EN, EN_SHORT } = await import(P('title.js'));

const pdir = resolve(process.argv[2] ?? join(ROOT, 'docs/patcher/patches'));
const manifest = JSON.parse(await readFile(join(pdir, 'manifest.json'), 'utf8'));
const TID = manifest.titleId;
let failed = 0;
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) failed++; };

function original(e) {
  if (e.group === 'eboot') return join(ROOT, 'dump/eboot', e.gameVersion === '1.00' ? 'app' : 'patch', TID, 'eboot.bin.elf');
  return join(ROOT, 'decrypted', e.group === 'update' ? 'patch' : 'app', TID, e.source.path);
}

// 1. every patch, on its original
for (const e of manifest.files) {
  const blob = await openAsBlob(original(e));
  const name = e.group === 'eboot' ? 'eboot.bin.elf' : e.source.name;
  const file = new File([blob], name);   // File over the lazy Blob: nothing is read yet
  if (e.group !== 'eboot') Object.defineProperty(file, 'webkitRelativePath', { value: `${TID}/${e.source.path}` });
  const t0 = Date.now();
  const id = await identify(file, manifest);
  check(id?.ok && id.entry === e, `${e.patch}: identified (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  const h = createHash('sha1');
  let size = 0;
  const sink = { write: async (b) => { h.update(b); size += b.length; }, close: async () => {}, abort: async () => {} };
  const patch = new Uint8Array(await readFile(join(pdir, e.patch)));
  const t1 = Date.now();
  await patchFile(file, e, patch, sink);
  const got = h.digest('hex');
  check(size === e.target.size && got === e.target.sha1,
    `${e.patch}: patched ${size.toLocaleString()} bytes (${((Date.now() - t1) / 1000).toFixed(1)} s)`);
}

// 2. which files each game version needs
check(needed(manifest, '1.00').every((e) => e.group !== 'update') && needed(manifest, '1.00').length > 0, 'needed(1.00): no update files');
check(needed(manifest, '1.05').filter((e) => e.group === 'eboot').length === 1, 'needed(1.05): one eboot');

// 3. a patched file and a wrong file are refused
const one = manifest.files.find((e) => e.group === 'movie');
const fake = new File([new Uint8Array(one.source.size)], one.source.name);
check(!(await identify(fake, manifest)).ok, 'a file of the right name and size but wrong content is refused');
check((await identify(new File([new Uint8Array(10)], 'readme.txt'), manifest)) === null, 'an unrelated file is ignored');

// 4. title: param.sfo gets the full and the short name
const sfo = new Uint8Array(await readFile(join(ROOT, 'dump/app', TID, 'sce_sys/param.sfo')));
check(titleFileKind(sfo) === 'sfo', 'param.sfo recognised');
const r = renameSfo(sfo);
const text = new TextDecoder().decode(r.bytes);
check(r.changed && text.includes(EN + '\0') && text.includes(EN_SHORT + '\0'), 'param.sfo renamed (full and short name)');
check(!renameSfo(r.bytes).changed, 'renaming twice changes nothing');

console.log(failed ? `${failed} check(s) FAILED` : 'all checks passed');
process.exit(failed ? 1 : 0);
