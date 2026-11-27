// Applies edit actions with the ORIGINAL engine; tests/test_parity.py repeats them in Python.
'use strict';
const { load } = require('./js_engine.js');
const ACTIONS = [
  ['set_equip', { equip: 'conv' }, E => E.setEquip('conv')],
  ['set_equip', { equip: 'cmp' }, E => E.setEquip('cmp')],
  ['set_equip', { equip: 'robot1' }, E => E.setEquip('robot1')],
  ['cand_stack', { index: 0 }, E => { E.buildStackFrom(E.UI.cands[0].items); E.commit(); }],
  ['cand_stack', { index: 2 }, E => { E.buildStackFrom(E.UI.cands[2].items); E.commit(); }],
  ['cand_stack', { index: 4 }, E => { E.buildStackFrom(E.UI.cands[4].items); E.commit(); }],
  ['set_field', { path: 'pallet.L', value: 1200 }, E => { E.setPath(E.P, 'pallet.L', 1200); E.specChanged(); }],
  ['set_field', { path: 'box.L', value: 450 }, E => { E.setPath(E.P, 'box.L', 450); E.specChanged(); }],
  ['set_field', { path: 'pad.rule', value: 'all' }, E => { E.setPath(E.P, 'pad.rule', 'all'); E.applyPadRule(); E.specChanged(); }],
  ['set_field', { path: 'cell.side', value: 'E' }, E => { E.setPath(E.P, 'cell.side', 'E'); E.P.patterns.forEach(E.sortGroups); E.specChanged(); }],
  ['preset', { kind: 'grid' }, E => { const pr = E.P.gripper.preset; pr.kind = 'grid'; E.rebuildZones(); E.commit(); }],
  ['set_field', { path: 'gripper.preset.n', value: 3 }, E => { E.setPath(E.P, 'gripper.preset.n', 3); E.specChanged(); }],
  ['grp_auto', {}, E => { E.autoGroup(E.P.patterns[0]); E.commit(); }],
  ['layer_fill', {}, E => { E.P.pad.rule = 'everyN'; E.P.pad.n = 3; const seq = []; E.P.layers.forEach(l => { if (!seq.includes(l.pat)) seq.push(l.pat) }); E.fillLayers(seq); E.commit(); }, { prep: P => { P.pad.rule = 'everyN'; P.pad.n = 3; } }],
];
const out = [];
for (const [name, args, fn, extra] of ACTIONS) {
  const E = load();
  E.seedProject(); E.buildSteps(); E.computeCandidates(); E.UI.zc = E.zones().length;
  const before = JSON.parse(JSON.stringify(E.P));
  if (extra && extra.prep) extra.prep(before);
  fn(E);
  out.push({ name, args, before, after: JSON.parse(JSON.stringify(E.P)), layer: E.UI.layer });
}
process.stdout.write(JSON.stringify(out));
