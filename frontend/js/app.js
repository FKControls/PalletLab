"use strict";
/* Wiring: buttons, keys and panels send actions to the server; projects, files and boot. */

const rotateSel=()=>act('rotate_sel'),deleteSel=()=>act('delete_sel'),addBox=()=>act('add_box'),dupSel=()=>act('dup_sel');
const transformPat=(fx,fy)=>act('transform',{fx,fy}),nudge=(dx,dy,free)=>act('nudge',{dx,dy,free:!!free});
const groupSel=()=>act('group_sel'),ungroupSel=()=>act('ungroup_sel');
const addZone=()=>act('zone_add'),rotZone=()=>act('zone_rot'),delZone=k=>act('zone_del',k==null?{}:{k});
const nudgeZone=(dx,dy)=>act('zone_nudge',{dx,dy}),addCup=()=>act('cup_add'),delCup=()=>act('cup_del');
const resetCups=k=>act('cup_reset',k==null?{}:{k}),copyCupsAll=()=>act('cup_copy_all'),nudgeCup=(dx,dy)=>act('cup_nudge',{dx,dy});

function buildSteps(){}
function setView(v){UI.view=v;renderViewBar();renderViews();renderStatus()}

/* ---------------- projects in the database ---------------- */
async function loadLib(){try{LIB=await api('GET','/api/library')}catch(e){toast(e.message)}}
async function loadProjects(){try{PROJECTS=await api('GET','/api/projects');if(STEPS[UI.step]&&STEPS[UI.step].k==='transfer')renderPanel()}catch(e){PROJECTS=[];toast(e.message)}}
async function loadFiles(){if(!DOC.id){FILES=[];return}try{FILES=await api('GET',`/api/projects/${DOC.id}/files`);if(STEPS[UI.step]&&STEPS[UI.step].k==='transfer')renderPanel()}catch(e){FILES=[]}}
function setDoc(d){DOC.id=d?d.id:null;DOC.version=d?d.version:null;DOC.saved=d?JSON.stringify(d.project):null;FILES=null;renderDocState()}
function renderDocState(){const el=$('#docState');if(!el)return;el.className='pill '+(!DOC.id?'warn':isDirty()?'warn':'ok');el.textContent=!DOC.id?'Not saved':isDirty()?`Unsaved · v${DOC.version}`:`Saved · v${DOC.version}`}

async function saveProject({note='',copy=false}={}){
  if(!canEdit()){toast('Your account can view projects but not change them.');return false}
  await chain;
  try{const d=(DOC.id&&!copy)?await api('PUT',`/api/projects/${DOC.id}`,{project:P,note,baseVersion:DOC.version}):await api('POST','/api/projects',{project:P,note});
    setDoc(d);P=d.project;PROJECTS=null;saveDraft();toast(`${d.name} saved as version ${d.version}`);renderAll(true);return true}
  catch(e){if(e.status===409){openConflict(e.message)}else toast(e.message);return false}}

async function openProject(id,version){
  if(isDirty()&&!confirm('You have unsaved changes. Open another project anyway?'))return;
  try{const d=await api('GET',`/api/projects/${id}`);setDoc(d);P=d.project;
    if(version&&version!==d.version){const v=await api('GET',`/api/projects/${id}/versions/${version}`);P=v.project;toast(`Opened version ${version}. Saving makes it the latest version.`)}
    undoStack=[];redoStack=[];UI.layer=0;UI.sel.clear();UI.focusGroup=null;closeModal();await evaluate();setStep(0)}
  catch(e){toast(e.message)}}

async function newProject(){
  if(isDirty()&&!confirm('Start a new project? Unsaved changes to this one will be lost.'))return;
  try{const r=await api('POST','/api/engine/new',{});setDoc(null);undoStack=[];redoStack=[];applyReply(r);setStep(0);toast('New project started.')}catch(e){toast(e.message)}}

async function saveMachineFile(){
  if(!canEdit()){toast('Your account can view projects but not change them.');return}
  if(!DOC.id||isDirty()){if(!await saveProject({note:'Saved to make a machine file'}))return}
  try{const f=await api('POST',`/api/projects/${DOC.id}/files`,{target:P.target});download(`/api/files/${f.id}/download`);FILES=null;
    toast(`${f.filename} saved from version ${f.version}${f.blockingIssues?`, with ${f.blockingIssues} blocking problem${f.blockingIssues>1?'s':''}`:''}`);loadFiles()}
  catch(e){toast(e.message)}}

/* ---------------- modals ---------------- */
function modal(title,html){$('#modalTitle').textContent=title;$('#modalBody').innerHTML=html;$('#modal').hidden=false;const f=$('#modalBody input,#modalBody button');if(f)f.focus()}
function closeModal(){$('#modal').hidden=true}

async function openOpenModal(archived=false){
  modal('Open project',`<div class="mrow"><input class="in" id="pq" placeholder="Search name, product code or customer" style="flex:1"><label class="check"><input type="checkbox" id="parch" ${archived?'checked':''}> Archived</label>${canEdit()?'<button class="btn" id="pimport">Import file…</button>':''}</div><div id="plist" class="plist"><p class="hint">Loading…</p></div>`);
  const draw=async()=>{try{const q=$('#pq').value.trim(),list=await api('GET',`/api/projects?q=${encodeURIComponent(q)}&archived=${$('#parch').checked}`);
    $('#plist').innerHTML=list.length?`<table class="tbl"><thead><tr><th>No.</th><th>Recipe</th><th>Machine</th><th>Ver.</th><th>Saved</th><th></th></tr></thead><tbody>${list.map(p=>`<tr><td class="mono">${p.recipeNo}</td><td><b>${esc(p.name)}</b>${p.productCode?`<br><span class="hint">${esc(p.productCode)}${p.customer?' · '+esc(p.customer):''}</span>`:''}</td><td>${esc((EQ[p.equip]||{t:p.equip}).t)}</td><td class="mono">v${p.version}</td><td class="hint">${esc(when(p.updatedAt))}<br>${esc(p.updatedBy||'')}</td>
      <td style="white-space:nowrap"><button class="btn sm primary" data-open="${p.id}">Open</button> <button class="btn sm" data-vers="${p.id}">Versions</button> <button class="btn sm" data-exp="${p.id}" title="Download as a .palletlab.json file">Export</button>${canEdit()?` <button class="btn sm" data-arch="${p.id}" data-a="${!p.archived}">${p.archived?'Restore':'Archive'}</button>`:''}</td></tr><tr class="vrow" id="vr_${p.id}" hidden><td></td><td colspan="5"></td></tr>`).join('')}</tbody></table>`:'<p class="hint">No projects found.</p>'}catch(e){$('#plist').innerHTML=`<p class="hint">${esc(e.message)}</p>`}};
  let t=0;$('#pq').oninput=()=>{clearTimeout(t);t=setTimeout(draw,250)};$('#parch').onchange=draw;
  if($('#pimport'))$('#pimport').onclick=()=>$('#fileIn').click();
  $('#plist').onclick=async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
    if(d.open)openProject(+d.open,d.ver?+d.ver:null);
    else if(d.exp)download(`/api/projects/${d.exp}/export`);
    else if(d.arch){try{await api('POST',`/api/projects/${d.arch}/archive?archived=${d.a}`);PROJECTS=null;draw()}catch(x){toast(x.message)}}
    else if(d.vers){const r=$('#vr_'+d.vers);if(!r.hidden){r.hidden=true;return}r.hidden=false;const vs=await api('GET',`/api/projects/${d.vers}/versions`);
      r.cells[1].innerHTML=vs.map(v=>`<div class="vline"><span class="mono">v${v.version}</span> <span class="hint">${esc(when(v.createdAt))} · ${esc(v.createdBy||'')}${v.note?' · '+esc(v.note):''}</span> <button class="btn sm" data-open="${d.vers}" data-ver="${v.version}">Open</button></div>`).join('')}};
  draw()}

function openSaveModal(){
  if(!canEdit())return toast('Your account can view projects but not change them.');
  modal('Save project',`<label class="field"><span>What changed? (optional, kept with this version)</span><input type="text" id="snote" maxlength="500"></label>
    <p class="hint">${DOC.id?`Saving makes version ${DOC.version+1} of this project. Earlier versions are kept.`:'This project is new. Saving adds it to the shared project list.'}</p>
    <div class="mrow"><button class="btn primary" id="sgo">Save</button>${DOC.id?'<button class="btn" id="scopy">Save as a copy</button>':''}<button class="btn" id="sexp">Download file</button></div>`);
  $('#sgo').onclick=async()=>{if(await saveProject({note:$('#snote').value}))closeModal()};
  if($('#scopy'))$('#scopy').onclick=async()=>{if(await saveProject({note:$('#snote').value,copy:true}))closeModal()};
  $('#sexp').onclick=()=>saveTextFile((P.name||'project').replace(/[^A-Za-z0-9_]+/g,'_')+'.palletlab.json',JSON.stringify(P,null,1))}

function openConflict(msg){modal('Someone else saved first',`<p>${esc(msg)}</p><div class="mrow"><button class="btn primary" id="ccopy">Save mine as a copy</button><button class="btn" id="clatest">Open the latest version</button></div>`);
  $('#ccopy').onclick=async()=>{if(await saveProject({copy:true,note:'Saved as a copy after a conflict'}))closeModal()};
  $('#clatest').onclick=()=>{DOC.saved=snap();openProject(DOC.id)}}

function openAccount(){modal('Your account',`<p><b>${esc(ME.name||ME.email)}</b><br><span class="hint">${esc(ME.email)} · ${esc(ME.role)}</span></p>
  ${ME.mainAdmin?'<p class="hint">This account\'s password is set by the ADMIN_PASSWORD secret. To change it, change the secret and restart the server.</p>':'<h3>Change password</h3><label class="field"><span>Current password</span><input type="password" id="pw0" autocomplete="current-password"></label><label class="field"><span>New password (10 characters or more)</span><input type="password" id="pw1" autocomplete="new-password"></label>'}
  <div class="mrow">${ME.mainAdmin?'':'<button class="btn primary" id="pwgo">Change password</button>'}${ME.role==='admin'?'<a class="btn" href="/admin.html">Manage users</a>':''}<button class="btn" id="logout">Log out</button></div>`);
  if($('#pwgo'))$('#pwgo').onclick=async()=>{try{ME=await api('POST','/api/auth/password',{current:$('#pw0').value,new:$('#pw1').value});toast('Password changed');closeModal()}catch(e){toast(e.message)}};
  $('#logout').onclick=async()=>{await api('POST','/api/auth/logout').catch(()=>{});try{localStorage.removeItem(DRAFT_KEY)}catch(e){}location.href='/login.html'}}

/* ---------------- library ---------------- */
async function libSave(kind,isNew){const src=kind==='machine'?P:P[kind],item={};LIBF[kind].forEach(k=>{if(src[k]!==undefined)item[k]=JSON.parse(JSON.stringify(src[k]))});
  item.name=kind==='machine'?(($('#mach_name')||{}).value||'Machine'):(src.name||LIBN[kind]);
  try{const it=isNew?await api('POST','/api/library',{kind,item}):await api('PUT',`/api/library/${P.libRef[kind]}`,{kind,item});await loadLib();
    await act('set_libref',{kind,id:it.id,name:kind==='machine'?null:it.name},{undo:false});toast(isNew?`Added ${it.name} to saved ${LIBN[kind]}s`:`Saved ${it.name}`)}catch(e){toast(e.message)}}
async function libDel(kind,b){const id=P.libRef[kind];if(!id)return;if(b.dataset.armed!=='1'){b.dataset.armed='1';b.textContent='Click again to delete';setTimeout(()=>{if(b.isConnected){b.dataset.armed='';b.textContent='Delete saved'}},3000);return}
  try{await api('DELETE',`/api/library/${id}`);await loadLib();await act('set_libref',{kind,id:''},{undo:false});toast('Deleted from the saved list')}catch(e){toast(e.message)}}

/* ---------------- wiring ---------------- */
function wire(){
  $('#steps').addEventListener('click',e=>{const b=e.target.closest('[data-step]');if(b)setStep(+b.dataset.step)});
  $('#prevBtn').onclick=()=>setStep(UI.step-1);$('#nextBtn').onclick=()=>{if(UI.step===STEPS.length-1)saveMachineFile();else setStep(UI.step+1)};
  $$('[data-vmode]').forEach(b=>b.onclick=()=>setView(b.dataset.vmode));
  $('#moreBtn').onclick=e=>{const o=$('#moreTools').hidden;$('#moreTools').hidden=!o;e.currentTarget.setAttribute('aria-expanded',o);e.currentTarget.textContent=o?'Fewer tools':'More tools'};
  $('#panel').addEventListener('toggle',e=>{const d=e.target;if(d.dataset&&d.dataset.more){if(d.open)UI.open.add(d.dataset.more);else UI.open.delete(d.dataset.more)}},true);
  $$('[data-iscope]').forEach(b=>b.onclick=()=>{UI.allIss=b.dataset.iscope==='all';renderIssues()});
  const layerTo=i=>{UI.layer=i;UI.sel.clear();UI.focusGroup=null;renderAll(true)};
  $('#layerSel').onchange=e=>layerTo(+e.target.value);
  $('#layUpBtn').onclick=()=>{if(UI.layer<P.layers.length-1)layerTo(UI.layer+1)};
  $('#layDownBtn').onclick=()=>{if(UI.layer>0)layerTo(UI.layer-1)};
  $('#fullStack').onchange=e=>{UI.full=e.target.checked;renderViews()};$('#physReplay').onclick=()=>{physAnimStart()};
  $('#patSel').onchange=e=>act('pattern_use',{pid:e.target.value});
  $('#gAdd').onclick=addZone;$('#gcAdd').onclick=addCup;$('#gcDel').onclick=()=>delCup();$('#gcReset').onclick=()=>resetCups();$('#gRot').onclick=rotZone;$('#gDel').onclick=()=>delZone();$('#gFit').onclick=()=>act('frame_fit');
  $('#gSnap').onclick=e=>{UI.gsnap=!UI.gsnap;e.currentTarget.classList.toggle('on',UI.gsnap);e.currentTarget.setAttribute('aria-pressed',UI.gsnap)};
  $('#msPlay').onclick=msToggle;$('#msRestart').onclick=msRestart;$('#msSpeed').onchange=e=>{MS.speed=+e.target.value;msDraw()};$('#msRange').oninput=e=>{MS.t=+e.target.value;msDraw();msUI()};
  $('#simPlay').onclick=simToggle;$('#simRestart').onclick=simRestart;$('#simSpeed').onchange=e=>{SIM.speed=+e.target.value};$('#simRange').oninput=e=>{SIM.t=+e.target.value};
  $$('[data-cam]').forEach(b=>b.onclick=()=>camPreset(b.dataset.cam));
  $('#addBox').onclick=addBox;$('#rotBox').onclick=rotateSel;$('#delBox').onclick=deleteSel;
  $('#mirX').onclick=()=>transformPat(true,false);$('#mirY').onclick=()=>transformPat(false,true);$('#rot180').onclick=()=>transformPat(true,true);
  $('#grpMake').onclick=groupSel;$('#grpBreak').onclick=ungroupSel;
  const tog=(btn,key)=>{UI[key]=!UI[key];btn.classList.toggle('on',UI[key]);btn.setAttribute('aria-pressed',UI[key]);renderEditor()};
  $('#snapBtn').onclick=e=>tog(e.currentTarget,'snap');$('#ghostBtn').onclick=e=>tog(e.currentTarget,'ghost');$('#gripBtn').onclick=e=>tog(e.currentTarget,'showGrip');
  $('#codeSum').addEventListener('click',e=>{if(e.target.id==='codeSave2')saveMachineFile();else if(e.target.id==='codeShow'){$('#code').hidden=!$('#code').hidden;renderCode()}});
  $('#codeCopy').onclick=()=>copyText($('#code'));$('#codeSave').onclick=saveMachineFile;
  $('#projName').onchange=e=>act('set_name',{value:e.target.value});
  const panel=$('#panel');
  panel.addEventListener('change',e=>{const t=e.target;
    if(t.id==='mach_name')return;
    if(t.dataset.bind){let v;if(t.type==='checkbox')v=t.checked;else if(t.dataset.s)v=t.value;else{v=parseFloat(t.value);if(!isFinite(v)||(t.dataset.min!=null&&v<+t.dataset.min)){toast('Enter a valid number');return renderPanel()}}
      return act('set_field',{path:t.dataset.bind,value:v})}
    if(t.dataset.lib){if(!t.value)return;return act('lib_apply',{kind:t.dataset.lib,id:t.value})}
    if(t.dataset.cz!==undefined)return act('cup_count',{k:+t.dataset.cz,f:t.dataset.cf,v:t.value});
    if(t.dataset.cupf)return act('cup_set',{f:t.dataset.cupf,v:t.value});
    if(t.dataset.zone!==undefined)return act('zone_set',{k:+t.dataset.zone,f:t.dataset.zf,v:t.value});
    if(t.dataset.pname)return act('pattern_rename',{pid:t.dataset.pname,name:t.value});
    if(t.dataset.lpat!==undefined)return act('pattern_use',{pid:t.value,layer:+t.dataset.lpat});
    if(t.dataset.lpad!==undefined)return act('layer_set_pad',{layer:+t.dataset.lpad,pad:t.checked})});
  panel.addEventListener('click',e=>{const b=e.target.closest('button'),row=e.target.closest('[data-li],[data-gid],[data-pid]');
    if(b){const d=b.dataset;
      if(d.libsave)return libSave(d.libsave,false);if(d.libnew)return libSave(d.libnew,true);if(d.libdel)return libDel(d.libdel,b);
      if(d.equip)return act('set_equip',{equip:d.equip});
      if(d.rturn){const[ri,ci]=d.rturn.split(',').map(Number);return act('row_turn',{ri,ci})}
      if(d.raddc!==undefined)return act('row_addc',{ri:+d.raddc});if(d.rdelc!==undefined)return act('row_delc',{ri:+d.rdelc});
      if(d.rup!==undefined)return act('row_up',{ri:+d.rup});if(d.rdn!==undefined)return act('row_dn',{ri:+d.rdn});if(d.rdel!==undefined)return act('row_del',{ri:+d.rdel});
      if(d.ral){const[ri,al]=d.ral.split(',');return act('row_align',{ri:+ri,al})}
      if(d.raddrow!==undefined)return act('row_addrow',{rot:+d.raddrow});if(d.rrebuild)return act('row_rebuild');
      if(d.rsave)return saveProject();if(d.rload)return openProject(+d.rload);
      if(d.rdelr){if(b.dataset.armed!=='1'){b.dataset.armed='1';b.textContent='Archive?';return}return api('POST',`/api/projects/${d.rdelr}/archive?archived=true`).then(()=>{PROJECTS=null;loadProjects();toast('Recipe archived. Find it under Open, Archived.')}).catch(x=>toast(x.message))}
      if(d.fdl)return download(`/api/files/${d.fdl}/download`);
      if(b.id==='msPlay2')return msToggle();if(b.id==='msRestart2')return msRestart();
      if(b.id==='g_apply')return act('preset_apply');if(b.id==='gAdd2')return addZone();if(b.id==='gFit2')return act('frame_fit');
      if(d.zdel!==undefined)return delZone(+d.zdel);
      if(d.creset!==undefined)return resetCups(+d.creset);if(b.id==='cAdd')return addCup();if(b.id==='cDel')return delCup();if(b.id==='cAll')return copyCupsAll();
      if(b.id==='simPlay2')return simToggle();if(b.id==='simRestart2')return simRestart();
      if(b.id==='patNew')return act('new_pattern',{copy_current:false});if(b.id==='patDup')return act('new_pattern',{copy_current:true});
      if(d.puse)return act('pattern_use',{pid:d.puse});if(d.pdel)return act('pattern_delete',{pid:d.pdel});
      if(d.capply)return act('cand_apply',{index:+d.capply});if(d.cstack)return act('cand_stack',{index:+d.cstack});
      if(b.id==='layAdd')return act('layer_add');if(b.id==='layDel')return act('layer_del');
      if(b.id==='layUp'||b.id==='layDown')return act('layer_move',{up:b.id==='layUp'});
      if(b.id==='layFill')return act('layer_fill');if(b.id==='layAlt')return act('layer_alt');
      if(b.id==='grpAuto')return act('grp_auto');if(b.id==='grpAll')return act('grp_all');if(b.id==='grpSort')return act('grp_sort');if(b.id==='grpClear')return act('grp_clear');
      if(d.tgt){UI.view='code';return act('set_target',{target:d.tgt})}
      const gid=d.gmode||d.gflip||d.grev||d.gup||d.gdn||d.gdel;if(gid){const op=d.gmode?'mode':d.gflip?'flip':d.grev?'rev':d.gup?'up':d.gdn?'dn':'del';return act('grp_op',{gid,op})}
      return}
    if(!row||e.target.matches('input,select'))return;
    if(row.dataset.li!=null){UI.layer=+row.dataset.li;UI.sel.clear();return renderAll(true)}
    if(row.dataset.gid){const g=curPat().groups.find(x=>x.id===row.dataset.gid);if(!g)return;UI.focusGroup=UI.focusGroup===g.id?null:g.id;UI.sel=new Set(UI.focusGroup?g.boxIds:[]);if(UI.view!=='2d')UI.view='2d';return renderAll(true)}
    if(row.dataset.pid){const li=P.layers.findIndex(l=>l.pat===row.dataset.pid);if(li>=0){UI.layer=li;UI.sel.clear();renderAll(true)}else toast('This pattern is not on a layer yet. Use it on the current layer.')}});
  $('#issues').addEventListener('click',e=>{const b=e.target.closest('[data-iss]');if(!b)return;const x=UI.A.list[+b.dataset.iss];UI.step=x.step;UI.view=STEPS[x.step].view;
    if(x.layer!=null)UI.layer=x.layer;else if(x.pat){const li=P.layers.findIndex(l=>l.pat===x.pat);if(li>=0)UI.layer=li}
    if(x.ids&&(x.layer!=null||x.pat)){UI.sel=new Set(x.ids);UI.view='2d'}renderAll(true)});
  $('#undoBtn').onclick=undo;$('#redoBtn').onclick=redo;
  $('#newBtn').onclick=newProject;$('#openBtn').onclick=()=>openOpenModal();$('#saveBtn').onclick=openSaveModal;$('#userBtn').onclick=openAccount;
  const themeLbl=()=>{const b=$('#themeBtn');b.setAttribute('aria-label',isDark()?'Switch to light theme':'Switch to dark theme')};themeLbl();
  $('#themeBtn').onclick=()=>{const r=document.documentElement;r.setAttribute('data-theme',isDark()?'light':'dark');themeLbl()};
  $('#modalClose').onclick=closeModal;$('#modal').addEventListener('click',e=>{if(e.target.id==='modal')closeModal()});
  $('#fileIn').onchange=e=>{const f=e.target.files[0];if(!f)return;const r=new FileReader();r.onload=async()=>{try{const d=await api('POST','/api/projects/import',{text:r.result});toast(`Imported ${d.name}`);openProject(d.id)}catch(x){toast(x.message)}};r.readAsText(f);e.target.value=''};
  window.addEventListener('beforeunload',e=>{if(DOC.id&&isDirty()){e.preventDefault();e.returnValue=''}});
  document.addEventListener('keydown',e=>{if(!$('#modal').hidden){if(e.key==='Escape')closeModal();return}
    const k=e.key.toLowerCase(),c=e.ctrlKey||e.metaKey;if(c&&k==='s'){e.preventDefault();saveProject();return}
    const tag=(e.target.tagName||'').toLowerCase();if(['input','select','textarea'].includes(tag))return;
    if(c&&k==='z'&&!e.shiftKey){e.preventDefault();undo()}else if(c&&(k==='y'||(k==='z'&&e.shiftKey))){e.preventDefault();redo()}
    if(UI.view==='grip'){if(k==='escape'){UI.gcup=null;UI.gsel=-1;renderGrip();renderPanel();return}if(UI.gcup){if(k==='delete'||k==='backspace'){e.preventDefault();delCup()}else if(k.startsWith('arrow')){e.preventDefault();const st=e.shiftKey?10:1;nudgeCup(k==='arrowleft'?-st:k==='arrowright'?st:0,k==='arrowup'?st:k==='arrowdown'?-st:0)}return}if(UI.gsel<0)return;if(!c&&k==='r')rotZone();else if(k==='delete'||k==='backspace'){e.preventDefault();delZone()}else if(k.startsWith('arrow')){e.preventDefault();const st=e.shiftKey?10:1;nudgeZone(k==='arrowleft'?-st:k==='arrowright'?st:0,k==='arrowup'?st:k==='arrowdown'?-st:0)}return}
    if(UI.view==='sim'){if(k===' '){e.preventDefault();simToggle()}return}if(UI.view==='msim'){if(k===' '){e.preventDefault();msToggle()}return}
    if(UI.view!=='2d')return;
    if(c&&k==='a'){e.preventDefault();UI.sel=new Set(curPat().boxes.map(b=>b.id));renderAll(false)}else if(c&&k==='d'){e.preventDefault();dupSel()}
    else if(!c&&k==='r')rotateSel();else if(!c&&k==='g')groupSel();else if(k==='delete'||k==='backspace'){e.preventDefault();deleteSel()}else if(k==='escape'){UI.sel.clear();UI.focusGroup=null;renderAll(false)}
    else if(k.startsWith('arrow')&&UI.sel.size){e.preventDefault();const s=e.shiftKey?10:1;nudge(k==='arrowleft'?-s:k==='arrowright'?s:0,k==='arrowup'?s:k==='arrowdown'?-s:0,e.altKey)}});
  setupOrbit($('#c3d'),'v3',renderViews);
  let rt=0;new ResizeObserver(()=>{cancelAnimationFrame(rt);rt=requestAnimationFrame(()=>{if(!D)return;renderViews();if(STEPS[UI.step].k==='pattern')renderGallery()})}).observe(document.body);
  const re=()=>{readTheme();SIM.sig='';if(D)renderAll(true)};try{matchMedia('(prefers-color-scheme: dark)').addEventListener('change',re)}catch(e){}
  new MutationObserver(re).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})}

/* ---------------- boot ---------------- */
const _renderAll=renderAll;
renderAll=function(panel){_renderAll(panel);renderDocState();$('#undoBtn').disabled=!undoStack.length;$('#redoBtn').disabled=!redoStack.length;if(document.activeElement!==$('#projName'))$('#projName').value=P.name;
  ['#saveBtn','#newBtn'].forEach(q=>$(q).hidden=!canEdit())};

async function boot(){
  readTheme();
  try{ME=await api('GET','/api/auth/me')}catch(e){return}
  if(ME.mustChangePassword){location.href='/login.html?change=1';return}
  $('#userBtn').textContent=ME.name||ME.email;
  try{[META]=await Promise.all([api('GET','/api/meta'),loadLib()]);EQ=META.EQ}catch(e){toast(e.message)}
  wire();setupEditor();setupGrip();setupSimOrbit();
  const dr=loadDraft();
  if(dr){P=dr.project;DOC.id=dr.doc.id;DOC.version=dr.doc.version;DOC.saved=dr.doc.saved;await evaluate();if(!D){await newProject()}}
  else{const r=await api('POST','/api/engine/new',{});applyReply(r)}
  UI.view=STEPS[UI.step].view;renderAll(true);
  if(document.fonts&&document.fonts.ready)document.fonts.ready.then(()=>{readTheme();renderAll(true)})}
boot();
