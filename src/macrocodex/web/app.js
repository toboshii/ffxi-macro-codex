/* Macro emulator UI. Loads /api/codex (the books as `push` would place them)
 * and emulates the FFXI gamepad macro palette (01 §2):
 *   LT held = Ctrl palette, RT held = Alt palette; while held the d-pad moves
 *   (left/right = slot, up/down = set) and confirm fires the macro.
 * Game behaviour that the spec doesn't pin down (action-lock times, messages)
 * is approximate and kept in the constants below. */
'use strict';

// --- assumptions ------------------------------------------------------------

// Seconds the character is busy after each action. A second action inside the
// lock fails, as in game, which shows whether a macro's <wait n> is long enough.
const LOCK = { ja: 0.8, ws: 2.0, ra: 2.5, item: 2.0, ma: 2.5 };
const EQUIP_DELAY = 10;         // enchanted gear (Warp Ring...) is usable this long after /equip
const AUTO_ATTACK_EVERY = 3.2;  // seconds between swings while engaged
const RESPAWN = 20;             // seconds before a defeated mob returns
const REPEAT_DELAY = 380, REPEAT_EVERY = 110;  // d-pad auto-repeat, ms
const TRIGGER_ON = 0.5, TRIGGER_OFF = 0.3;     // analog trigger hysteresis

const DEFAULTS = {
  v: 2, confirm: 'A', cursorMemory: true, cursorWrap: true, showPalette: 'held', paletteRows: 'both', speed: 1,
  repeat: true, sound: true, tpRule: false, playerName: 'Adventurer', plan: '',
};
const SETTINGS_KEY = 'ffxi-macro-emulator';

// --- small helpers ----------------------------------------------------------

const $ = (s) => document.querySelector(s);
/** Escape text, then show auto-translate codes as their name (or hex) and icons as small tags. */
const fmt = (s) => esc(s)
  .replace(/&lt;at:([0-9A-Fa-f]{8})(?:\|(.*?))?&gt;/g, (m, hex, name) =>
    name ? `<span class="at" title="${hex}">${name}</span>` : `<span class="at hex">${hex}</span>`)
  .replace(/&lt;ico:([A-Za-z0-9]+)&gt;/g, '<span class="ico">$1</span>');
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const now = () => performance.now();
const rand = (a, b) => a + Math.floor(Math.random() * (b - a + 1));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const wrap = (v, n) => ((v % n) + n) % n;
const slotKey = (i) => (i === 9 ? '0' : String(i + 1));

function loadSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}');
    // v1 saved every setting, so its old cursor default would stick: the game keeps
    // each bar's cursor where it was, which is now the default.
    if (!saved.v) delete saved.cursorMemory;
    return Object.assign({}, DEFAULTS, saved, { v: DEFAULTS.v });
  }
  catch (e) { return Object.assign({}, DEFAULTS); }
}
function saveSettings() {
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (e) { /* private mode */ }
}
let settings = loadSettings();

// --- world ------------------------------------------------------------------

function makeWorld() {
  const me = { id: 'me', name: settings.playerName, kind: 'me', job: 'THF', hp: 1180, maxhp: 1180, mp: 0, maxmp: 0, tp: 400 };
  const party = [
    me,
    { id: 'p1', name: 'Kaelin', kind: 'party', job: 'WHM', hpp: 100, mpp: 86, tp: 120 },
    { id: 'p2', name: 'Brontes', kind: 'party', job: 'WAR', hpp: 74, mpp: 0, tp: 1650 },
    { id: 'p3', name: 'Mimiru', kind: 'party', job: 'BLM', hpp: 100, mpp: 61, tp: 0 },
    { id: 'p4', name: 'Tavish', kind: 'party', job: 'RDM', hpp: 92, mpp: 77, tp: 340 },
    { id: 'p5', name: 'Odessa', kind: 'party', job: 'PLD', hpp: 88, mpp: 54, tp: 960 },
  ];
  const others = [
    { id: 'm1', name: 'Goblin Pathfinder', kind: 'mob', dist: 6.2, hpp: 82, claim: 'party', check: 'a decent challenge' },
    { id: 'm2', name: 'Goblin Mugger', kind: 'mob', dist: 14.8, hpp: 100, claim: null, check: 'an easy prey' },
    { id: 'm3', name: 'Forest Hare', kind: 'mob', dist: 19.5, hpp: 100, claim: null, check: 'too weak to be worthwhile' },
    { id: 'm4', name: 'Goblin Smithy', kind: 'mob', dist: 24.1, hpp: 63, claim: 'other', check: 'even match' },
    { id: 'c1', name: 'Rhaelle', kind: 'pc', dist: 9.4, job: 'SCH' },
    { id: 'c2', name: 'Dunstan', kind: 'pc', dist: 17.0, job: 'DRG' },
    { id: 'n1', name: 'Home Point #2', kind: 'npc', dist: 21.3 },
    { id: 'n2', name: 'Survival Guide', kind: 'npc', dist: 27.8 },
  ];
  for (const p of party) { p.dist = p.id === 'me' ? 0 : rand(3, 11) + 0.4; p.alive = true; }
  for (const o of others) o.alive = true;
  return { me, party, others };
}

let world = makeWorld();
const ent = (id) => world.party.find((e) => e.id === id) || world.others.find((e) => e.id === id) || null;
const allEntities = () => world.party.concat(world.others);
const hppOf = (e) => (e.kind === 'me' ? Math.round((e.hp / e.maxhp) * 100) : e.hpp);
const theName = (e) => (e.kind === 'mob' ? `the ${e.name}` : e.name);
const TheName = (e) => (e.kind === 'mob' ? `The ${e.name}` : e.name);

// --- state ------------------------------------------------------------------

let codex = null;     // /api/codex payload
const state = {
  book: 1, set: 1,
  palette: null,               // 'ctrl' | 'alt' | null
  cursor: { ctrl: 0, alt: 0 },
  target: null, lockon: false, engaged: false,
  busyUntil: 0, busyLabel: '',
  equipset: null, equipped: {}, mounted: false, resting: false, following: null,
  lastTell: null, vote: null,
  run: null,                    // running macro
  sub: null,                    // sub-target selection
  overlay: null,                // {kind, ...}
  lastFired: null,              // {row, i} for the inspector after the palette closes
  stats: { open: 0, moves: 0, last: null, fires: 0, totalMoves: 0, uses: {} },
};
let runSeq = 0;

// --- chat log ---------------------------------------------------------------

const chatLines = [];
function log(text, cls = 'sys') {
  const d = new Date();
  const ts = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}:${String(d.getSeconds()).padStart(2, '0')}`;
  chatLines.push({ ts, text, cls });
  if (chatLines.length > 120) chatLines.shift();
  renderChat();
}
const note = (text) => log(text, 'note');
const fail = (text) => log(text, 'fail');

// --- sound ------------------------------------------------------------------

let audio = null;
function beep(freq = 660, ms = 70, vol = 0.05, type = 'square') {
  if (!settings.sound) return;
  try {
    audio = audio || new (window.AudioContext || window.webkitAudioContext)();
    const o = audio.createOscillator(), g = audio.createGain();
    o.type = type; o.frequency.value = freq; g.gain.value = vol;
    o.connect(g); g.connect(audio.destination);
    o.start(); o.stop(audio.currentTime + ms / 1000);
  } catch (e) { /* no audio */ }
}
const sfx = {
  move: () => beep(880, 25, 0.025),
  set: () => beep(560, 45, 0.03),
  fire: () => beep(990, 60, 0.04),
  cancel: () => beep(300, 70, 0.035),
  fail: () => beep(180, 120, 0.04, 'sawtooth'),
  call: () => { beep(1320, 90, 0.05, 'sine'); setTimeout(() => beep(1760, 140, 0.05, 'sine'), 110); },
};

// --- codex access -------------------------------------------------------------

function bookData(n = state.book) { return codex && codex.books[String(n)]; }
function setData(book = state.book, set = state.set) {
  const b = bookData(book);
  return b ? b.sets[String(set)] || null : null;
}
function macroAt(row, i, book = state.book, set = state.set) {
  const s = setData(book, set);
  return s && s[row] ? s[row][i] : null;
}
function bookLabel(n) {
  const l = codex && codex.labels[String(n)];
  return l || 'Spare';
}

// --- input ------------------------------------------------------------------
// Logical buttons. Gamepad, keyboard and touch all feed the same handlers.

const BUTTONS = ['confirm', 'cancel', 'x', 'y', 'lb', 'rb', 'lt', 'rt', 'back', 'start', 'ls', 'rs', 'up', 'down', 'left', 'right'];
const DIRS = new Set(['up', 'down', 'left', 'right']);
const kb = {};                 // logical buttons held on the keyboard
const prev = {};               // last merged state
const repeatAt = {};           // next auto-repeat time per direction
const trig = { lt: false, rt: false };
let padInfo = '';

function readPads() {
  const out = {};
  const pads = navigator.getGamepads ? Array.from(navigator.getGamepads()).filter(Boolean) : [];
  padInfo = pads.length ? pads[0].id.replace(/\s*\(.*?\)\s*/g, ' ').trim() + (pads[0].mapping === 'standard' ? '' : ' (raw)') : '';
  for (const p of pads) {
    const b = (i) => !!(p.buttons[i] && p.buttons[i].pressed);
    const bv = (i) => (p.buttons[i] ? p.buttons[i].value : 0);
    const ax = (i) => (p.axes[i] === undefined ? 0 : p.axes[i]);
    let raw;
    if (p.mapping === 'standard') {
      raw = { a: b(0), b: b(1), x: b(2), y: b(3), lb: b(4), rb: b(5), ltv: Math.max(bv(6), b(6) ? 1 : 0), rtv: Math.max(bv(7), b(7) ? 1 : 0),
        back: b(8), start: b(9), ls: b(10), rs: b(11), up: b(12), down: b(13), left: b(14), right: b(15) };
    } else {
      // Linux evdev order (xpad / Steam virtual pad) when the browser has no mapping.
      raw = { a: b(0), b: b(1), x: b(2), y: b(3), lb: b(4), rb: b(5), ltv: (ax(2) + 1) / 2, rtv: (ax(5) + 1) / 2,
        back: b(6), start: b(7), ls: b(9), rs: b(10), up: ax(7) < -0.5, down: ax(7) > 0.5, left: ax(6) < -0.5, right: ax(6) > 0.5 };
      if (p.axes.length < 6) { raw.ltv = 0; raw.rtv = 0; }
    }
    const swap = settings.confirm === 'B';
    const m = {
      confirm: swap ? raw.b : raw.a, cancel: swap ? raw.a : raw.b, x: raw.x, y: raw.y, lb: raw.lb, rb: raw.rb,
      back: raw.back, start: raw.start, ls: raw.ls, rs: raw.rs, up: raw.up, down: raw.down, left: raw.left, right: raw.right,
    };
    for (const t of ['lt', 'rt']) {
      const v = raw[t + 'v'];
      m[t] = trig[t] ? v > TRIGGER_OFF : v > TRIGGER_ON;
    }
    for (const k of BUTTONS) out[k] = out[k] || !!m[k];
  }
  trig.lt = !!out.lt; trig.rt = !!out.rt;
  return out;
}

const QUIT_HOLD = 1000;  // ms
let quitHeld = 0, quitting = false;

async function quit() {
  if (quitting) return;
  quitting = true;
  log('Quitting...', 'sys');
  try { await fetch('/api/quit', { method: 'POST' }); } catch (e) { /* server already gone */ }
  window.close();
  // Still here: the server closes the window it launched; otherwise say so.
  setTimeout(() => {
    state.overlay = null;
    $('#overlay').hidden = false;
    $('#overlay-box').innerHTML = '<h1>Emulator stopped</h1><p>You can close this window.</p>';
  }, 1500);
}

function poll() {
  const pad = readPads();
  const t = now();
  for (const k of BUTTONS) {
    const down = !!(pad[k] || kb[k]);
    if (down && !prev[k]) {
      press(k);
      if (DIRS.has(k)) repeatAt[k] = t + REPEAT_DELAY;
    } else if (down && DIRS.has(k) && settings.repeat && t >= repeatAt[k]) {
      press(k, true);
      repeatAt[k] = t + REPEAT_EVERY;
    } else if (!down && prev[k]) {
      release(k);
    }
    prev[k] = down;
  }
  // Hold View + Menu to quit: the only way out of full screen without a keyboard.
  if ((pad.back || kb.back) && (pad.start || kb.start)) {
    quitHeld = quitHeld || t;
    if (t - quitHeld > QUIT_HOLD) { quitHeld = 0; quit(); }
  } else quitHeld = 0;
  tick(t);
  requestAnimationFrame(poll);
}

const KEYMAP = {
  ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right',
  Enter: 'confirm', NumpadEnter: 'confirm', ' ': 'confirm', Escape: 'cancel', Backspace: 'cancel',
  q: 'lt', Q: 'lt', Control: 'lt', e: 'rt', E: 'rt', Alt: 'rt',
  f: 'x', F: 'x', h: 'y', H: 'y', F1: 'y', b: 'back', B: 'back', o: 'start', O: 'start', l: 'rs', L: 'rs',
  '[': 'lb', ']': 'rb', Tab: 'rb',
};
window.addEventListener('keydown', (ev) => {
  // With a palette open, 1-0 fire that slot directly, like Ctrl+1 in game.
  if (state.palette && !state.overlay && !state.sub && /^Digit\d$/.test(ev.code)) {
    const d = Number(ev.code.slice(5));
    fireSlot(state.palette, d === 0 ? 9 : d - 1, true);
    ev.preventDefault();
    return;
  }
  const k = KEYMAP[ev.key];
  if (!k) return;
  ev.preventDefault();
  kb[k] = true;
}, true);
window.addEventListener('keyup', (ev) => {
  const k = KEYMAP[ev.key];
  if (k) { kb[k] = false; ev.preventDefault(); }
}, true);
window.addEventListener('blur', () => { for (const k of Object.keys(kb)) kb[k] = false; });

// --- dispatch ---------------------------------------------------------------

function press(k, repeat = false) {
  if (state.overlay) return overlayPress(k);
  if (k === 'lt' || k === 'rt') return openPalette(k === 'lt' ? 'ctrl' : 'alt');
  if (state.sub) return subPress(k);
  if (state.palette) return palettePress(k, repeat);
  if (!repeat || DIRS.has(k)) worldPress(k);
}

function release(k) {
  if (k === 'lt' || k === 'rt') {
    const row = k === 'lt' ? 'ctrl' : 'alt';
    if (state.palette === row) {
      const other = k === 'lt' ? 'rt' : 'lt';
      const stillHeld = trig[other] || kb[other];
      state.palette = stillHeld ? (other === 'lt' ? 'ctrl' : 'alt') : null;
      if (state.palette) { state.lastRow = state.palette; resetCursor(state.palette); }
      render();
    }
  }
}

function resetCursor(row) {
  if (!settings.cursorMemory) state.cursor[row] = 0;
  state.stats.open = now();
  state.stats.moves = 0;
}

function openPalette(row) {
  if (state.overlay) return;
  state.lastRow = row;
  state.palette = row;
  resetCursor(row);
  render();
}

function palettePress(k) {
  const row = state.palette;
  if (k === 'left' || k === 'right') {
    const next = state.cursor[row] + (k === 'left' ? -1 : 1);
    state.cursor[row] = settings.cursorWrap ? wrap(next, 10) : clamp(next, 0, 9);
    state.stats.moves++;
    sfx.move();
  } else if (k === 'up' || k === 'down') {
    state.set = wrap(state.set - 1 + (k === 'up' ? -1 : 1), 10) + 1;
    state.stats.moves++;
    sfx.set();
  } else if (k === 'confirm') {
    fireSlot(row, state.cursor[row], false);
    return;
  } else {
    return;
  }
  render();
}

function worldPress(k) {
  switch (k) {
    // As in game: up/down walks the party list, left/right the nearby list.
    case 'up': cycleTarget(-1, 'party'); break;
    case 'down': cycleTarget(1, 'party'); break;
    case 'left': cycleTarget(-1, 'nearby'); break;
    case 'right': cycleTarget(1, 'nearby'); break;
    case 'lb': cycleTarget(-1, 'enemies'); break;
    case 'rb': cycleTarget(1, 'enemies'); break;
    case 'confirm':
      if (!state.target) cycleTarget(1, 'enemies');
      else if (ent(state.target).kind === 'mob' && !state.engaged) engage();
      break;
    case 'cancel':
      if (state.lockon) { state.lockon = false; }
      else if (state.target && !state.engaged) { state.target = null; sfx.cancel(); }
      break;
    case 'x': state.engaged ? disengage() : engage(); break;
    case 'rs': toggleLockon(); break;
    case 'y': openOverlay('help'); break;
    case 'back': openOverlay('books'); break;
    case 'start': openOverlay('settings'); break;
    default: return;
  }
  render();
}

/** Next id in list after current (or the first/last when current isn't in it). */
function stepIn(list, current, dir) {
  const i = list.indexOf(current);
  return list[i < 0 ? (dir > 0 ? 0 : list.length - 1) : wrap(i + dir, list.length)];
}

const isParty = (e) => e.kind === 'party' || e.kind === 'me';

/** which: 'party' (party list order), 'nearby' (everyone else by distance) or 'enemies'. */
function cycleTarget(dir, which) {
  const list = which === 'party'
    ? world.party.filter((e) => e.alive)
    : world.others.filter((e) => e.alive && (which !== 'enemies' || e.kind === 'mob')).sort((a, b) => a.dist - b.dist);
  if (!list.length) return;
  if (state.engaged) { note('Disengage (X) before changing target.'); return; }
  state.target = stepIn(list.map((e) => e.id), state.target, dir);
  state.lockon = false;
  sfx.move();
}

// --- palette fire + input-cost stats ------------------------------------------

function fireSlot(row, i, direct) {
  state.cursor[row] = i;
  const m = macroAt(row, i);
  const st = state.stats;
  const presses = direct ? 1 : st.moves + 1;
  const ms = now() - st.open;
  st.last = { row, i, title: m ? m.title : '(empty)', moves: direct ? 0 : st.moves, presses, ms, direct };
  st.open = now();
  st.moves = 0;
  state.lastFired = { row, i, book: state.book, set: state.set };
  flashSlot(row, i);
  if (!m) { sfx.cancel(); render(); return; }
  st.fires++;
  st.totalMoves += presses;
  const key = `${state.book}:${state.set}:${row}:${i}`;
  st.uses[key] = (st.uses[key] || 0) + 1;
  sfx.fire();
  runMacro(m, { row, i, book: state.book, set: state.set });
}

let flash = null;
function flashSlot(row, i) { flash = { row, i, until: now() + 350 }; }

// --- macro runner -------------------------------------------------------------

const WAIT_RE = /\s*<wait\s+(\d+(?:\.\d+)?)>\s*$/i;
const ST_RE = /<(st|stpt|stal|stpc|stnpc)>/i;

function cancelRun(reason) {
  const r = state.run;
  if (!r || r.done) return;
  r.cancelled = true;
  r.done = true;
  for (const l of r.lines) if (l.state === 'pending' || l.state === 'active' || l.state === 'waiting') l.state = 'cancelled';
  if (r.wake) r.wake();
  if (state.sub && state.sub.run === r) { state.sub.resolve(null); state.sub = null; }
  if (reason) note(`Macro "${r.macro.title}" ${reason}.`);
}

function sleep(ms, run) {
  return new Promise((res) => {
    const t = setTimeout(() => { run.wake = null; res(); }, ms);
    run.wake = () => { clearTimeout(t); res(); };
  });
}

async function runMacro(macro, origin) {
  cancelRun('interrupted by a new macro');
  const run = {
    id: ++runSeq, macro, origin, done: false, cancelled: false, lastst: null, wake: null,
    lines: macro.lines.map((text) => ({ text, state: 'pending', waitStart: 0, waitMs: 0 })),
  };
  state.run = run;
  for (const line of run.lines) {
    if (run.cancelled) return;
    line.state = 'active';
    render();
    let cmd = line.text;
    let wait = 0;
    const w = cmd.match(WAIT_RE);
    if (w) { wait = Math.ceil(Number(w[1])); cmd = cmd.slice(0, w.index); }
    const st = cmd.match(ST_RE);
    if (st) {
      const picked = await pickSubtarget(st[1].toLowerCase(), run);
      if (run.cancelled) return;
      if (!picked) {
        line.state = 'cancelled';
        for (const l of run.lines) if (l.state === 'pending') l.state = 'skipped';
        run.done = true;
        render();
        return;
      }
      run.lastst = picked.id;
      cmd = cmd.replace(new RegExp(ST_RE.source, 'gi'), '<lastst>');
    }
    let ok;
    try { ok = execLine(cmd.trim(), run); }
    catch (e) { ok = false; fail(`Emulator error on "${cmd}": ${e.message}`); }
    line.state = ok ? 'done' : 'failed';
    if (wait > 0) {
      line.state = ok ? 'waiting' : 'failed';
      line.waitStart = now();
      line.waitMs = (wait * 1000) / settings.speed;
      line.wasOk = ok;
      render();
      await sleep(line.waitMs, run);
      if (run.cancelled) return;
      line.state = ok ? 'done' : 'failed';
    }
    render();
  }
  run.done = true;
  render();
}

// --- sub-targets ----------------------------------------------------------------

function subCandidates(mode) {
  const alive = (e) => e.alive;
  if (mode === 'stpt' || mode === 'stal') return world.party.filter(alive);
  if (mode === 'stpc') return world.party.concat(world.others.filter((e) => e.kind === 'pc')).filter(alive);
  if (mode === 'stnpc') return world.others.filter((e) => e.alive && (e.kind === 'mob' || e.kind === 'npc')).sort((a, b) => a.dist - b.dist);
  return world.party.concat(world.others.slice().sort((a, b) => a.dist - b.dist)).filter(alive);
}

function pickSubtarget(mode, run) {
  return new Promise((resolve) => {
    const list = subCandidates(mode).map((e) => e.id);
    if (!list.length) { fail('No valid sub-target.'); resolve(null); return; }
    const start = Math.max(0, list.indexOf(state.target));
    state.sub = { mode, list, idx: start, resolve, run };
    beep(740, 40, 0.03);
    render();
  });
}

function subPress(k) {
  const s = state.sub;
  if (DIRS.has(k)) {
    // Same split as the field: up/down party members, left/right everyone else.
    // A mode with only one kind (e.g. <stpt>) moves through it on every direction.
    const wantParty = k === 'up' || k === 'down';
    let pool = s.list.filter((id) => isParty(ent(id)) === wantParty);
    if (!pool.length) pool = s.list;
    s.idx = s.list.indexOf(stepIn(pool, s.list[s.idx], k === 'up' || k === 'left' ? -1 : 1));
    sfx.move();
  } else if (k === 'confirm') {
    state.sub = null;
    sfx.fire();
    s.resolve(ent(s.list[s.idx]));
  } else if (k === 'cancel') {
    state.sub = null;
    sfx.cancel();
    s.resolve(null);
  } else {
    return;
  }
  render();
}

// --- command emulation -----------------------------------------------------------

function parseArgs(rest) {
  const out = [];
  const re = /"([^"]*)"|(\S+)/g;
  let m;
  while ((m = re.exec(rest))) out.push(m[1] !== undefined ? m[1] : m[2]);
  return out;
}

/** Resolve a target token to an entity, or null. */
function resolveTarget(tok, run) {
  const t = (tok || '<t>').toLowerCase();
  if (t === '<t>') return state.target ? ent(state.target) : null;
  if (t === '<me>') return world.me;
  if (t === '<bt>') return battleTarget();
  if (t === '<lastst>') return run && run.lastst ? ent(run.lastst) : null;
  if (t === '<r>') return state.lastTell ? { name: state.lastTell, kind: 'pc', remote: true } : null;
  const p = t.match(/^<p([0-5])>$/);
  if (p) return world.party[Number(p[1])] || null;
  if (!t.startsWith('<')) {
    return allEntities().find((e) => e.name.toLowerCase() === t) || { name: tok, kind: 'pc', remote: true };
  }
  return null;
}

function battleTarget() {
  return world.others.find((e) => e.kind === 'mob' && e.alive && e.claim === 'party' && e.id === state.target)
    || world.others.find((e) => e.kind === 'mob' && e.alive && e.claim === 'party') || null;
}

/** Substitute chat placeholders the way the game does in text. */
function chatText(text, run) {
  let call = false;
  const out = text.replace(/<([a-z0-9]+)>/gi, (whole, name) => {
    const n = name.toLowerCase();
    if (/^call\d+$/.test(n)) { call = true; return '♪'; }
    switch (n) {
      case 'hpp': return String(hppOf(world.me));
      case 'hp': return String(world.me.hp);
      case 'mpp': return world.me.maxmp ? String(Math.round((world.me.mp / world.me.maxmp) * 100)) : '0';
      case 'mp': return String(world.me.mp);
      case 'tp': return String(Math.floor(world.me.tp));
      case 'pos': return '(H-8)';
      case 'job': case 'mjob': return world.me.job;
      default: {
        const e = resolveTarget(whole, run);
        return e ? e.name : '';
      }
    }
  });
  if (call) sfx.call();
  return out;
}

function busy() {
  if (now() < state.busyUntil) {
    fail('You must wait longer to perform that action.');
    sfx.fail();
    return true;
  }
  if (state.mounted) { fail('You cannot use that command while mounted.'); sfx.fail(); return true; }
  return false;
}
function lockFor(kind, label) {
  state.busyUntil = now() + (LOCK[kind] * 1000) / settings.speed;
  state.busyLabel = label;
  if (state.resting) { state.resting = false; log(`${world.me.name} stops resting.`, 'sys'); }
}

function needTarget(e) {
  if (!e) { fail('You must select a target.'); sfx.fail(); return false; }
  if (e.kind !== 'me' && e.alive === false) { fail('Target is out of range or no longer exists.'); return false; }
  return true;
}

function claim(mob) {
  if (mob.kind === 'mob' && !mob.claim) mob.claim = 'party';
}

function damage(mob, lo, hi, verb) {
  const dmg = rand(lo, hi);
  mob.hpp = Math.max(0, mob.hpp - Math.max(1, Math.round(dmg / 18)));
  claim(mob);
  log(verb.replace('{dmg}', dmg), 'battle');
  if (mob.hpp <= 0) defeat(mob);
}

function defeat(mob) {
  mob.alive = false;
  log(`${world.me.name} defeats ${theName(mob)}.`, 'battle');
  if (state.target === mob.id) { state.target = null; state.engaged = false; state.lockon = false; }
  setTimeout(() => {
    Object.assign(mob, { alive: true, hpp: 100, claim: null });
    render();
  }, (RESPAWN * 1000) / settings.speed);
}

const EMOTES = {
  wave: 'waves', bow: 'bows', cheer: 'cheers', clap: 'claps', laugh: 'laughs', joy: 'jumps for joy', salute: 'salutes',
  nod: 'nods', point: 'points', sit: 'sits down', kneel: 'kneels', praise: 'praises', think: 'is lost in thought',
  sigh: 'sighs', dance: 'dances', dance1: 'dances', dance2: 'dances', dance3: 'dances', dance4: 'dances',
  smile: 'smiles', cry: 'cries', angry: 'is angry', no: 'shakes their head', yes: 'nods', thumbsup: 'gives a thumbs up',
  poke: 'pokes', shocked: 'is shocked', welcome: 'welcomes', panic: 'panics', hurray: 'cheers', stagger: 'staggers',
  doze: 'dozes off', farewell: 'waves farewell', goodbye: 'waves goodbye', blush: 'blushes', comfort: 'comforts',
  amazed: 'is amazed', surprised: 'is surprised', doubt: 'looks doubtful', sulk: 'sulks', grin: 'grins', toss: 'tosses',
  upset: 'is upset', huh: 'looks puzzled', fume: 'fumes', disgusted: 'is disgusted', muted: 'is speechless',
  slap: 'slaps', hurry: 'hurries', suffer: 'suffers', psych: 'gets psyched', beg: 'begs', bell: 'rings a bell',
};

// Preposition when the emote has a target; anything else uses "at".
const EMOTE_TO = { wave: 'to', bow: 'to', salute: 'to', kneel: 'before', praise: 'to', cheer: 'for', clap: 'for', welcome: 'to', farewell: 'to', goodbye: 'to', beg: 'to', comfort: 'to' };

const CHAT = {
  p: ['party', (n, t) => `(${n}) ${t}`], party: ['party', (n, t) => `(${n}) ${t}`],
  l: ['ls', (n, t) => `<${n}> ${t}`], linkshell: ['ls', (n, t) => `<${n}> ${t}`],
  l2: ['ls2', (n, t) => `[2]<${n}> ${t}`], linkshell2: ['ls2', (n, t) => `[2]<${n}> ${t}`],
  s: ['say', (n, t) => `${n} : ${t}`], say: ['say', (n, t) => `${n} : ${t}`],
  sh: ['shout', (n, t) => `${n} : ${t}`], shout: ['shout', (n, t) => `${n} : ${t}`],
  y: ['shout', (n, t) => `${n} : ${t}`], yell: ['shout', (n, t) => `${n}[Port Bastok] : ${t}`],
  em: ['emote', (n, t) => `${n} ${t}`], emote: ['emote', (n, t) => `${n} ${t}`],
  echo: ['echo', (n, t) => t],
};

const ACTIONS = {
  ja: 'ja', jobability: 'ja', pet: 'ja', ws: 'ws', weaponskill: 'ws', ma: 'ma', magic: 'ma', song: 'ma', ninjutsu: 'ma',
  ra: 'ra', range: 'ra', shoot: 'ra', throw: 'ra', item: 'item', ws2: 'ws',
};

/** Execute one macro line. Returns true when the game would have accepted it. */
function execLine(line, run) {
  if (!line) return true;
  if (!line.startsWith('/')) { log(chatText(line, run), 'say'); return true; }
  const m = line.match(/^\/(\S+)\s*(.*)$/);
  const cmd = m[1].toLowerCase();
  const rest = m[2];
  const args = parseArgs(rest);
  const me = world.me.name;

  if (CHAT[cmd]) {
    const [cls, fmt] = CHAT[cmd];
    if (!rest.trim()) return true;
    log(fmt(me, chatText(rest, run)), cls);
    return true;
  }
  if (cmd === 't' || cmd === 'tell') {
    const to = resolveTarget(args[0], run);
    if (!to) { fail(args[0] === '<r>' ? 'No one has sent you a tell yet.' : 'Tell: no recipient.'); return false; }
    const text = chatText(rest.replace(/^\s*(?:"[^"]*"|\S+)\s*/, ''), run);
    log(`>>${to.name} : ${text}`, 'tell');
    return true;
  }
  if (ACTIONS[cmd]) return doAction(ACTIONS[cmd], cmd, args, run);
  if (EMOTES[cmd]) {
    const t = state.target ? ent(state.target) : null;
    const verb = EMOTES[cmd];
    const aimed = t && t.id !== 'me' ? ` ${EMOTE_TO[cmd] || 'at'} ${theName(t)}` : '';
    log(`${me} ${verb}${aimed}.`, 'emote');
    return true;
  }

  switch (cmd) {
    case 'macro': {
      const [what, nStr] = args;
      const n = Number(nStr);
      if (what === 'book') {
        if (!(n >= 1 && n <= codex.bookCount)) { fail(`/macro book ${nStr}: no such book (1-${codex.bookCount}).`); return false; }
        state.book = n;
      } else if (what === 'set') {
        if (!(n >= 1 && n <= 10)) { fail(`/macro set ${nStr}: sets are 1-10.`); return false; }
        state.set = n;
      } else { fail(`/macro ${what}: not emulated.`); return false; }
      sfx.set();
      return true;
    }
    case 'equipset': {
      const n = Number(args[0]);
      if (!(n >= 1 && n <= 100)) { fail('Invalid equipment set number.'); return false; }
      if (!codex.equipsetsSupported) note('This plan says the server has no /equipset.');
      state.equipset = n;
      log(`Equipment set ${n} equipped.`, 'sys');
      return true;
    }
    case 'equip': {
      const [slot, item] = args;
      if (!item) { fail('/equip needs a slot and an item.'); return false; }
      state.equipped[slot.toLowerCase()] = { item, at: now() };
      log(`${me} equips ${item}.`, 'sys');
      return true;
    }
    case 'target': case 'ta': {
      const e = resolveTarget(args[0], run);
      if (!e || e.remote) { fail('Unable to target that.'); return false; }
      if (state.engaged && e.id !== state.target) { fail('You cannot change target while engaged.'); return false; }
      state.target = e.id;
      return true;
    }
    case 'assist': case 'as': {
      const who = resolveTarget(args[0], run);
      if (!needTarget(who)) return false;
      const bt = who.kind === 'party' || who.kind === 'me' ? battleTarget() : null;
      if (!bt) { fail(`${who.name} has no target.`); return false; }
      if (state.engaged && bt.id !== state.target) { fail('You cannot change target while engaged.'); return false; }
      state.target = bt.id;
      log(`${me} assists ${who.name}: ${bt.name}.`, 'sys');
      return true;
    }
    case 'lockon': toggleLockon(); return !!state.target;
    case 'check': case 'c': {
      const e = resolveTarget(args[0], run);
      if (!needTarget(e)) return false;
      if (e.kind === 'mob') log(`${TheName(e)} seems like ${e.check || 'a decent challenge'}.`, 'sys');
      else log(`${e.name}: ${e.job || '???'} (emulated).`, 'sys');
      return true;
    }
    case 'attack': case 'a': {
      if (args[0] === 'off') return disengage();
      if (args[0]) {
        const e = resolveTarget(args[0], run);
        if (e && !e.remote) state.target = e.id;
      }
      return engage();
    }
    case 'attackoff': return disengage();
    case 'heal': {
      if (state.engaged) { fail('You cannot rest while engaged.'); return false; }
      const on = args[0] === 'on' ? true : args[0] === 'off' ? false : !state.resting;
      state.resting = on;
      log(`${me} ${on ? 'starts' : 'stops'} resting.`, 'sys');
      return true;
    }
    case 'follow': {
      const e = resolveTarget(args[0], run);
      if (!needTarget(e)) return false;
      if (e.id === 'me') { fail('You cannot follow yourself.'); return false; }
      state.following = e.name;
      log(`${me} begins following ${e.name}.`, 'sys');
      return true;
    }
    case 'mount': {
      if (state.engaged) { fail('You cannot mount while engaged.'); return false; }
      state.mounted = true;
      log(`${me} mounts a ${args[0] || 'chocobo'}.`, 'sys');
      return true;
    }
    case 'dismount':
      if (!state.mounted) { fail('You are not mounted.'); return false; }
      state.mounted = false;
      log(`${me} dismounts.`, 'sys');
      return true;
    case 'pcmd': return partyCmd(args, run);
    case 'acmd': {
      if (args[0] === 'add') {
        const e = resolveTarget(args[1], run);
        if (!needTarget(e)) return false;
        if (e.kind !== 'pc') { fail('That target cannot join an alliance.'); return false; }
        log(`You invite ${e.name}'s party to the alliance.`, 'sys');
        return true;
      }
      log(`Alliance: ${args.join(' ')} (emulated).`, 'sys');
      return true;
    }
    case 'join': case 'decline': fail('There is no pending invitation.'); return false;
    case 'nominate': {
      const [, question, ...choices] = args;
      state.vote = { question, choices };
      log(`(${me}) Vote: ${question}  ${choices.map((c, i) => `${i + 1}:${c}`).join('  ')}`, 'party');
      return true;
    }
    case 'vote': {
      if (!state.vote) { fail('No vote is in progress.'); return false; }
      const c = state.vote.choices[Number(args[0]) - 1];
      log(`You vote "${c || args[0]}" on "${state.vote.question}".`, 'sys');
      return true;
    }
    case 'wait': {
      note('Bare /wait line: the spec requires an inline <wait n> instead (V5).');
      return true;
    }
    case 'recast': log('Recast timers are not emulated.', 'note'); return true;
    default:
      note(`/${cmd} is not emulated; the game would run it here.`);
      return true;
  }
}

function doAction(kind, cmd, args, run) {
  const me = world.me.name;
  const name = kind === 'ra' ? 'Ranged Attack' : args[0];
  const tok = kind === 'ra' ? args[0] : args[1];
  if (!name) { fail(`/${cmd} needs a name.`); return false; }
  const target = resolveTarget(tok || '<t>', run);
  if (!needTarget(target)) return false;
  if (target.remote) { fail('That target is not nearby.'); return false; }
  if (kind === 'item' && /ring|earring/i.test(name)) {
    const eq = Object.values(state.equipped).find((e) => e.item === name);
    if (!eq) { fail(`Unable to use item: ${name} is not equipped.`); sfx.fail(); return false; }
    const left = EQUIP_DELAY - ((now() - eq.at) * settings.speed) / 1000;
    if (left > 0) { fail(`Unable to use item: ${name} needs ${Math.ceil(left)}s more after equipping.`); sfx.fail(); return false; }
  }
  if (busy()) return false;
  const on = target.id === 'me' ? '' : ` on ${theName(target)}`;

  if (kind === 'ws') {
    if (target.kind !== 'mob') { fail('You cannot attack that target.'); return false; }
    if (!state.engaged) { fail('Unable to use weapon skill: you are not engaged (X).'); sfx.fail(); return false; }
    if (settings.tpRule && world.me.tp < 1000) { fail(`Not enough TP (${Math.floor(world.me.tp)}/1000).`); sfx.fail(); return false; }
    lockFor('ws', name);
    world.me.tp = 0;
    log(`${me} uses ${name}.`, 'ability');
    damage(target, 280, 720, `${TheName(target)} takes {dmg} points of damage.`);
    return true;
  }
  if (kind === 'ra') {
    if (target.kind !== 'mob') { fail('You cannot attack that target.'); return false; }
    lockFor('ra', name);
    damage(target, 40, 160, `${me}'s ranged attack hits ${theName(target)} for {dmg} points of damage.`);
    return true;
  }
  if (kind === 'item') {
    lockFor('item', name);
    log(`${me} uses ${/^[aeiou]/i.test(name) ? 'an' : 'a'} ${name}${on}.`, 'ability');
    if (/warp|holla|dem|mea|instant warp/i.test(name)) note('(Teleport not emulated.)');
    return true;
  }
  if (kind === 'ma') {
    lockFor('ma', name);
    log(`${me} starts casting ${name}${on}.`, 'ability');
    setTimeout(() => log(`${me} casts ${name}.`, 'ability'), (LOCK.ma * 1000) / settings.speed);
    return true;
  }
  lockFor('ja', name);
  log(`${me} uses ${name}${on}.`, 'ability');
  if (target.kind === 'mob') claim(target);
  return true;
}

function partyCmd(args, run) {
  const [sub, tok] = args;
  const me = world.me.name;
  const inParty = (e) => world.party.includes(e);
  switch ((sub || '').toLowerCase()) {
    case 'add': {
      const e = resolveTarget(tok, run);
      if (!needTarget(e)) return false;
      if (inParty(e)) { fail(`${e.name} is already in your party.`); return false; }
      if (e.kind !== 'pc') { fail('You cannot invite that target.'); return false; }
      log(`You invite ${e.name} to join your party.`, 'sys');
      return true;
    }
    case 'kick': {
      const e = resolveTarget(tok, run);
      if (!needTarget(e)) return false;
      if (e.id === 'me' || !inParty(e)) { fail('You cannot remove that member.'); return false; }
      log(`${e.name} is removed from the party. (The emulator keeps them.)`, 'sys');
      return true;
    }
    case 'leader': {
      const e = resolveTarget(tok, run);
      if (!needTarget(e)) return false;
      if (!inParty(e)) { fail(`${e.name} is not in your party.`); return false; }
      log(`${e.name} is now the party leader.`, 'sys');
      return true;
    }
    case 'leave': log(`${me} leaves the party. (Emulated.)`, 'sys'); return true;
    case 'breakup': log('The party has been disbanded. (Emulated.)', 'sys'); return true;
    default: note(`/pcmd ${sub} is not emulated.`); return true;
  }
}

function engage() {
  const t = state.target ? ent(state.target) : null;
  if (!t) { fail('You must select a target.'); return false; }
  if (t.kind !== 'mob') { fail('You cannot attack that target.'); return false; }
  if (t.claim === 'other') { fail(`${TheName(t)} is claimed by another party.`); return false; }
  if (state.mounted) { state.mounted = false; log(`${world.me.name} dismounts.`, 'sys'); }
  state.engaged = true;
  state.resting = false;
  state.lockon = true;
  state.nextSwing = now() + 600;
  claim(t);
  return true;
}
function disengage() {
  if (!state.engaged) { fail('You are not engaged.'); return false; }
  state.engaged = false;
  return true;
}
function toggleLockon() {
  if (!state.target) { fail('You must select a target.'); return; }
  state.lockon = !state.lockon;
}

// --- simulation tick ----------------------------------------------------------

let lastTick = 0, lastSim = 0;
function tick(t) {
  const dt = Math.min(0.25, (t - lastTick) / 1000) * settings.speed;
  lastTick = t;
  const me = world.me;
  if (state.engaged) {
    const mob = ent(state.target);
    if (!mob || !mob.alive) state.engaged = false;
    else if (t >= state.nextSwing) {
      state.nextSwing = t + (AUTO_ATTACK_EVERY * 1000) / settings.speed;
      if (Math.random() < 0.85) {
        me.tp = Math.min(3000, me.tp + rand(55, 75));
        damage(mob, 12, 40, `${me.name} hits ${theName(mob)} for {dmg} points of damage.`);
      } else log(`${me.name} misses ${theName(mob)}.`, 'battle');
      if (mob.alive && Math.random() < 0.35) {
        const d = rand(15, 60);
        me.hp = Math.max(1, me.hp - d);
        me.tp = Math.min(3000, me.tp + 16);
        log(`${TheName(mob)} hits ${me.name} for ${d} points of damage.`, 'battle');
      }
    }
  } else {
    me.hp = Math.min(me.maxhp, me.hp + dt * (state.resting ? 30 : 4));
  }
  // The rest of the UI only needs a few redraws a second (timers, bars).
  if (t - lastSim > 200 || (state.run && !state.run.done)) {
    lastSim = t;
    renderLive(t);
  }
  if (flash && t > flash.until) { flash = null; renderPalette(); }
}

// --- rendering ----------------------------------------------------------------

function render() {
  renderTop();
  renderTarget();
  renderInspector();
  renderPalette();
  renderEntities();
  renderHints();
  if (state.overlay) renderOverlay();
}

function bar(cls, pct) { return `<div class="bar ${cls}"><i style="width:${clamp(pct, 0, 100)}%"></i></div>`; }

function renderTop() {
  const s = setData();
  const b = bookData();
  $('#where').innerHTML = codex
    ? `<span class="book">Book ${state.book} ${esc(bookLabel(state.book))}</span><span class="sep">/</span>Set ${state.set}`
      + `<span class="sep">&middot;</span><span class="setname">${esc(s ? s.name || '' : b ? 'not managed' : 'not in plan')}</span>`
    : 'Loading&hellip;';
  const me = world.me;
  $('#vitals').innerHTML =
    `<div class="vital">HP ${Math.round(me.hp)} ${bar('hp', hppOf(me))}</div>`
    + `<div class="vital">TP ${Math.floor(me.tp)} ${bar('tp', (me.tp / 3000) * 100)}</div>`;
  renderChips(now());
  const pad = $('#pad');
  pad.textContent = padInfo ? `\u{1F3AE} ${padInfo}` : 'No controller: press a button on it';
  pad.className = padInfo ? 'ok' : '';
}

function renderChips(t) {
  const c = [];
  if (state.engaged) c.push('<span class="chip engaged">Engaged</span>');
  if (state.lockon) c.push('<span class="chip lock">Lock-on</span>');
  if (t < state.busyUntil) c.push(`<span class="chip busy">${esc(state.busyLabel)} ${((state.busyUntil - t) / 1000).toFixed(1)}s</span>`);
  if (state.equipset) c.push(`<span class="chip">Gear set ${state.equipset}</span>`);
  if (state.mounted) c.push('<span class="chip">Mounted</span>');
  if (state.resting) c.push('<span class="chip">Resting</span>');
  if (state.following) c.push(`<span class="chip">Following ${esc(state.following)}</span>`);
  if (settings.speed !== 1) c.push(`<span class="chip busy">Time x${settings.speed}</span>`);
  $('#chips').innerHTML = c.join('');
}

function renderTarget() {
  const t = state.target ? ent(state.target) : null;
  const st = state.stats;
  const avg = st.fires ? (st.totalMoves / st.fires).toFixed(1) : '-';
  const last = st.last
    ? `Last: <b>${st.last.row === 'ctrl' ? 'Ctrl' : 'Alt'} ${slotKey(st.last.i)} ${esc(st.last.title)}</b>`
      + ` &middot; ${st.last.direct ? 'direct key' : `${st.last.moves} move${st.last.moves === 1 ? '' : 's'} + confirm`}`
      + ` &middot; ${(st.last.ms / 1000).toFixed(1)}s`
    : 'Hold LT or RT to open a palette.';
  const stats = `<div class="stats">${last}<br>Fired <b>${st.fires}</b> &middot; avg <b>${avg}</b> presses per macro</div>`;
  if (!t) {
    $('#target-win').innerHTML = `<h2>Target</h2><div class="none">No target</div>${stats}`;
    return;
  }
  const kind = { mob: 'Monster', npc: 'NPC', pc: 'Player', party: 'Party member', me: 'You' }[t.kind];
  const claimTxt = t.kind === 'mob' ? (t.claim === 'party' ? ' &middot; claimed by your party' : t.claim === 'other' ? ' &middot; claimed by another party' : ' &middot; unclaimed') : '';
  $('#target-win').innerHTML = `<h2>Target${state.lockon ? ' &middot; locked' : ''}</h2>`
    + `<div class="tname ent ${t.kind} ${t.claim ? 'claim-' + t.claim : ''}" style="padding:0;border:0"><span class="nm">${esc(t.name)}</span></div>`
    + `<div class="tsub">${kind}${t.job ? ' &middot; ' + t.job : ''}${claimTxt} &middot; ${t.dist.toFixed(1)}'</div>`
    + (t.kind === 'mob' || t.hpp !== undefined || t.kind === 'me' ? bar(t.kind === 'mob' ? 'mob' : 'hp', hppOf(t)) : '')
    + stats;
}

function inspectedMacro() {
  if (state.sub || (state.run && !state.run.done)) return null;
  if (state.palette) return { row: state.palette, i: state.cursor[state.palette], book: state.book, set: state.set };
  return null;
}

function renderInspector() {
  const el = $('#inspector');
  const look = inspectedMacro();
  const s = setData();
  const purpose = s && s.purpose ? `<div class="purpose">${esc(s.purpose)}</div>` : '';
  if (look) {
    const m = macroAt(look.row, look.i);
    const label = `${look.row === 'ctrl' ? 'Ctrl' : 'Alt'} ${slotKey(look.i)}`;
    if (!m) { el.innerHTML = `<div class="head"><span class="slotname">${label}</span><span class="title">Empty</span></div><div class="empty">Nothing happens when this slot fires.</div>${purpose}`; return; }
    el.innerHTML = `<div class="head"><span class="slotname">${label}</span><span class="title">${esc(m.title)}</span><span class="state">preview</span></div>`
      + `<ol>${m.lines.map((l) => `<li data-mark="·">${fmt(l)}</li>`).join('')}</ol>`
      + (m.placeholder ? `<div class="note">Placeholder: ${esc(m.placeholder)}</div>` : '') + purpose;
    return;
  }
  const r = state.run;
  if (!r) {
    el.innerHTML = `<h2>Macro</h2><div class="empty">Hold <span class="k">LT</span> for the Ctrl palette or <span class="k">RT</span> for Alt. The macro under the cursor shows here, and runs here line by line.</div>${purpose}`;
    return;
  }
  const label = `${r.origin.row === 'ctrl' ? 'Ctrl' : 'Alt'} ${slotKey(r.origin.i)}`;
  const status = state.sub ? 'choose a target' : r.cancelled ? 'cancelled' : r.done ? 'finished' : 'running';
  const marks = { pending: '·', active: '▶', waiting: '⏳', done: '✓', failed: '✗', cancelled: '–', skipped: '–' };
  el.innerHTML = `<div class="head"><span class="slotname">${label}</span><span class="title">${esc(r.macro.title)}</span><span class="state">${status}</span></div>`
    + `<ol>${r.lines.map((l, i) => `<li class="${l.state}" data-mark="${marks[l.state]}" data-i="${i}">${fmt(l.text)}${l.state === 'waiting' ? '<span class="wait"></span>' : ''}</li>`).join('')}</ol>`
    + purpose;
}

function renderPalette() {
  const el = $('#palette');
  if (!codex) { el.innerHTML = ''; return; }
  const s = setData();
  const b = bookData();
  const open = state.palette;
  const shown = open || settings.showPalette === 'always';
  el.className = `win${open ? '' : ' closed'}${shown ? '' : ' hidden-content'}`;
  const tabs = Array.from({ length: 10 }, (_, k) => {
    const n = k + 1;
    return `<span class="tab${n === state.set ? ' on' : ''}${b && b.sets[String(n)] ? '' : ' unmanaged'}" data-set="${n}">${n}</span>`;
  }).join('');
  let pnote = '';
  if (!b) pnote = 'Not in this plan: in game, this book keeps whatever it has now';
  else if (!s) pnote = codex.baseline === 'blank' ? 'Not managed: a push empties this set' : 'Not managed: left as in game';
  // "Active bar only" keeps one row on screen: the held palette, else the last one used.
  const visible = settings.paletteRows === 'active' ? [open || state.lastRow || 'ctrl'] : ['ctrl', 'alt'];
  const rows = visible.map((row) => {
    const slots = Array.from({ length: 10 }, (_, i) => {
      const m = s && s[row] ? s[row][i] : null;
      const cls = ['slot'];
      if (!m) cls.push('empty');
      else if (m.title.length >= 7) cls.push('long');
      else if (m.lines.every((l) => l.startsWith('/macro'))) cls.push('nav');
      if (open === row && state.cursor[row] === i) cls.push('cursor');
      if (flash && flash.row === row && flash.i === i) cls.push('fired');
      const r = state.run;
      if (r && !r.done && r.origin.row === row && r.origin.i === i && r.origin.book === state.book && r.origin.set === state.set) cls.push('running');
      const uses = state.stats.uses[`${state.book}:${state.set}:${row}:${i}`];
      return `<div class="${cls.join(' ')}" data-row="${row}" data-i="${i}"><span class="n">${slotKey(i)}</span>`
        + `<span class="t">${m ? esc(m.title) : ''}</span>${m && m.placeholder ? '<span class="ph">!</span>' : ''}${uses ? `<span class="uses">${uses}</span>` : ''}</div>`;
    }).join('');
    const rc = open ? (open === row ? 'active' : 'inactive') : '';
    return `<div class="prow ${rc}"><div class="rowlabel">${row === 'ctrl' ? 'Ctrl' : 'Alt'}</div>${slots}</div>`;
  }).join('');
  el.innerHTML = `<div class="ptop"><span class="pbook">${esc(bookLabel(state.book))} &middot; ${state.book}</span><span class="tabs">${tabs}</span>`
    + `<span class="psetname">${esc(s ? s.name || '' : '')}</span>${pnote ? `<span class="pnote">${esc(pnote)}</span>` : ''}</div>${rows}`;
}

function entRow(e, extra = '') {
  const cls = ['ent', e.kind];
  if (e.claim) cls.push('claim-' + e.claim);
  if (!e.alive) cls.push('dead');
  if (state.target === e.id) cls.push('targeted');
  if (state.sub) {
    if (state.sub.list.includes(e.id)) cls.push('candidate');
    if (state.sub.list[state.sub.idx] === e.id) cls.push('sub');
  }
  return `<li class="${cls.join(' ')}" data-id="${e.id}"><span class="nm">${esc(e.name)}</span>${extra}</li>`;
}

function renderEntities() {
  const near = world.others.slice().sort((a, b) => a.dist - b.dist);
  $('#nearby-list').innerHTML = near.map((e) => {
    const meta = `<span class="meta">${e.kind === 'mob' ? `${e.alive ? e.hpp + '% &middot; ' : ''}` : e.job ? e.job + ' &middot; ' : ''}${e.dist.toFixed(1)}'</span>`;
    return entRow(e, meta + (e.kind === 'mob' && e.alive ? bar('mob', e.hpp) : ''));
  }).join('');
  $('#party-list').innerHTML = world.party.map((e) => {
    const hpp = hppOf(e);
    const mpp = e.kind === 'me' ? 0 : e.mpp;
    const meta = `<span class="meta">${e.job} &middot; ${hpp}%</span>`;
    return entRow(e, meta + `<div class="pbars">${bar('hp', hpp)}${bar('mp', mpp)}${bar('tp', (e.tp / 3000) * 100)}</div>`);
  }).join('');
}

const K = (label) => `<span class="k">${label}</span>`;
function renderHints() {
  let mode, items;
  const conf = settings.confirm === 'A' ? 'A' : 'B', canc = settings.confirm === 'A' ? 'B' : 'A';
  if (state.overlay) {
    mode = 'Menu';
    items = [`${K('▲▼')}Move`, `${K('◀▶')}Change`, `${K(conf)}Select`, `${K(canc)}Close`];
  } else if (state.sub) {
    mode = `Sub-target <${state.sub.mode}>`;
    items = [`${K('✚')}Choose`, `${K(conf)}Confirm`, `${K(canc)}Cancel macro`];
  } else if (state.palette) {
    mode = state.palette === 'ctrl' ? 'Ctrl palette' : 'Alt palette';
    items = [`${K('◀▶')}Slot`, `${K('▲▼')}Set`, `${K(conf)}Fire`, `${K('1-0')}Fire directly (keyboard)`];
  } else {
    mode = 'Field';
    items = [`${K('LT')}Ctrl`, `${K('RT')}Alt`, `${K('▲▼')}Party`, `${K('◀▶')}Nearby`, `${K(conf)}Engage`, `${K(canc)}Clear`,
      `${K('X')}Attack`, `${K('View')}Books`, `${K('Menu')}Options`, `${K('Y')}Help`, `${K('View+Menu')}Hold to quit`];
  }
  $('#hints').innerHTML = `<span class="mode">${esc(mode)}</span>` + items.map((i) => `<span>${i}</span>`).join('');
}

function renderChat() {
  $('#chat-lines').innerHTML = chatLines.slice(-40).map((l) =>
    `<div class="cl ${l.cls}"><span class="ts">${l.ts}</span>${fmt(l.text).replace(/♪/g, '<span class="call">♪</span>')}</div>`).join('');
}

/** Cheap periodic refresh: timers, bars and wait progress. */
function renderLive(t) {
  renderChips(t);
  const me = world.me;
  $('#vitals').innerHTML =
    `<div class="vital">HP ${Math.round(me.hp)} ${bar('hp', hppOf(me))}</div>`
    + `<div class="vital">TP ${Math.floor(me.tp)} ${bar('tp', (me.tp / 3000) * 100)}</div>`;
  const r = state.run;
  if (r && !r.done) {
    r.lines.forEach((l, i) => {
      if (l.state !== 'waiting') return;
      const w = document.querySelector(`#inspector li[data-i="${i}"] .wait`);
      if (w) w.style.width = `${clamp(((t - l.waitStart) / l.waitMs) * 100, 0, 100)}%`;
    });
  }
  if (t - (renderLive.slow || 0) > 1000) {
    renderLive.slow = t;
    renderEntities();
    const pad = $('#pad');
    const txt = padInfo ? `\u{1F3AE} ${padInfo}` : 'No controller: press a button on it';
    if (pad.textContent !== txt) { pad.textContent = txt; pad.className = padInfo ? 'ok' : ''; }
  }
}

// --- overlays ---------------------------------------------------------------------

let plans = [];
function settingItems() {
  return [
    { label: 'Confirm button', key: 'confirm', values: ['A', 'B'], show: (v) => (v === 'A' ? 'A (B cancels)' : 'B (A cancels)') },
    { label: 'Palette cursor when opened', key: 'cursorMemory', values: [true, false], show: (v) => (v ? 'Stays where it was (game)' : 'Back to slot 1') },
    { label: 'Cursor at the ends', key: 'cursorWrap', values: [true, false], show: (v) => (v ? 'Wraps 10 \u2194 1' : 'Stops') },
    { label: 'Show palette', key: 'showPalette', values: ['held', 'always'], show: (v) => (v === 'held' ? 'Only while held (game)' : 'Always (dimmed)') },
    { label: 'Palette bars', key: 'paletteRows', values: ['both', 'active'], show: (v) => (v === 'both' ? 'Ctrl and Alt' : 'Active bar only') },
    { label: 'Time (waits, locks)', key: 'speed', values: [1, 2, 4], show: (v) => `x${v}${v === 1 ? ' (real time)' : ''}` },
    { label: 'Weapon skills need 1000 TP', key: 'tpRule', values: [false, true], show: (v) => (v ? 'Yes (game)' : 'No (easier testing)') },
    { label: 'D-pad auto-repeat', key: 'repeat', values: [true, false], show: (v) => (v ? 'On' : 'Off') },
    { label: 'Sounds', key: 'sound', values: [true, false], show: (v) => (v ? 'On' : 'Off') },
    { label: 'Layout / plan', key: 'plan', values: plans.length ? [''].concat(plans) : [''], show: planName },
    { label: 'Reload macros from data/', action: () => { closeOverlay(); loadCodex(true); } },
    { label: 'Reset stats and world', action: () => { resetSession(); closeOverlay(); } },
    { label: 'Full screen', action: () => { document.documentElement.requestFullscreen && document.documentElement.requestFullscreen().catch(() => note('Full screen needs a key press or tap (browser rule); try F11.')); closeOverlay(); } },
    { label: 'Quit emulator', action: () => quit() },
    { label: 'Close', action: () => closeOverlay() },
  ];
}

/** "center/plan-20book.json" -> "Center, 20 books"; '' is whatever emulate was started with. */
function planName(v) {
  if (!v) return `Default (${codex && codex.plan ? planName(codex.plan) : 'start-up plan'})`;
  const layout = v.includes('/') ? v.split('/')[0] : 'classic';
  return `${layout[0].toUpperCase()}${layout.slice(1)}, ${/20book/.test(v) ? 20 : 40} books`;
}

function openOverlay(kind) {
  state.palette = null;
  state.overlay = { kind, sel: kind === 'books' ? state.book - 1 : 0 };
  render();
}
function closeOverlay() {
  state.overlay = null;
  $('#overlay').hidden = true;
  render();
}

function overlayPress(k) {
  const o = state.overlay;
  if (k === 'cancel' || (o.kind === 'help' && (k === 'confirm' || k === 'y')) || (o.kind === 'books' && k === 'back') || (o.kind === 'settings' && k === 'start')) {
    sfx.cancel();
    closeOverlay();
    return;
  }
  if (o.kind === 'books') {
    const n = codex.bookCount;
    const step = { left: -1, right: 1, up: -5, down: 5 }[k];
    if (step) { o.sel = wrap(o.sel + step, n); sfx.move(); }
    if (k === 'confirm') { state.book = o.sel + 1; sfx.set(); closeOverlay(); return; }
  } else if (o.kind === 'settings') {
    const items = settingItems();
    if (k === 'up' || k === 'down') { o.sel = wrap(o.sel + (k === 'up' ? -1 : 1), items.length); sfx.move(); }
    const it = items[o.sel];
    if ((k === 'left' || k === 'right' || k === 'confirm') && it.values) {
      const i = it.values.indexOf(settings[it.key]);
      settings[it.key] = it.values[wrap((i < 0 ? 0 : i) + (k === 'left' ? -1 : 1), it.values.length)];
      saveSettings();
      sfx.set();
      if (it.key === 'plan') loadCodex(true);
    } else if (k === 'confirm' && it.action) { it.action(); return; }
  }
  render();
}

function renderOverlay() {
  const o = state.overlay;
  const box = $('#overlay-box');
  $('#overlay').hidden = false;
  if (o.kind === 'books') {
    const cells = Array.from({ length: codex.bookCount }, (_, k) => {
      const n = k + 1;
      const managed = !!codex.books[String(n)];
      return `<div class="bk${managed ? ' managed' : ''}${n === state.book ? ' cur' : ''}${k === o.sel ? ' sel' : ''}" data-book="${n}"><span class="no">Book ${n}${managed ? '' : ' &middot; not in import'}</span>${esc(bookLabel(n))}</div>`;
    }).join('');
    box.innerHTML = `<h1>Macro books</h1><div class="bookgrid">${cells}</div><div class="ohelp">Switching book keeps the current set number, like <code>/macro book N</code>.</div>`;
  } else if (o.kind === 'settings') {
    const items = settingItems();
    box.innerHTML = `<h1>Options</h1><ul class="olist">${items.map((it, i) =>
      `<li class="${i === o.sel ? 'sel' : ''}${it.action ? ' action' : ''}" data-i="${i}"><span>${esc(it.label)}</span>${it.values ? `<span class="v">${esc(it.show(settings[it.key]))}</span>` : ''}</li>`).join('')}</ul>`
      + `<div class="ohelp">Settings are kept in this browser. Showing ${esc(codex ? `${codex.plan} (${codex.layout} layout)` : '')}.</div>`;
  } else {
    const issues = codex ? codex.errors.map((e) => `<div class="e">error: ${esc(e)}</div>`).concat(codex.warnings.map((w) => `<div class="w">warning: ${esc(w)}</div>`)).join('') : '';
    box.innerHTML = `<h1>Controls</h1><div class="helpgrid">
      <h3>Macro palette (as configured in 01 &sect;2)</h3>
      <div><span>Hold LT</span><span>Ctrl palette</span></div><div><span>Hold RT</span><span>Alt palette</span></div>
      <div><span>D-pad &#9664; &#9654;</span><span>Move along the row (wraps)</span></div><div><span>D-pad &#9650; &#9660;</span><span>Previous / next set</span></div>
      <div><span>${settings.confirm}</span><span>Fire the macro under the cursor</span></div><div><span>Release trigger</span><span>Close palette</span></div>
      <h3>Sub-targets &lt;stpt&gt; &lt;stpc&gt; &lt;st&gt; &lt;stnpc&gt;</h3>
      <div><span>D-pad &#9650; &#9660; / &#9664; &#9654;</span><span>Party members / everyone else</span></div><div><span>${settings.confirm} / ${settings.confirm === 'A' ? 'B' : 'A'}</span><span>Confirm / cancel the macro</span></div>
      <h3>Field</h3>
      <div><span>D-pad &#9650; &#9660;</span><span>Select party members</span></div><div><span>D-pad &#9664; &#9654;</span><span>Select NPCs, monsters, players</span></div><div><span>LB / RB</span><span>Cycle enemies</span></div>
      <div><span>X</span><span>Engage / disengage</span></div><div><span>RS click</span><span>Lock-on</span></div>
      <div><span>View</span><span>Macro book menu</span></div><div><span>Menu</span><span>Options</span></div>
      <div><span>Hold View + Menu</span><span>Quit the emulator</span></div>
      <h3>Keyboard</h3>
      <div><span>Q or Ctrl</span><span>Ctrl palette (hold)</span></div><div><span>E or Alt</span><span>Alt palette (hold)</span></div>
      <div><span>Arrows / Enter / Esc</span><span>D-pad / confirm / cancel</span></div><div><span>1-0 while held</span><span>Fire that slot directly</span></div>
      <div><span>F / Tab / B / O</span><span>Attack / next enemy / books / options</span></div><div><span>Touch</span><span>Tap slots, set tabs, targets</span></div>
      </div>
      <div class="ohelp">Action locks (approximate): job ability ${LOCK.ja}s, weapon skill ${LOCK.ws}s, ranged ${LOCK.ra}s, item ${LOCK.item}s; enchanted rings ${EQUIP_DELAY}s after equipping.
      A second action inside a lock fails, so a too-short &lt;wait n&gt; shows up in the log.</div>
      <div class="issues">${issues || '<div>No validation errors or warnings.</div>'}</div>`;
  }
}

// --- touch / mouse ------------------------------------------------------------------

document.addEventListener('click', (ev) => {
  const slot = ev.target.closest('.slot');
  const tab = ev.target.closest('.tab');
  const entEl = ev.target.closest('.ent[data-id]');
  const bk = ev.target.closest('.bk');
  const li = ev.target.closest('.olist li');
  if (state.overlay) {
    if (bk) { state.book = Number(bk.dataset.book); closeOverlay(); }
    else if (li) { state.overlay.sel = Number(li.dataset.i); overlayPress('confirm'); }
    else if (ev.target.id === 'overlay') closeOverlay();
    return;
  }
  if (state.sub && entEl) {
    const i = state.sub.list.indexOf(entEl.dataset.id);
    if (i >= 0) { state.sub.idx = i; subPress('confirm'); }
    return;
  }
  if (slot) {
    if (!state.palette) { state.stats.open = now(); state.stats.moves = 0; }
    fireSlot(slot.dataset.row, Number(slot.dataset.i), true);
    render();
  } else if (tab) { state.set = Number(tab.dataset.set); sfx.set(); render(); }
  else if (entEl && !state.engaged) { state.target = entEl.dataset.id; render(); }
});

// --- loading ------------------------------------------------------------------------

function resetSession() {
  cancelRun();
  world = makeWorld();
  Object.assign(state, { target: null, lockon: false, engaged: false, busyUntil: 0, equipset: null, equipped: {}, mounted: false, resting: false, following: null, vote: null, run: null, sub: null });
  state.stats = { open: 0, moves: 0, last: null, fires: 0, totalMoves: 0, uses: {} };
  state.lastTell = null;
  setTimeout(() => {
    state.lastTell = 'Rhaelle';
    log('Rhaelle>> hey, free for a Fenrir run later?', 'tell');
  }, 1500);
  render();
}

async function loadCodex(keepPlace) {
  try {
    const pr = await fetch('/api/plans');
    plans = (await pr.json()).plans;
    const wanted = new URLSearchParams(location.search).get('plan') || settings.plan;
    const q = wanted && plans.includes(wanted) ? `?plan=${encodeURIComponent(wanted)}` : '';
    const r = await fetch('/api/codex' + q);
    const data = await r.json();
    if (data.error) { fail(`Cannot load ${data.plan || 'plan'}: ${data.error}`); return; }
    codex = data;
  } catch (e) {
    fail(`Cannot reach the emulator server (${e.message}). Is ./macros.py emulate still running?`);
    return;
  }
  if (!keepPlace) { state.book = codex.start.book; state.set = codex.start.set; }
  state.book = clamp(state.book, 1, codex.bookCount);
  const nb = Object.keys(codex.books).length;
  log(`Loaded ${codex.plan}: ${codex.bookCount}-book layout, ${nb} books from the import.`, 'sys');
  for (const e of codex.errors) fail(`Validation: ${e}`);
  for (const w of codex.warnings) log(`Warning: ${w}`, 'shout');
  render();
}

// Scripted input for screenshots/tests: ?demo=lt,right,right,confirm,wait500,lt-
async function runDemo(spec) {
  for (const step of spec.split(',')) {
    const w = step.match(/^wait(\d+)$/);
    if (w) { await new Promise((r) => setTimeout(r, Number(w[1]))); continue; }
    const up = step.endsWith('-');
    const k = up ? step.slice(0, -1) : step;
    if (!BUTTONS.includes(k)) continue;
    if (k === 'lt' || k === 'rt') {
      kb[k] = !up;           // held state, so release() sees the other trigger
      prev[k] = !up;
      up ? release(k) : press(k);
    } else {
      press(k);
    }
    await new Promise((r) => setTimeout(r, 120));
  }
}

window.addEventListener('gamepadconnected', (e) => log(`Controller connected: ${e.gamepad.id}`, 'sys'));
window.addEventListener('gamepaddisconnected', () => log('Controller disconnected.', 'fail'));

// ?selftest: run every line of every placed macro through execLine and report
// exceptions and commands the emulator doesn't know. Read with --dump-dom.
function selfTest() {
  const out = { lines: 0, errors: [], unknown: [] };
  const origNote = note;
  for (const [bn, b] of Object.entries(codex.books)) {
    for (const [sn, s] of Object.entries(b.sets)) {
      for (const row of ['ctrl', 'alt']) {
        (s[row] || []).forEach((m, i) => {
          if (!m) return;
          for (const raw of m.lines) {
            state.target = 'm2'; state.engaged = true; state.busyUntil = 0; state.mounted = false;
            world.others.forEach((e) => { e.alive = true; e.hpp = 100; });
            const run = { lastst: 'p1' };
            const cmd = raw.replace(WAIT_RE, '').replace(new RegExp(ST_RE.source, 'gi'), '<lastst>');
            const before = chatLines.length;
            out.lines++;
            try { execLine(cmd, run); } catch (e) { out.errors.push(`${bn}/${sn}/${row}${i + 1}: ${raw}: ${e.message}`); }
            for (const l of chatLines.slice(before)) if (/not emulated/.test(l.text)) out.unknown.push(`${bn}/${sn}/${row}${i + 1}: ${raw}`);
          }
        });
      }
    }
  }
  const pre = document.createElement('pre');
  pre.id = 'selftest';
  pre.textContent = JSON.stringify(out);
  document.body.appendChild(pre);
}

(async function main() {
  log('Macro emulator. Hold LT/RT for the palettes; Y for help. Nothing here touches the game.', 'sys');
  render();
  await loadCodex(false);
  resetSession();
  requestAnimationFrame((t) => { lastTick = t; poll(); });
  const params = new URLSearchParams(location.search);
  if (params.has('selftest')) selfTest();
  const demo = params.get('demo');
  if (demo) runDemo(demo);
})();
