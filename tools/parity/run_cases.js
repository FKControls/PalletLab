// Builds test projects with the ORIGINAL engine and prints what it computes for each,
// so tests/test_parity.py can check the Python engine gives the same answers.
'use strict';
const { load } = require('./js_engine.js');

const SCENARIOS = {
  seed: E => {},
  north_pads_all: E => { E.P.cell.side = 'N'; E.P.pad.rule = 'all'; E.P.pad.top = false; E.applyPadRule(); E.specChanged(); },
  tray_eur: E => { Object.assign(E.P.box, { L: 600, W: 400, H: 150, kg: 9 }); Object.assign(E.P.pallet, { L: 1200, W: 800, H: 144 }); E.specChanged(); E.computeCandidates(); E.buildStackFrom(E.UI.cands.find(c => c.best).items); E.specChanged(); },
  grid4: E => { E.P.gripper.preset = { kind: 'grid', n: 4, gap: 0, rows: 2, cols: 2 }; E.rebuildZones(); E.P.patterns.forEach(E.autoGroup); E.specChanged(); },
  robot1: E => { E.setEquip('robot1'); },
  conv: E => { E.setEquip('conv'); E.P.target = 'mechS7'; },
  conv_csv: E => { E.setEquip('conv'); E.P.target = 'mechCSV'; E.P.pad.rule = 'everyN'; E.P.pad.n = 2; E.applyPadRule(); },
  cmp: E => { E.setEquip('cmp'); E.P.target = 'mechJSON'; },
  cmp_s7: E => { E.setEquip('cmp'); E.P.target = 'mechS7'; },
  norot_column: E => { E.P.box.rot = false; E.P.patterns.forEach(p => p.boxes.forEach(b => b.rot = 0)); E.specChanged(); E.computeCandidates(); E.buildStackFrom(E.UI.cands[1].items); E.specChanged(); },
  overhang_falls: E => { E.P.pallet.oh = 60; E.specChanged(); const p = E.P.patterns[E.P.patterns.length - 1]; p.boxes.forEach((b, i) => { if (i < 3) b.x += 230; }); E.sortGroups(p); E.P.target = 'kuka'; },
  clamp_east_far: E => { Object.assign(E.P.gripper, { type: 'clamp', preset: { kind: 'y', n: 1, gap: 0, rows: 1, cols: 1 }, auto: true }); E.rebuildZones(); E.P.cell.side = 'E'; E.P.cell.inDir = 'y'; E.P.cell.baseAuto = false; E.P.cell.bx = 3000; E.P.cell.by = 3000; E.P.patterns.forEach(E.autoGroup); E.specChanged(); E.P.target = 'fanuc'; },
  manual_cups: E => { const z = E.P.gripper.zones[0]; z.cups = [{ x: 0, y: 0 }, { x: 20, y: 0 }, { x: 170, y: 100 }]; E.P.gripper.zones[1].nx = 2; E.P.gripper.zones[1].ny = 1; E.P.target = 'ur'; },
  seq_groups: E => { const p = E.P.patterns[0]; p.groups.forEach(g => { g.mode = 'seq'; g.flip = !g.flip; }); E.P.target = 'siemens'; },
  json_out: E => { E.P.target = 'json'; E.P.name = 'Ünïcode × name · test'; },
  csv_out: E => { E.P.target = 'csv'; E.P.cell.side = 'W'; E.P.patterns.forEach(E.sortGroups); },
  pinwheel: E => { Object.assign(E.P.box, { L: 380, W: 280, H: 300, kg: 15 }); E.specChanged(); E.computeCandidates(); E.buildStackFrom(E.UI.cands.find(c => c.name === 'Pinwheel').items); E.specChanged(); },
  half_pallet_3zone: E => { Object.assign(E.P.pallet, { L: 800, W: 600, H: 144, maxH: 1400, maxKg: 500 }); E.P.gripper.preset = { kind: 'y', n: 3, gap: 10, rows: 2, cols: 2 }; E.rebuildZones(); E.specChanged(); E.computeCandidates(); E.buildStackFrom(E.UI.cands[0].items); E.specChanged(); },
};

const out = {};
for (const [name, fn] of Object.entries(SCENARIOS)) {
  const E = load();
  E.seedProject(); E.buildSteps(); E.computeCandidates();
  fn(E);
  E.migrateEquip(E.P); E.buildSteps(); E.computeCandidates(); E.PLAN.clear();
  const project = JSON.parse(JSON.stringify(E.P));
  const A = E.analyse();
  const r = { project, steps: E.STEPS.map(s => s.k), cands: E.UI.cands, list: A.list, est: A.est,
    sp: { stackH: A.sp.stackH, totalH: A.sp.totalH, kg: A.sp.kg, boxes: A.sp.boxes, pads: A.sp.pads, rows: A.sp.rows.map(x => ({ i: x.i, zb: x.zb, zt: x.zt, n: x.n })) },
    boxIss: Object.fromEntries([...A.boxIss].map(([k, m]) => [k, Object.fromEntries(m)])),
    falls: [...E.physics().falls.entries()].map(([k, f]) => ({ k, kind: f.kind, axis: f.axis, dir: f.dir, pivot: f.pivot, ground: f.ground, land: f.land })),
    cupIssues: (() => { const c = E.cupIssues(); return { cups: Object.fromEntries(c.cups), zones: c.zones }; })(),
    patterns: {} };
  for (const p of E.P.patterns) {
    const lab = E.isConv() ? E.convLabels(p) : E.seqLabels(p);
    r.patterns[p.id] = { lab: Object.fromEntries(lab.lab), groups: E.effectiveGroups(p).map(g => { const pl = E.groupPlan(p, g); return { id: g.id, boxIds: g.boxIds, flip: !!g.flip, drops: pl.drops, warn: pl.warn }; }),
      rows: E.isConv() ? (E.rowsOf(p) || null) && E.rowsOf(p).map(b => ({ y0: b.y0, y1: b.y1, x0: b.x0, x1: b.x1, al: b.al, c: b.c })) : null };
  }
  if (E.isMech()) { const D = E.msData(); r.ms = { T: D.T, lay: D.lay, kind: D.kind }; }
  else { const S = E.getSim(); r.sim = { T: S.T, picks: S.picks, unreach: S.unreach, nsegs: S.segs.length, segs: S.segs.slice(0, 40), cases: S.cases.slice(0, 20).map(c => ({ ...c, b: c.b.id, release: c.release === Infinity ? null : c.release })), pads: S.pads, conv: S.conv, G: S.G } }
  r.code = {};
  const targets = E.isMech() ? ['mechS7', 'mechCSV', 'mechJSON'] : ['abb', 'kuka', 'fanuc', 'ur', 'siemens', 'csv', 'json'];
  for (const t of targets) { E.P.target = t; const c = E.curCode(); r.code[t] = { text: c.text, file: c.file }; }
  E.P.target = project.target;
  out[name] = r;
}
process.stdout.write(JSON.stringify(out));
