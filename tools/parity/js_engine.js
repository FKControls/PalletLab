// Loads the engine from the original single-file app (legacy/PalletLab.html) into Node,
// with just enough DOM stubbed out to evaluate it. Used only by the parity tests.
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
function load() {
  const html = fs.readFileSync(path.join(__dirname, '../../legacy/PalletLab.html'), 'utf8');
  let js = html.slice(html.indexOf('<script>') + 8, html.lastIndexOf('</script>'));
  js = js.slice(0, js.indexOf('/* ================= boot ================= */'));
  const el = () => new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => '' : el()), apply: () => el(), set: () => true });
  const store = {};
  const ctx = {
    console, Math, JSON, Date, Map, Set, Array, Object, String, Number, Infinity, NaN, isFinite, parseFloat, Symbol, Proxy,
    document: el(), window: {}, navigator: el(), matchMedia: () => ({ matches: false }), getComputedStyle: () => ({ getPropertyValue: () => '' }),
    localStorage: { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v } },
    requestAnimationFrame: () => 0, cancelAnimationFrame: () => 0, performance: { now: () => 0 }, setTimeout: () => 0, clearTimeout: () => 0,
  };
  vm.createContext(ctx);
  // Expose the let/const bindings we need on the context object.
  js += '\n;globalThis.__E={get P(){return P},set P(v){P=v},UI,GEN,defaultProject,seedProject,computeCandidates,analyse,getSim,msData,curCode,zones,cupIssues,gripIssues,cupGeom,autoCupCount,zoneCupsRel,effectiveGroups,groupPlan,seqLabels,convLabels,rowsOf,physics,stackPlan,patIssues,buildSteps,get STEPS(){return STEPS},migrateEquip,migrateGripper,autoGroup,buildStackFrom,fillLayers,applyPadRule,rebuildZones,fitFrame,sortGroups,setEquip,specChanged,commit,setPath,isConv,isMech,cycleEst,PLAN,SIMC,MS,PHYS,toast:()=>0};';
  vm.runInContext(js, ctx, { filename: 'PalletLab.html' });
  const E = ctx.__E;
  // UI rendering hooks are not needed here.
  vm.runInContext('renderAll=function(){};renderPanel=function(){};toast=function(){};autosave=function(){};', ctx);
  return E;
}
module.exports = { load };
