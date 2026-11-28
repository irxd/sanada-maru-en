// Page code for the web patcher: file picking, status, progress and saving. Logic lives in core.js.
import { identify, needed, patchFile, PatchError } from './core.js';
import { makeZip, crc32 } from './zip.js';
import { titleFileKind, renameSfo, renameAppDb, loadSqlJs, TitleError, EN } from './title.js';

const $ = (s) => document.querySelector(s);
// rows: the eboot, LINKDATA_1ST.BIN, the movies and the update files (1.05 only), by manifest group
const GROUPS = ['eboot', 'data', 'movie', 'update'];
const state = { manifest: null, found: {}, bad: {}, checking: 0, busy: false, done: false };
const canPickFolder = 'showDirectoryPicker' in window;
const mb = (n) => (n < 10485760 ? (n / 1048576).toFixed(1) : Math.round(n / 1048576)) + ' MB';

const version = () => state.found.eboot?.entry.gameVersion ?? null;
const inGroup = (g) => Object.values(state.found).filter((j) => j.entry.group === g);
const wanted = (g) => state.manifest.files.filter((f) => f.group === g
  && (f.gameVersion === null || !version() || f.gameVersion === version()));

async function init() {
  try {
    const r = await fetch('patcher/patches/manifest.json', { cache: 'no-cache' });
    if (!r.ok) throw new Error(r.status);
    state.manifest = await r.json();
    $('#patch-version').textContent = 'v' + state.manifest.version;
  } catch {
    showError('Could not load the patch files. Reload the page to try again.');
    return;
  }
  $('[data-slot="eboot"]').addEventListener('click', () => $('#files').click());
  for (const g of ['data', 'movie', 'update']) $(`[data-slot="${g}"]`).addEventListener('click', () => $('#dir').click());
  $('#files').addEventListener('change', (e) => addFiles(e.target.files));
  $('#dir').addEventListener('change', (e) => addFiles(e.target.files));
  $('#title-pick').addEventListener('click', () => $('#title-file').click());
  $('#title-file').addEventListener('change', (e) => { if (e.target.files[0]) renameTitle(e.target.files[0]); e.target.value = ''; });
  const drop = $('#drop');
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', (e) => { if (!drop.contains(e.relatedTarget)) drop.classList.remove('over'); });
  drop.addEventListener('drop', async (e) => {
    e.preventDefault();
    drop.classList.remove('over');
    addFiles(await droppedFiles(e.dataTransfer));
  });
  $('#patch').addEventListener('click', run);
  $('#zip').addEventListener('change', render);
  if (!canPickFolder) {                          // Firefox / Safari: zip only
    $('#zip').checked = true;
    $('#zip').disabled = true;
  }
  render();
}

// files of dropped folders too (with their path, like a picked folder's webkitRelativePath)
async function droppedFiles(dt) {
  const entries = [...dt.items].map((i) => i.webkitGetAsEntry?.()).filter(Boolean);
  if (!entries.length) return [...dt.files];
  const out = [];
  const walk = async (en) => {
    if (en.isFile) {
      const f = await new Promise((ok, no) => en.file(ok, no));
      Object.defineProperty(f, 'webkitRelativePath', { value: en.fullPath.replace(/^\//, '') });
      out.push(f);
    } else if (en.isDirectory) {
      const reader = en.createReader();
      for (;;) {
        const batch = await new Promise((ok, no) => reader.readEntries(ok, no));
        if (!batch.length) break;
        for (const c of batch) await walk(c);
      }
    }
  };
  for (const en of entries) await walk(en);
  return out;
}

async function addFiles(list) {
  if (state.busy) return;
  hideError();
  state.done = false;
  const files = [...list].filter((f) => /\.(bin|elf|mp4)$/i.test(f.name) || /eboot/i.test(f.name));
  state.checking += files.length;
  render();
  for (const file of files) {
    let id = null;
    try { id = await identify(file, state.manifest); } catch (err) { console.error(err); }
    state.checking--;
    if (!id) { render(); continue; }                 // another game file in a picked folder: not needed
    if (id.ok) {
      const key = id.entry.group === 'eboot' ? 'eboot' : id.entry.patch;
      state.found[key] = { file, entry: id.entry };
      delete state.bad[id.group];
    } else if (!(id.group === 'eboot' && state.found.eboot)) {   // keep a good eboot chosen before
      state.bad[id.group] = `${file.name}: ${id.message}`;
      showError(state.bad[id.group]);
    }
    render();
  }
  $('#files').value = '';
  $('#dir').value = '';
}

function jobs() {
  const v = version();
  return Object.values(state.found).filter((j) => (j.entry.gameVersion ?? v) === v || !v);
}

function render() {
  const v = version();
  for (const g of GROUPS) {
    const el = $(`[data-slot="${g}"]`);
    const want = wanted(g), have = inGroup(g).filter((j) => want.includes(j.entry));
    const complete = want.length > 0 && have.length === want.length;
    el.hidden = g === 'update' && v === '1.00';
    el.classList.toggle('ok', g === 'eboot' ? !!state.found.eboot : complete);
    el.classList.toggle('bad', !!state.bad[g] && !have.length);
    el.disabled = state.busy;
    const small = el.querySelector('small'), meta = el.querySelector('.meta');
    if (g === 'eboot') {
      small.textContent = state.found.eboot ? `Game version ${v}` : state.bad.eboot ? 'Not usable, see above'
        : 'Required: FAGDec "DECRYPT (ELF)" of your eboot';
      meta.textContent = state.found.eboot ? mb(state.found.eboot.file.size) : 'Choose';
    } else {
      const hint = { data: 'From the game folder: Data/', movie: 'From the game folder: MOVIE/',
        update: v ? 'From the update folder (1.05): Data/_ForPatch/' : 'Update 1.05 only: Data/_ForPatch/' }[g];
      small.textContent = have.length ? `${have.length} of ${want.length} file${want.length > 1 ? 's' : ''}` : hint;
      meta.textContent = have.length ? mb(have.reduce((n, j) => n + j.file.size, 0)) : 'Choose folder';
    }
  }
  const zip = $('#zip').checked;
  const js = jobs();
  const all = v ? needed(state.manifest, v) : [];
  const missing = all.filter((e) => !js.some((j) => j.entry === e));
  const ready = js.length > 0 && !state.checking && !!state.found.eboot;
  const outSize = js.reduce((n, j) => n + j.entry.target.size, 0);
  $('#zip-note').textContent = !canPickFolder ? 'Saving to a folder needs Chrome or Edge'
    : !zip ? 'Off: save straight into a folder you pick' : `On: one ${js.length ? `~${mb(outSize)} ` : ''}zip to unzip yourself`;
  $('#zip').disabled = state.busy || !canPickFolder;
  $('#unzip-hint').hidden = !zip;
  $('#partial').hidden = !(ready && missing.length);
  $('#partial-names').textContent = missing.length
    ? `${missing.length} file${missing.length > 1 ? 's are' : ' is'} missing: ` +
      missing.slice(0, 4).map((e) => e.source.path).join(', ') + (missing.length > 4 ? ', …' : '') : '';
  $('#patch').disabled = !ready || state.busy;
  if (!state.busy && !state.done) {
    const where = zip ? 'Creates a zip with the rePatch folder' : 'You\'ll pick where to save it';
    if (state.checking) setStatus('Checking files…', `${state.checking} to go`);
    else if (!state.found.eboot) setStatus('Choose your files', 'eboot.bin.elf first, then the game folder');
    else if (!js.length) setStatus('Choose the game folder', 'and the update folder for 1.05');
    else if (missing.length) setStatus(`Ready to patch ${js.length} of ${all.length} files`, where);
    else setStatus('Ready to patch', where);
  }
}

function setStatus(title, sub) { $('#status').textContent = title; $('#status-sub').textContent = sub; }
function setBar(f) { $('#bar').hidden = f == null; $('#bar i').style.width = `${Math.round((f ?? 0) * 100)}%`; }

async function run() {
  hideError();
  const mode = $('#zip').checked ? 'zip' : 'folder';
  const list = jobs();
  const total = list.reduce((n, j) => n + j.entry.target.size, 0);
  let doneBefore = 0;
  state.busy = true; state.done = false;
  $('#done').hidden = true;
  render();
  try {
    let root = null;
    if (mode === 'folder') {
      setStatus('Pick a folder', 'The rePatch folder is created inside it');
      root = await window.showDirectoryPicker({ id: 'sanada-repatch', mode: 'readwrite' });
    }
    setBar(0);
    const zipEntries = [];
    for (const job of list) {
      const { entry } = job;
      const patch = new Uint8Array(await (await fetch('patcher/patches/' + entry.patch)).arrayBuffer());
      const sink = mode === 'folder' ? await folderSink(root, entry.target.path) : zipSink(entry.target.path, zipEntries);
      await patchFile(job.file, entry, patch, sink, (n) => {
        const f = (doneBefore + n) / total;
        setBar(f);
        setStatus(`Patching… ${Math.floor(f * 100)}%`, entry.source.name);
      });
      doneBefore += entry.target.size;
    }
    if (mode === 'zip') {
      setStatus('Preparing the zip…', 'Almost done');
      const blob = makeZip(zipEntries);
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `rePatch-${state.manifest.titleId}-english-v${state.manifest.version}.zip`;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
      setStatus('Done', 'Your browser is saving the zip');
    } else {
      setStatus('Done', `Saved into "${root.name}"`);
    }
    setBar(1);
    state.done = true;
    $('#done').hidden = false;
  } catch (err) {
    setBar(null);
    if (err?.name === 'AbortError') setStatus('Cancelled', 'Nothing was saved');
    else {
      setStatus('Patching failed', 'See the message above');
      showError(err instanceof PatchError ? err.message : `Something went wrong: ${err?.message ?? err}`);
      if (!(err instanceof PatchError)) console.error(err);
    }
    state.done = true;
  } finally {
    state.busy = false;
    render();
  }
}

async function folderSink(root, path) {
  const parts = path.split('/');
  let dir = root;
  for (const p of parts.slice(0, -1)) dir = await dir.getDirectoryHandle(p, { create: true });
  const fh = await dir.getFileHandle(parts.at(-1), { create: true });
  const w = await fh.createWritable();
  return { write: (b) => w.write(b), close: () => w.close(), abort: () => w.abort().catch(() => {}) };
}

function zipSink(path, entries) {
  const e = { path, parts: [], size: 0, crc: 0 };
  return {
    write: async (b) => { e.parts.push(new Blob([b])); e.crc = crc32(e.crc, b); e.size += b.length; },
    close: async () => { entries.push(e); },
    abort: async () => {},
  };
}

// Optional English game name: app.db (real Vita) or param.sfo (Vita3K) in, the changed file saved back out.
async function renameTitle(file) {
  const note = $('#title-note'), meta = $('#title-meta');
  hideError();
  note.textContent = 'Working…';
  try {
    const bytes = new Uint8Array(await file.arrayBuffer());
    const kind = titleFileKind(bytes);
    if (!kind) throw new TitleError(`${file.name} is not app.db or param.sfo.`);
    const r = kind === 'sfo' ? renameSfo(bytes) : renameAppDb(await loadSqlJs(), bytes);
    if (!r.changed) {
      note.textContent = `Nothing to change: the name is already "${EN}".`;
      meta.textContent = 'Choose';
      return;
    }
    const name = kind === 'sfo' ? 'param.sfo' : 'app.db';
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([r.bytes], { type: 'application/octet-stream' }));
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
    note.textContent = kind === 'sfo'
      ? 'Saved param.sfo: put it back in sce_sys/ and restart Vita3K.'
      : 'Saved app.db: copy it back to ur0:shell/db/ and restart the Vita.';
    meta.textContent = 'Done';
  } catch (err) {
    note.textContent = 'Not changed';
    meta.textContent = 'Choose';
    showError(err instanceof TitleError ? err.message : `Something went wrong: ${err?.message ?? err}`);
    if (!(err instanceof TitleError)) console.error(err);
  }
}

function showError(msg) { $('#error').textContent = msg; $('#error-card').hidden = false; }
function hideError() { $('#error-card').hidden = true; }

init();
