"use strict";
/* PalletLab thin client: state, server calls and read-only views of what the server worked out.
   The browser draws and handles input. Every calculation and every change to the project
   happens on the server (backend/app/engine), which sends back the project and a `derived`
   payload with everything needed to draw it. */

const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const D2R=Math.PI/180;
const r1=v=>Math.round(v*2)/2;
const fmt=(v,d=0)=>Number(v).toLocaleString('en-AU',{minimumFractionDigits:d,maximumFractionDigits:d});
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const GCOL=['#2f7dd1','#e0662f','#2f9e6a','#9b4fd1','#c99a00','#d12f7d','#2fb0c4','#7a8f2a','#b5651d','#5a6fd6'];
const VTITLE={equip:'Equipment',msim:'Machine simulation',case:'Case',pallet:'Pallet',grip:'Gripper, seen from below','2d':'Layer, top view','3d':'Pallet, 3D',sim:'Robot simulation',code:'Recipe and machine file'};
const LIBF={box:['name','L','W','H','kg','maxLoad','label','rot'],pallet:['name','L','W','H','kg','oh','maxH','maxKg'],pad:['name','t','kg'],gripper:['name','type','preset','margin','kg','hgt','cupD','cupPitch','cupMargin','cupKg','auto','zones','L','W'],machine:['equip','cell','mech']};
const LIBN={box:'case',pallet:'pallet',pad:'pad',gripper:'gripper',machine:'machine'};

/* ---------------- state ---------------- */
let P=null;            // the project document (owned by the server, mirrored here)
let D=null;            // everything the server derived from P (see backend/app/engine/derive.py)
let LIB={box:[],pallet:[],pad:[],gripper:[],machine:[]};
let META={EQ:{},GEN:{}};
let ME=null;           // the logged-in user
let STEPS=[];
let EQ={};
const DOC={id:null,version:null,saved:null,name:''};   // the saved project this edit came from
let PROJECTS=null,FILES=null;
const UI={open:new Set(),allIss:false,step:0,view:'3d',layer:0,sel:new Set(),snap:true,ghost:true,showGrip:true,focusGroup:null,full:true,gsel:-1,gcup:null,gsnap:true,v3:{yaw:-38,pitch:32},vm:{yaw:-38,pitch:30},cands:[],A:null};
let undoStack=[],redoStack=[];
const snap=()=>JSON.stringify(P);
const canEdit=()=>!!ME&&ME.role!=='viewer';

/* ---------------- server calls ---------------- */
async function api(method,url,body){
  const opt={method,headers:{'X-PalletLab':'1'},credentials:'same-origin'};
  if(body!==undefined){opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(body)}
  let r;try{r=await fetch(url,opt)}catch(e){throw new Error('The PalletLab server cannot be reached. Check your connection.')}
  if(r.status===401){location.href='/login.html?next='+encodeURIComponent(location.pathname+location.search);throw new Error('Please log in.')}
  const ct=r.headers.get('content-type')||'';const data=ct.includes('json')?await r.json():await r.text();
  if(!r.ok){const e=new Error((data&&data.detail&&(typeof data.detail==='string'?data.detail:data.detail.map(d=>d.msg).join('; ')))||`Request failed (${r.status})`);e.status=r.status;throw e}
  return data}

function uiCtx(){return{layer:UI.layer,sel:[...UI.sel],focusGroup:UI.focusGroup,gsel:UI.gsel,gcup:UI.gcup}}
function includes(){const v=UI.view,k=STEPS[UI.step]&&STEPS[UI.step].k;const inc=[];if(v==='sim')inc.push('sim');if(v==='msim')inc.push('msim');if(v==='code'||k==='transfer')inc.push('code');return inc}

let chain=Promise.resolve(),busyN=0;
function queue(fn){const p=chain.then(fn,fn);chain=p.catch(()=>{});return p}
function setBusy(d){busyN+=d;document.body.classList.toggle('busy',busyN>0)}

/* Apply a server reply: new project, view model, UI hints and messages. */
function applyReply(r,panel=true){
  P=r.project;setDerived(r.derived);
  if(r.ui){UI.layer=r.ui.layer;UI.sel=new Set(r.ui.sel||[]);UI.focusGroup=r.ui.focusGroup;UI.gsel=r.ui.gsel==null?-1:r.ui.gsel;UI.gcup=r.ui.gcup||null}
  (r.messages||[]).forEach(m=>toast(m));
  saveDraft();renderAll(panel)}

/* Send an edit to the server. `undo` records the current project first. */
function act(action,args={},{undo=true,panel=true,base=null}={}){
  return queue(async()=>{
    const before=base||snap();setBusy(1);
    try{const r=await api('POST','/api/engine/action',{project:P,ui:uiCtx(),action,args,include:includes()});
      if(undo&&JSON.stringify(r.project)!==before){undoStack.push(before);if(undoStack.length>150)undoStack.shift();redoStack=[]}
      applyReply(r,panel);return r}
    catch(e){toast(e.message);try{P=JSON.parse(before)}catch(x){}renderAll(true);throw e}
    finally{setBusy(-1)}})}

/* Ask the server to work out the current project again (after undo, opening a file, or a view that needs more data). */
function evaluate(panel=true){
  return queue(async()=>{setBusy(1);
    try{const r=await api('POST','/api/engine/evaluate',{project:P,ui:uiCtx(),include:includes()});applyReply({...r,messages:[]},panel)}
    catch(e){toast(e.message)}finally{setBusy(-1)}})}

function needData(){const inc=includes();return inc.some(k=>!D||!D[k])}

function undo(){if(!undoStack.length)return;redoStack.push(snap());P=JSON.parse(undoStack.pop());evaluate()}
function redo(){if(!redoStack.length)return;undoStack.push(snap());P=JSON.parse(redoStack.pop());evaluate()}

/* A draft of unsaved work is kept in this browser so a reload doesn't lose it. */
const DRAFT_KEY='palletlab.draft.v3';
function saveDraft(){try{localStorage.setItem(DRAFT_KEY,JSON.stringify({user:ME&&ME.id,doc:{id:DOC.id,version:DOC.version,saved:DOC.saved},project:P}))}catch(e){}}
function loadDraft(){try{const o=JSON.parse(localStorage.getItem(DRAFT_KEY)||'null');if(o&&o.project&&o.user===(ME&&ME.id))return o}catch(e){}return null}
const isDirty=()=>DOC.saved!==snap();

/* ---------------- read-only views of the derived data ---------------- */
let AD=null; // adapters built from D
function setDerived(d){D=d;STEPS=d.steps;if(UI.step>=STEPS.length)UI.step=STEPS.length-1;UI.cands=d.cands;
  const A=d.analysis,boxIss=new Map();Object.entries(A.boxIss).forEach(([k,m])=>boxIss.set(+k,new Map(Object.entries(m))));
  UI.A={list:A.list,boxIss,get sp(){return stackPlan()},est:A.est,off:A.off,bestN:A.bestN,util:A.util};
  const falls=new Map();d.physics.falls.forEach(f=>falls.set(f.key,f));
  AD={falls,physSig:JSON.stringify(d.physics.falls.map(f=>[f.key,f.ground,f.kind])),pats:new Map(Object.entries(d.patterns))};
  if(d.sim)d.sim.cases.forEach(c=>{if(c.release==null)c.release=Infinity})}

const isRobot=()=>!P||!P.equip||P.equip[0]==='r',isConv=()=>!!P&&P.equip==='conv',isCMP=()=>!!P&&P.equip==='cmp',isMech=()=>isConv()||isCMP();
const SI=k=>STEPS.findIndex(s=>s.k===k);
const pat=id=>P.patterns.find(p=>p.id===id);
function curPat(){const l=P.layers[UI.layer];return(l&&pat(l.pat))||P.patterns[0]}
function boxMap(p){const m=new Map();p.boxes.forEach(b=>m.set(b.id,b));return m}
function U(){const o=+P.pallet.oh||0;return{x0:-o,y0:-o,x1:P.pallet.L+o,y1:P.pallet.W+o}}
function dimsRot(rot){return(((Math.round(rot)%180)+180)%180)!==0?[P.box.W,P.box.L]:[P.box.L,P.box.W]}
function rectOf(b){const[w,h]=dimsRot(b.rot);return{x0:b.x-w/2,x1:b.x+w/2,y0:b.y-h/2,y1:b.y+h/2}}
function ovl(a,b,e=0.5){return a.x0<b.x1-e&&b.x0<a.x1-e&&a.y0<b.y1-e&&b.y0<a.y1-e}
function rotV(x,y,a){const c=Math.cos(a*D2R),s=Math.sin(a*D2R);return{x:x*c-y*s,y:x*s+y*c}}
function normDeg(a){a=((a%360)+360)%360;return a>180?a-360:a}

// Gripper zones as drawn. Positions come from the project (so a zone being dragged moves at once);
// the automatic cup layout and every check come from the server.
const zones=()=>(P.gripper.zones.length?P.gripper.zones:[{x:0,y:0,rot:0}]).map((z,k)=>{const r=(((z.rot||0)%180)+180)%180?90:0,dz=D&&D.zones[k];
  return{x:+z.x,y:+z.y,rot:r,w:r?P.box.W:P.box.L,h:r?P.box.L:P.box.W,nx:z.nx|0,ny:z.ny|0,cups:Array.isArray(z.cups)?z.cups:null,auto:dz?dz.cupsRel:[],autoCount:dz?dz.autoCount:[1,1]}});
function zoneCupsRel(z){return z.cups?z.cups.map(c=>({x:+c.x,y:+c.y})):z.auto}
function autoCupCount(z){return z.autoCount}
function cupGeom(){return D?D.cupGeom:{d:60,pt:95,m:20}}
function cupIssues(){const c=D?D.cupIssues:{cups:{},zones:[]};return{cups:new Map(Object.entries(c.cups)),zones:c.zones}}
function gripIssues(){return{bad:new Set(D?D.gripIssues.bad:[]),out:new Set(D?D.gripIssues.out:[])}}
function zoneRect(z){return{x0:z.x-z.w/2,x1:z.x+z.w/2,y0:z.y-z.h/2,y1:z.y+z.h/2}}
const EMPTY_PAT={issues:{over:[],out:[],outMM:{}},lab:{},gi:{},groups:[],rows:null};
const dpat=p=>(AD&&p&&AD.pats.get(p.id))||EMPTY_PAT;
function patIssues(p){const i=dpat(p).issues;return{over:new Set(i.over),out:new Set(i.out),outMM:new Map(Object.entries(i.outMM))}}
function seqLabels(p){const d=dpat(p);return{lab:new Map(Object.entries(d.lab)),gi:new Map(Object.entries(d.gi))}}
const convLabels=seqLabels;
function effectiveGroups(p){return dpat(p).groups}
function groupPlan(p,g){const e=dpat(p).groups.find(x=>x.id===g.id);const pl=e?e.plan:{drops:[],zoneOf:{},warn:[],resid:0,mixed:false};return{...pl,zoneOf:new Map(Object.entries(pl.zoneOf))}}
function rowsOf(p){const r=dpat(p).rows;if(!r)return null;const m=boxMap(p);return r.map(x=>({...x,items:x.ids.map(id=>({b:m.get(id)})).filter(i=>i.b)}))}
function stackPlan(){const s=D.analysis.sp;return{...s,rows:s.rows.map(r=>({...r,l:P.layers[r.i]||{pat:r.pat,pad:r.pad},p:r.hasPat?pat(r.pat):undefined}))}}
const PHYS={get sig(){return AD?AD.physSig:''}};
function physics(){return{falls:AD?AD.falls:new Map(),count:AD?AD.falls.size:0}}
function approachVec(){return D?D.approach:{x:0,y:0}}
function usesPads(){return D?D.usesPads:false}
function cycleEst(){return D.analysis.est}
function getSim(){return D.sim}
function msData(){return D.msim||{kind:isConv()?'conv':'cmp',segs:[],T:0,end:[0,0],lay:[],PP:{x:-450,y:0}}}
function curCode(){const c=D.code;return{g:{name:c.name,sub:c.sub,ext:c.ext,how:c.how},text:c.text,file:c.file}}
const targetsFor=()=>(D?D.targets:[]).map(t=>t.key);
function genMeta(k){return META.GEN[k]||{name:k,sub:''}}

/* Robot kinematics, used only to draw the arm (the reach check itself runs on the server). */
function ik(T,G){const PH=P.pallet.H,dx=T.x-G.bx,dy=T.y-G.by,rh=Math.hypot(dx,dy),th=Math.atan2(dy,dx),S={r:G.a1,z:G.h1},Wt={r:rh-G.a4,z:T.z+PH+G.toolH+G.dW};
  const vx=Wt.r-S.r,vz=Wt.z-S.z,d=Math.hypot(vx,vz),max=G.L2+G.L3-0.5,min=Math.abs(G.L2-G.L3)+200,ok=d<=max&&d>=min&&Wt.r>G.a1;
  const dd=Math.min(max,Math.max(min,d)),phi=Math.atan2(vz,vx),beta=Math.acos(Math.min(1,Math.max(-1,(G.L2*G.L2+dd*dd-G.L3*G.L3)/(2*G.L2*dd)))),al=phi+beta;
  const E={r:S.r+G.L2*Math.cos(al),z:S.z+G.L2*Math.sin(al)},ux=Wt.r-E.r,uz=Wt.z-E.z,ul=Math.hypot(ux,uz)||1,Wp={r:E.r+G.L3*ux/ul,z:E.z+G.L3*uz/ul},Fp={r:Wp.r+G.a4,z:Wp.z-G.dW};
  const ca=Math.cos(th),sa=Math.sin(th);return{ok,th,S,E,W:Wp,F:Fp,Fw:{x:G.bx+Fp.r*ca,y:G.by+Fp.r*sa,z:Fp.z-PH}}}

/* Falling-case animation for the gravity check (the server decides which cases fall and where they land). */
const TIP_A=7,TIP_T=Math.sqrt(Math.PI/TIP_A);
function fallXform(f,t){const b=f.b,a=b.rot*D2R,c0=[b.x,b.y,f.zb+f.H/2],ax=[Math.cos(a),Math.sin(a),0],ay=[-Math.sin(a),Math.cos(a),0],az=[0,0,1],g=9810;t=Math.max(0,t);
  if(f.kind==='drop'){const dz=Math.min(f.zb-f.ground,0.5*g*t*t);return{c:[c0[0],c0[1],c0[2]-dz],ax,ay,az}}
  const th=Math.min(Math.PI/2,0.5*TIP_A*t*t),drop=t>TIP_T?Math.min(f.zb-f.ground,0.5*g*(t-TIP_T)**2):0,C=Math.cos(th),S=Math.sin(th),d=f.dir,i=f.axis==='x'?0:1;
  const rot=v=>{const r=v.slice();r[i]=v[i]*C+d*v[2]*S;r[2]=-d*v[i]*S+v[2]*C;return r},piv=[0,0,f.zb];piv[i]=f.pivot;
  const rel=[c0[0]-piv[0],c0[1]-piv[1],c0[2]-piv[2]],rr=rot(rel),c=[piv[0]+rr[0],piv[1]+rr[1],piv[2]+rr[2]-drop];return{c,ax:rot(ax),ay:rot(ay),az:rot(az)}}
function fallDur(f){return f.delay+(f.kind==='tip'?TIP_T:0)+Math.sqrt(2*Math.max(0,f.zb-f.ground)/9810)}

/* ---------------- small UI helpers ---------------- */
let toastT=0;function toast(m){let t=$('.toast');if(!t){t=document.createElement('div');t.className='toast';t.setAttribute('role','status');document.body.appendChild(t)}t.textContent=m;t.hidden=false;clearTimeout(toastT);toastT=setTimeout(()=>t.hidden=true,3200)}
function copyText(el){navigator.clipboard.writeText(el.value).then(()=>toast('Copied')).catch(()=>{el.select();toast('Press Ctrl+C to copy the selected text')})}
function download(url){const a=document.createElement('a');a.href=url;a.download='';document.body.appendChild(a);a.click();a.remove()}
function saveTextFile(name,text){try{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain'}));a.download=name;document.body.appendChild(a);a.click();a.remove()}catch(e){toast('Saving is blocked here. Use Copy instead.')}}
const when=iso=>{if(!iso)return'';const d=new Date(iso);return d.toLocaleString('en-AU',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})};
