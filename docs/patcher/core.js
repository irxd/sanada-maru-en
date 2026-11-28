// Patcher logic without any page code, so it runs the same in the browser and in Node (for testing).
// Files are Blob/File objects (with .name; a picked folder's files also have .webkitRelativePath).

import { applyPatch, PatchError } from './vcdiff.js';

const ELF = [0x7f, 0x45, 0x4c, 0x46];          // decrypted eboot (FAGDec "DECRYPT (ELF)")
const SELF = [0x53, 0x43, 0x45, 0x00];         // "SCE\0": eboot.bin as a SELF (encrypted, or not converted to ELF)
const HASH_LIMIT = 64 << 20;                   // SHA-1 check up to 64 MB; LINKDATA_1ST.BIN is checked while patching

export { PatchError };

const startsWith = (head, magic) => magic.every((b, i) => head[i] === b);
const lower = (s) => s.toLowerCase();

export async function sha1(blob) {
  const d = await crypto.subtle.digest('SHA-1', await blob.arrayBuffer());
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/**
 * Work out what a file is. Returns { entry, ok, message, group } (entry: the manifest entry the file is the
 * source for) or null for a file this patcher doesn't use (other game files in a picked folder).
 */
export async function identify(file, manifest) {
  const files = manifest.files;
  const head = new Uint8Array(await file.slice(0, 16).arrayBuffer());
  const eboots = files.filter((f) => f.group === 'eboot');

  if (startsWith(head, ELF) && file.size <= HASH_LIMIT) {
    const h = await sha1(file);
    const e = eboots.find((f) => f.source.sha1 === h);
    if (e) return { group: 'eboot', entry: e, ok: true, message: `Decrypted eboot, game version ${e.gameVersion}.` };
    return { group: 'eboot', ok: false, message: 'Unknown eboot (supported: game version ' +
      eboots.map((f) => f.gameVersion).join(' or ') + '). Make sure it is the original eboot of PCSG00954, ' +
      `decrypted with FAGDec. (SHA-1 ${h})` };
  }
  if (startsWith(head, SELF) && /eboot/i.test(file.name))
    return { group: 'eboot', ok: false, message: 'This eboot.bin is encrypted (or already patched). Decrypt the ' +
      'original with FAGDec using START DECRYPT (ELF) and choose the eboot.bin.elf it writes.' };

  const named = files.filter((f) => f.group !== 'eboot' && lower(f.source.name) === lower(file.name));
  if (!named.length) return null;
  // the same name can't occur twice in this game's set, but prefer the entry whose path matches the folder path
  const rel = lower(file.webkitRelativePath || file.name);
  const e = named.find((f) => rel.endsWith(lower(f.source.path))) ?? named[0];
  if (file.size === e.target.size && file.size !== e.source.size)
    return { group: e.group, ok: false, message: `${file.name} is already patched. Use the original file.` };
  if (file.size !== e.source.size)
    return { group: e.group, ok: false, message: `${file.name} does not match the original (different size). ` +
      'Copy it decrypted (VitaShell: Open decrypted, over FTP).' };
  if (file.size <= HASH_LIMIT) {
    const h = await sha1(file);
    if (h === e.target.sha1) return { group: e.group, ok: false, message: `${file.name} is already patched.` };
    if (h !== e.source.sha1) return { group: e.group, ok: false, message: `${file.name} does not match the ` +
      'original (still encrypted, modified, or from another version).' };
  }
  return { group: e.group, entry: e, ok: true, message: 'Original file.' };
}

/** The entries needed for a game version (the update files only for 1.05). */
export function needed(manifest, version) {
  return manifest.files.filter((f) => f.gameVersion === null || f.gameVersion === version);
}

/**
 * Patch one file. `sink` gets the output: { write(Uint8Array): Promise, close(): Promise, abort(): Promise }.
 * onProgress(bytesDoneForThisFile). Throws PatchError with a readable message if the source doesn't match.
 */
export async function patchFile(file, entry, patchBytes, sink, onProgress) {
  const readSource = async (pos, len) => new Uint8Array(await file.slice(pos, pos + len).arrayBuffer());
  try {
    const size = await applyPatch(patchBytes, readSource, (w) => sink.write(w), onProgress);
    if (size !== entry.target.size) throw new PatchError('patched size is wrong');
    await sink.close();
  } catch (err) {
    await sink.abort?.();
    if (err instanceof PatchError && /checksum mismatch|too short/.test(err.message))
      throw new PatchError(`${entry.source.name} doesn't match this patch. Make sure it is the original, decrypted ` +
        `file${entry.gameVersion ? ` for game version ${entry.gameVersion}` : ''} and not already patched.`);
    throw err;
  }
}
