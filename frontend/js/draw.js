"use strict";
/* Drawing and pointer handling: 2D layer editor, 3D stack view, layout previews and the gripper designer. */
/* ================= canvas helpers ================= */
let TC={};
function readTheme(){const cs=getComputedStyle(document.documentElement);['canvas','grid','kraft','kraft-edge','tape','wood','wood-gap','pad','ink','mute','line','line-strong','accent','brand','bad','warn','ok','panel','raised','accent-ink'].forEach(k=>TC[k]=cs.getPropertyValue('--'+k).trim());
  TC.mono=cs.getPropertyValue('--f-mono');TC.ui=cs.getPropertyValue('--f-ui')}
function fit(cv){const dpr=window.devicePixelRatio||1,w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return null;
  if(cv.width!==Math.round(w*dpr)||cv.height!==Math.round(h*dpr)){cv.width=Math.round(w*dpr);cv.height=Math.round(h*dpr)}const ctx=cv.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);return{ctx,w,h}}
let V={s:1,ox:0,oy:0};const w2s=(x,y)=>[V.ox+x*V.s,V.oy-y*V.s];const s2w=(sx,sy)=>({x:(sx-V.ox)/V.s,y:(V.oy-sy)/V.s});
function drawPalletTop(ctx,view){const{L,W}=P.pallet,[x0,y0]=view.w2s(0,W),s=view.s,dark=isDark();ctx.fillStyle=dark?'#141210':'rgba(93,81,68,.35)';ctx.fillRect(x0,y0,L*s,W*s);
  [0.07,0.5,0.93].forEach(f=>{const[a]=view.w2s(L*f-50,0);ctx.fillStyle=shadeHex(TC.wood,-.3);ctx.fillRect(a,y0,100*s,W*s)});
  const n=7,bw=Math.min(145,W/(n*1.15)),gap=(W-n*bw)/(n-1);
  for(let i=0;i<n;i++){const[a,b]=view.w2s(0,i*(bw+gap)+bw),hh=bw*s,ww=L*s,r=seeded(i*31+7),g=ctx.createLinearGradient(0,b,0,b+hh);g.addColorStop(0,shadeHex(TC.wood,.14));g.addColorStop(.5,shadeHex(TC.wood,(r()-.5)*.1));g.addColorStop(1,shadeHex(TC.wood,-.16));ctx.fillStyle=g;ctx.fillRect(a,b,ww,hh);
    if(hh>6){ctx.save();ctx.beginPath();ctx.rect(a,b,ww,hh);ctx.clip();ctx.lineWidth=1;for(let j=0;j<5;j++){const yy=b+hh*(0.15+r()*0.7),amp=hh*0.06,ph=r()*6;ctx.strokeStyle=`rgba(80,52,22,${(0.08+r()*0.1).toFixed(3)})`;ctx.beginPath();for(let x=0;x<=ww;x+=12){const y=yy+Math.sin(x*0.02+ph)*amp;x?ctx.lineTo(a+x,y):ctx.moveTo(a+x,y)}ctx.stroke()}ctx.restore();
      [0.07,0.5,0.93].forEach(f=>{const[nx]=view.w2s(L*f,0);[0.3,0.7].forEach(o=>{ctx.fillStyle='rgba(55,55,60,.7)';ctx.beginPath();ctx.arc(nx,b+hh*o,Math.max(1,4*s),0,7);ctx.fill()})})}
    ctx.strokeStyle='rgba(70,45,18,.35)';ctx.lineWidth=1;ctx.strokeRect(a+.5,b+.5,ww-1,hh-1)}
  ctx.strokeStyle=TC['line-strong'];ctx.lineWidth=1;ctx.strokeRect(x0+.5,y0+.5,L*s,W*s)}
function drawCase(ctx,b,view){const r=rectOf(b),[x,y]=view.w2s(r.x0,r.y1),w=(r.x1-r.x0)*view.s,h=(r.y1-r.y0)*view.s,along=dimsRot(b.rot)[0]===P.box.L,k=TC.kraft;
  const g=ctx.createLinearGradient(x,y,x+w,y+h);g.addColorStop(0,shadeHex(k,.16));g.addColorStop(.55,k);g.addColorStop(1,shadeHex(k,-.12));ctx.fillStyle=g;ctx.fillRect(x,y,w,h);
  const t=Math.max(2,Math.min(48,Math.min(P.box.L,P.box.W)*0.16)*view.s);ctx.fillStyle='rgba(70,45,15,.45)';
  if(along){ctx.fillRect(x,y+h/2-.5,w,1);ctx.fillStyle=TC.tape;ctx.globalAlpha=.92;ctx.fillRect(x,y+h/2-t/2,w,t);ctx.globalAlpha=1;ctx.fillStyle='rgba(255,240,210,.32)';ctx.fillRect(x,y+h/2-t*0.32,w,Math.max(1,t*0.16))}
  else{ctx.fillRect(x+w/2-.5,y,1,h);ctx.fillStyle=TC.tape;ctx.globalAlpha=.92;ctx.fillRect(x+w/2-t/2,y,t,h);ctx.globalAlpha=1;ctx.fillStyle='rgba(255,240,210,.32)';ctx.fillRect(x+w/2-t*0.32,y,Math.max(1,t*0.16),h)}
  ctx.lineWidth=1;ctx.strokeStyle='rgba(255,250,235,.45)';ctx.beginPath();ctx.moveTo(x+1.5,y+h-1.5);ctx.lineTo(x+1.5,y+1.5);ctx.lineTo(x+w-1.5,y+1.5);ctx.stroke();
  ctx.strokeStyle='rgba(60,35,10,.4)';ctx.beginPath();ctx.moveTo(x+w-1.5,y+1.5);ctx.lineTo(x+w-1.5,y+h-1.5);ctx.lineTo(x+1.5,y+h-1.5);ctx.stroke();
  ctx.strokeStyle=TC['kraft-edge'];ctx.strokeRect(x+.5,y+.5,w-1,h-1);
  const ls=labelSides();if(ls&&w>16&&h>16){const longX=along?true:false,onX=(ls==='long')===longX,lw=Math.max(2,Math.min(5,Math.min(w,h)*0.06));
    const bar=(bx,by,bw_,bh_,vert)=>{ctx.fillStyle='#fbfbf8';ctx.fillRect(bx,by,bw_,bh_);ctx.strokeStyle='rgba(0,0,0,.25)';ctx.lineWidth=.6;ctx.strokeRect(bx+.3,by+.3,bw_-.6,bh_-.6);
      const len=vert?bh_:bw_;if(len>24){ctx.fillStyle='#222';const rr=seeded(len|0);for(let p=len*0.2;p<len*0.8;p+=1.6+rr()*1.6){if(rr()>.45){if(vert)ctx.fillRect(bx+.8,by+p,bw_-1.6,.8);else ctx.fillRect(bx+p,by+.8,.8,bh_-1.6)}}}};
    if(onX){const lx=x+w*0.22,ll=w*0.56;bar(lx,y+1.5,ll,lw,false);bar(lx,y+h-1.5-lw,ll,lw,false)}else{const ly=y+h*0.22,ll=h*0.56;bar(x+1.5,ly,lw,ll,true);bar(x+w-1.5-lw,ly,lw,ll,true)}}
  return{x,y,w,h}}
/* ================= 2D editor ================= */
let drag=null;
let HATCH=null;function hatchPat(ctx){if(!HATCH){const c=document.createElement('canvas');c.width=c.height=10;const g=c.getContext('2d');g.fillStyle='rgba(210,58,58,.45)';g.fillRect(0,0,10,10);g.strokeStyle='rgba(160,20,20,.9)';g.lineWidth=2.2;g.beginPath();g.moveTo(-2,12);g.lineTo(12,-2);g.moveTo(-2,2);g.lineTo(2,-2);g.moveTo(8,12);g.lineTo(12,8);g.stroke();HATCH=c}return ctx.createPattern(HATCH,'repeat')}
function renderEditor(){const cv=$('#ed');const f=fit(cv);if(!f)return;const{ctx,w,h}=f,p=curPat(),A=UI.A;ctx.fillStyle=TC.canvas;ctx.fillRect(0,0,w,h);
  const u=U(),pad=110,ex={x0:Math.min(0,u.x0)-pad,y0:Math.min(0,u.y0)-pad,x1:Math.max(P.pallet.L,u.x1)+pad,y1:Math.max(P.pallet.W,u.y1)+pad};
  const s=Math.min(w/(ex.x1-ex.x0),h/(ex.y1-ex.y0));V={s,ox:(w-(ex.x1-ex.x0)*s)/2-ex.x0*s,oy:(h+(ex.y1-ex.y0)*s)/2+ex.y0*s};const view={s,w2s};
  ctx.strokeStyle=TC.grid;ctx.lineWidth=1;ctx.beginPath();
  for(let gx=Math.ceil(ex.x0/100)*100;gx<=ex.x1;gx+=100){const[a]=w2s(gx,0);ctx.moveTo(Math.round(a)+.5,0);ctx.lineTo(Math.round(a)+.5,h)}
  for(let gy=Math.ceil(ex.y0/100)*100;gy<=ex.y1;gy+=100){const[,b]=w2s(0,gy);ctx.moveTo(0,Math.round(b)+.5);ctx.lineTo(w,Math.round(b)+.5)}ctx.stroke();
  drawPalletTop(ctx,view);
  if(P.pallet.oh){const[a,b]=w2s(u.x0,u.y1);ctx.setLineDash([6,4]);ctx.strokeStyle=TC.bad;ctx.strokeRect(a+.5,b+.5,(u.x1-u.x0)*s,(u.y1-u.y0)*s);ctx.setLineDash([])}
  const{L,W}=P.pallet;ctx.font='600 11px '+TC.mono;ctx.fillStyle=TC.mute;ctx.textAlign='center';ctx.textBaseline='middle';
  {const[a,b]=w2s(L/2,Math.max(W,u.y1));ctx.fillText(`X ${fmt(L)}`,a,b-16);const[c,d]=w2s(Math.min(0,u.x0),W/2);ctx.save();ctx.translate(c-16,d);ctx.rotate(-Math.PI/2);ctx.fillText(`Y ${fmt(W)}`,0,0);ctx.restore()}
  {const sd=isConv()?'N':isCMP()?'W':P.cell.side,m=46+Math.max(0,P.pallet.oh);let pt,ang=0;if(sd==='S')pt=[L/2,-m];else if(sd==='N')pt=[L/2,W+m];else if(sd==='W'){pt=[-m,W/2];ang=-Math.PI/2}else{pt=[L+m,W/2];ang=Math.PI/2}
    const[a,b]=w2s(pt[0],pt[1]);ctx.save();ctx.translate(a,b);ctx.rotate(ang);ctx.fillStyle=TC.brand;ctx.fillRect(-52,-9,104,18);ctx.fillStyle='#fff';ctx.font='600 10.5px '+TC.ui;ctx.fillText(isConv()?'ROW PUSHER':isCMP()?'INFEED':'ROBOT SIDE',0,1);ctx.restore()}
  {const[a,b]=w2s(0,0);ctx.fillStyle=TC.accent;ctx.beginPath();ctx.arc(a,b,4,0,7);ctx.fill();ctx.fillStyle=TC.mute;ctx.textAlign='left';ctx.font='600 10px '+TC.mono;ctx.fillText('0,0',a+7,b+11)}
  if(!p)return;
  if(UI.ghost&&UI.layer>0){const lb=P.layers[UI.layer-1],pb=lb&&pat(lb.pat);if(pb){ctx.setLineDash([5,4]);ctx.strokeStyle=TC.mute;ctx.lineWidth=1.3;pb.boxes.forEach(b=>{const r=rectOf(b),[x,y]=w2s(r.x0,r.y1);ctx.strokeRect(x+.5,y+.5,(r.x1-r.x0)*s,(r.y1-r.y0)*s)});ctx.setLineDash([])}}
  const iss=(A&&A.boxIss.get(UI.layer))||new Map(),{lab,gi}=isConv()?convLabels(p):seqLabels(p),fg=isConv()?null:focusGroup(p),ghostOn=UI.ghost&&UI.layer>0,pis=patIssues(p),fallIds=new Set([...physics().falls.values()].filter(f=>f.layer===UI.layer).map(f=>f.b.id));
  p.boxes.forEach(b=>{if(ghostOn)ctx.globalAlpha=0.9;const q=drawCase(ctx,b,view);ctx.globalAlpha=1;const L2=lab.get(b.id),sev=iss.get(b.id);
    if(UI.step>=SI('stack')&&gi.has(b.id)){ctx.fillStyle=GCOL[gi.get(b.id)%GCOL.length];ctx.fillRect(q.x+1,q.y+1,q.w-2,Math.max(3,Math.min(6,q.h*.08)))}
    if(sev==='bad'){ctx.fillStyle='rgba(210,58,58,.32)';ctx.fillRect(q.x,q.y,q.w,q.h);ctx.strokeStyle=TC.bad;ctx.lineWidth=2.5;ctx.strokeRect(q.x+1.5,q.y+1.5,q.w-3,q.h-3)}
    else if(sev==='warn'){ctx.fillStyle='rgba(242,179,55,.25)';ctx.fillRect(q.x,q.y,q.w,q.h);ctx.setLineDash([6,3]);ctx.strokeStyle=TC.warn;ctx.lineWidth=2;ctx.strokeRect(q.x+1,q.y+1,q.w-2,q.h-2);ctx.setLineDash([])}
    if(pis.out.has(b.id)){const u=U(),[lx,ly]=w2s(u.x0,u.y1);ctx.save();ctx.beginPath();ctx.rect(q.x,q.y,q.w,q.h);ctx.clip();ctx.beginPath();ctx.rect(q.x-4,q.y-4,q.w+8,q.h+8);ctx.rect(lx,ly,(u.x1-u.x0)*s,(u.y1-u.y0)*s);ctx.fillStyle=hatchPat(ctx);ctx.fill('evenodd');ctx.restore();
      const mm=pis.outMM.get(b.id)||0;if(q.w>50){ctx.font='700 11px '+TC.mono;const tx=`${fmt(mm)} mm OUT`,tw=ctx.measureText(tx).width+10;ctx.fillStyle=TC.bad;ctx.fillRect(q.x+q.w/2-tw/2,q.y+5,tw,17);ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(tx,q.x+q.w/2,q.y+14)}}
    if(fallIds.has(b.id)&&q.w>50){ctx.font='700 11px '+TC.mono;const tx='WILL FALL',tw=ctx.measureText(tx).width+10,yy=pis.out.has(b.id)?q.y+25:q.y+5;ctx.fillStyle=TC.bad;ctx.fillRect(q.x+q.w/2-tw/2,yy,tw,17);ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(tx,q.x+q.w/2,yy+9)}
    if(UI.sel.has(b.id)){ctx.strokeStyle=TC.brand;ctx.lineWidth=3;ctx.strokeRect(q.x+1.5,q.y+1.5,q.w-3,q.h-3)}
    if(L2&&q.w>34&&q.h>22){ctx.fillStyle='#14202e';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='600 '+(q.w>70?12:10)+'px '+TC.mono;ctx.fillText(L2.n>1?`${L2.pick}.${L2.drop}`:`${L2.pick}`,q.x+q.w/2,q.y+q.h/2+(q.h>50?q.h*0.24:0))}});
  if(UI.showGrip&&fg)drawGripperOverlay(ctx,p,fg);
  if(drag&&drag.mode==='marquee'&&drag.cur){const[a,b]=w2s(drag.start.x,drag.start.y),[c,d]=w2s(drag.cur.x,drag.cur.y);ctx.fillStyle='rgba(0,73,144,.10)';ctx.strokeStyle=TC.brand;ctx.lineWidth=1;
    ctx.fillRect(Math.min(a,c),Math.min(b,d),Math.abs(c-a),Math.abs(d-b));ctx.strokeRect(Math.min(a,c)+.5,Math.min(b,d)+.5,Math.abs(c-a),Math.abs(d-b))}}
function focusGroup(p){if(UI.focusGroup){const g=p.groups.find(g=>g.id===UI.focusGroup);if(g)return g}if(!UI.sel.size)return null;
  const g=p.groups.find(g=>[...UI.sel].every(id=>g.boxIds.includes(id)));if(g)return g;if(UI.sel.size===1){const id=[...UI.sel][0];return effectiveGroups(p).find(e=>e.boxIds[0]===id&&e.single)||null}return null}
function drawGripperOverlay(ctx,p,g){const plan=groupPlan(p,g),Z=zones(),G=P.gripper,s=V.s,seq=plan.drops.length>1,av=approachVec();
  plan.drops.forEach((d,di)=>{const[a,b]=w2s(d.tcp.x,d.tcp.y);
    if(P.cell.appXY>0){const[c,e]=w2s(d.tcp.x+av.x*4,d.tcp.y+av.y*4);ctx.strokeStyle=TC.brand;ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(c,e);ctx.lineTo(a,b);ctx.stroke()}
    ctx.save();ctx.translate(a,b);ctx.rotate(-d.a*D2R);ctx.globalAlpha=seq&&di>0?0.55:1;ctx.fillStyle='rgba(242,179,55,.12)';ctx.fillRect(-G.L/2*s,-G.W/2*s,G.L*s,G.W*s);
    ctx.strokeStyle=TC.accent;ctx.lineWidth=2;if(seq)ctx.setLineDash([7,4]);ctx.strokeRect(-G.L/2*s,-G.W/2*s,G.L*s,G.W*s);ctx.setLineDash([]);
    Z.forEach((z,k)=>{const rel=d.zones.includes(k),zx=(z.x-z.w/2)*s,zy=(-z.y-z.h/2)*s;ctx.strokeStyle=rel?TC.accent:TC.mute;ctx.lineWidth=rel?2:1;ctx.setLineDash(rel?[]:[3,3]);ctx.strokeRect(zx+3,zy+3,z.w*s-6,z.h*s-6);ctx.setLineDash([]);if(G.type==='vacuum'){const cg=cupGeom();ctx.strokeStyle=rel?TC.accent:TC.mute;ctx.lineWidth=1;zoneCupsRel(z).forEach(c=>{ctx.beginPath();ctx.arc((z.x+c.x)*s,-(z.y+c.y)*s,Math.max(1.5,cg.d/2*s),0,7);ctx.stroke()})}
      ctx.save();ctx.translate(z.x*s,-z.y*s);ctx.rotate(d.a*D2R);ctx.fillStyle=rel?TC.accent:TC.mute;ctx.font='600 11px '+TC.ui;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('Z'+(k+1),0,-Math.min(z.h,z.w)*s*0.28);ctx.restore()});
    ctx.strokeStyle=TC.ink;ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(-8,0);ctx.lineTo(8,0);ctx.moveTo(0,-8);ctx.lineTo(0,8);ctx.stroke();ctx.restore();
    if(seq){ctx.fillStyle=TC.accent;ctx.beginPath();ctx.arc(a+12,b-12,9,0,7);ctx.fill();ctx.fillStyle='#0b1b2e';ctx.font='700 11px '+TC.mono;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(di+1,a+12,b-11.5)}})}
function hitBox(wp){const p=curPat();if(!p)return null;for(let i=p.boxes.length-1;i>=0;i--){const r=rectOf(p.boxes[i]);if(wp.x>=r.x0&&wp.x<=r.x1&&wp.y>=r.y0&&wp.y<=r.y1)return p.boxes[i]}return null}
function snapMove(dx,dy,free){const r=snapMove0(dx,dy);return free?r:clampMove(r[0],r[1],drag.orig)}
function clampMove(dx,dy,orig){let bx0=1e9,by0=1e9,bx1=-1e9,by1=-1e9;orig.forEach(o=>{const q=rectOf({x:o.x+dx,y:o.y+dy,rot:o.rot});bx0=Math.min(bx0,q.x0);by0=Math.min(by0,q.y0);bx1=Math.max(bx1,q.x1);by1=Math.max(by1,q.y1)});
  const u=U(),ox=dx,oy=dy;if(bx1-bx0<=u.x1-u.x0+0.5){if(bx0<u.x0)dx+=u.x0-bx0;else if(bx1>u.x1)dx-=bx1-u.x1}if(by1-by0<=u.y1-u.y0+0.5){if(by0<u.y0)dy+=u.y0-by0;else if(by1>u.y1)dy-=by1-u.y1}
  if(drag&&(Math.abs(ox-dx)>0.4||Math.abs(oy-dy)>0.4))drag.clamped=true;return[r1(dx),r1(dy)]}
function snapMove0(dx,dy){if(!UI.snap)return[r1(dx),r1(dy)];const p=curPat(),thr=9/V.s;let bx0=1e9,by0=1e9,bx1=-1e9,by1=-1e9;
  drag.orig.forEach(o=>{const r=rectOf({x:o.x+dx,y:o.y+dy,rot:o.rot});bx0=Math.min(bx0,r.x0);by0=Math.min(by0,r.y0);bx1=Math.max(bx1,r.x1);by1=Math.max(by1,r.y1)});
  const u=U(),xs=[0,P.pallet.L,u.x0,u.x1,P.pallet.L/2],ys=[0,P.pallet.W,u.y0,u.y1,P.pallet.W/2];
  const add=bs=>bs.forEach(b=>{if(drag.orig.has(b.id))return;const r=rectOf(b);xs.push(r.x0,r.x1);ys.push(r.y0,r.y1)});add(p.boxes);
  if(UI.ghost&&UI.layer>0){const pb=pat(P.layers[UI.layer-1].pat);if(pb)add(pb.boxes)}
  let bX=null,bY=null;for(const e of[bx0,bx1,(bx0+bx1)/2])for(const t of xs){const d=t-e;if(Math.abs(d)<thr&&(bX===null||Math.abs(d)<Math.abs(bX)))bX=d}
  for(const e of[by0,by1,(by0+by1)/2])for(const t of ys){const d=t-e;if(Math.abs(d)<thr&&(bY===null||Math.abs(d)<Math.abs(bY)))bY=d}return[r1(dx+(bX||0)),r1(dy+(bY||0))]}
function evPos(e){const r=$('#ed').getBoundingClientRect();return s2w(e.clientX-r.left,e.clientY-r.top)}
function setupEditor(){const cv=$('#ed');
  cv.addEventListener('pointerdown',e=>{if(!curPat())return;if(isConv()){convClick(evPos(e));return}cv.focus();cv.setPointerCapture(e.pointerId);const wp=evPos(e),hb=hitBox(wp),add=e.shiftKey||e.ctrlKey||e.metaKey;UI.focusGroup=null;
    if(hb){if(add){UI.sel.has(hb.id)?UI.sel.delete(hb.id):UI.sel.add(hb.id)}else if(!UI.sel.has(hb.id))UI.sel=new Set([hb.id]);
      const orig=new Map();curPat().boxes.forEach(b=>{if(UI.sel.has(b.id))orig.set(b.id,{x:b.x,y:b.y,rot:b.rot})});drag={mode:'move',start:wp,orig,moved:false}}
    else{if(!add)UI.sel.clear();drag={mode:'marquee',start:wp,cur:wp,base:new Set(UI.sel)}}renderEditor();renderStatus();if(STEPS[UI.step].k==='cycle')renderPanel()});
  cv.addEventListener('pointermove',e=>{const wp=evPos(e);if(!drag){cv.style.cursor=hitBox(wp)?'move':'default';return}
    if(drag.mode==='move'){let dx=wp.x-drag.start.x,dy=wp.y-drag.start.y;if(!drag.moved&&Math.hypot(dx,dy)*V.s<3)return;if(!drag.moved){if(!canEdit()){drag=null;return toast('Your account can view projects but not change them.')}drag.before=snap();drag.moved=true}
      [dx,dy]=snapMove(dx,dy,e.altKey);if(drag.clamped&&!drag.told){drag.told=true;toast(`Cases stay on the pallet${P.pallet.oh?` and within the ${fmt(P.pallet.oh)} mm overhang`:''}. Hold Alt while dragging to place one past the edge.`)}curPat().boxes.forEach(b=>{const o=drag.orig.get(b.id);if(o){b.x=r1(o.x+dx);b.y=r1(o.y+dy)}});renderEditor()}
    else{drag.cur=wp;const x0=Math.min(drag.start.x,wp.x),x1=Math.max(drag.start.x,wp.x),y0=Math.min(drag.start.y,wp.y),y1=Math.max(drag.start.y,wp.y);
      UI.sel=new Set(drag.base);curPat().boxes.forEach(b=>{if(ovl(rectOf(b),{x0,x1,y0,y1},0))UI.sel.add(b.id)});renderEditor()}});
  const end=()=>{if(!drag)return;const d=drag;drag=null;if(d.moved){const moves=curPat().boxes.filter(b=>d.orig.has(b.id)).map(b=>({id:b.id,x:b.x,y:b.y}));act('move_boxes',{moves},{base:d.before})}else renderAll(false)};
  cv.addEventListener('pointerup',end);cv.addEventListener('pointercancel',end);
  cv.addEventListener('dblclick',e=>{const hb=hitBox(evPos(e));if(hb){UI.sel=new Set([hb.id]);rotateSel()}})}

/* ================= 3D ================= */
function render3D(cv,opts){const f=fit(cv);if(!f)return;const{ctx,w,h}=f;{const bg=ctx.createLinearGradient(0,0,0,h);bg.addColorStop(0,TC.raised);bg.addColorStop(1,TC.canvas);ctx.fillStyle=bg;ctx.fillRect(0,0,w,h)}
  const A=UI.A,sp=A?A.sp:stackPlan(),cubs=[],upto=opts.full?sp.rows.length-1:UI.layer,PH_=physics(),only=opts.only;let{L,W}=P.pallet,PH=P.pallet.H;if(only==='case'){L=P.box.L;W=P.box.W;PH=0}
  if(only==='case')cubs.push({x0:0,x1:L,y0:0,y1:W,z0:0,z1:P.box.H,c:TC.kraft,k:'b'});else if(only==='pallet'){const t=Math.min(22,PH*0.16),nb=7,bw=W/nb*0.72,be=Math.min(100,L*0.075);for(let i=0;i<nb;i++){const y=bw/2+i*(W-bw)/(nb-1);cubs.push({x0:0,x1:L,y0:y-bw/2,y1:y+bw/2,z0:-t,z1:0,c:TC.wood,k:'p'})}
    [0,(L-be)/2,L-be].forEach(x=>cubs.push({x0:x,x1:x+be,y0:0,y1:W,z0:-PH+t,z1:-t,c:TC.wood,k:'p'}));[0,(W-bw)/2,W-bw].forEach(y=>cubs.push({x0:0,x1:L,y0:y,y1:y+bw,z0:-PH,z1:-PH+t,c:TC.wood,k:'p'}))}
  else cubs.push({x0:0,x1:L,y0:0,y1:W,z0:-PH,z1:0,c:TC.wood,k:'p'});
  if(!only)sp.rows.forEach(r=>{if(r.i>upto)return;if(r.l.pad)cubs.push({x0:0,x1:L,y0:0,y1:W,z0:r.zb-P.pad.t,z1:r.zb,c:TC.pad,k:'pad'});
    const iss=A&&A.boxIss.get(r.i);if(r.p)r.p.boxes.forEach(b=>{const q=rectOf(b),fl=PH_.falls.get(r.i+':'+b.id);
      if(fl&&opts.phys){const X=fallXform(fl,(opts.physT==null?1e9:opts.physT)-fl.delay),hx=P.box.L/2,hy=P.box.W/2,hz=P.box.H/2,v=[];for(const sx of[-1,1])for(const sy of[-1,1])for(const sz of[-1,1])v.push([X.c[0]+X.ax[0]*sx*hx+X.ay[0]*sy*hy+X.az[0]*sz*hz,X.c[1]+X.ax[1]*sx*hx+X.ay[1]*sy*hy+X.az[1]*sz*hz,X.c[2]+X.ax[2]*sx*hx+X.ay[2]*sy*hy+X.az[2]*sz*hz]);
        cubs.push({k:'fall',v,x0:X.c[0],x1:X.c[0],y0:X.c[1],y1:X.c[1],z0:Math.min(...v.map(p=>p[2])),c:TC.kraft,sev:'bad'});return}
      cubs.push({x0:q.x0,x1:q.x1,y0:q.y0,y1:q.y1,z0:r.zb,z1:r.zt,c:TC.kraft,k:'b',cur:r.i===UI.layer,sev:iss&&iss.get(b.id)})})});
  if(!only&&P.pad.top&&opts.full&&sp.rows.length)cubs.push({x0:0,x1:L,y0:0,y1:W,z0:sp.stackH-P.pad.t,z1:sp.stackH,c:TC.pad,k:'pad'});
  const yaw=opts.v.yaw*D2R,pit=opts.v.pitch*D2R,cyw=Math.cos(yaw),syw=Math.sin(yaw),cp=Math.cos(pit),spt=Math.sin(pit),Hmax=opts.fitH!=null?opts.fitH:only==='case'?P.box.H:only==='pallet'?0:Math.max(sp.stackH,P.pallet.maxH-PH),cz=(Hmax-PH)/2;
  const pr=(x,y,z)=>{const X=x-L/2,Y=y-W/2,x1=X*cyw-Y*syw,y1=X*syw+Y*cyw;return[x1,-(z-cz)*cp-y1*spt,y1]};
  let mnx=1e9,mxx=-1e9,mny=1e9,mxy=-1e9;const u=only==='case'?{x0:0,y0:0,x1:L,y1:W}:U(),xm=PH_.count&&opts.phys?P.box.H:0;for(const x of[Math.min(0,u.x0)-xm,Math.max(L,u.x1)+xm])for(const y of[Math.min(0,u.y0)-xm,Math.max(W,u.y1)+xm])for(const z of[-PH,Hmax]){const[a,b]=pr(x,y,z);mnx=Math.min(mnx,a);mxx=Math.max(mxx,a);mny=Math.min(mny,b);mxy=Math.max(mxy,b)}
  const m=opts.margin||18,s=Math.min((w-2*m)/(mxx-mnx),(h-2*m-14)/(mxy-mny)),ox=w/2-(mnx+mxx)/2*s,oy=(h-14)/2-(mny+mxy)/2*s,P2=(x,y,z)=>{const[a,b]=pr(x,y,z);return[ox+a*s,oy+b*s]};
  // height limit plane outline
  if(opts.limit){ctx.setLineDash([5,4]);ctx.strokeStyle=sp.totalH>P.pallet.maxH?TC.bad:TC.mute;ctx.lineWidth=1;ctx.beginPath();const zl=P.pallet.maxH-PH;[[0,0],[L,0],[L,W],[0,W],[0,0]].forEach((q,i)=>{const[a,b]=P2(q[0],q[1],zl);i?ctx.lineTo(a,b):ctx.moveTo(a,b)});ctx.stroke();ctx.setLineDash([]);
    const[a,b]=P2(L,0,zl);ctx.fillStyle=ctx.strokeStyle;ctx.font='600 10px '+TC.mono;ctx.textAlign='left';ctx.fillText(`max ${fmt(P.pallet.maxH)} mm`,a+6,b)}
  {ctx.save();ctx.shadowColor=isDark()?'rgba(0,0,0,.7)':'rgba(20,35,55,.35)';ctx.shadowBlur=Math.max(6,22*s*40);ctx.shadowOffsetY=4;ctx.beginPath();[[0,0],[L,0],[L,W],[0,W]].forEach((q,i)=>{const p_=P2(q[0],q[1],-PH);i?ctx.lineTo(p_[0],p_[1]):ctx.moveTo(p_[0],p_[1])});ctx.closePath();ctx.fillStyle=TC.canvas;ctx.fill();ctx.restore()}
  cubs.forEach(c=>c.depth=pr((c.x0+c.x1)/2,(c.y0+c.y1)/2,0)[2]);cubs.forEach(c=>{if(c.k==='fall')c.z0=Math.max(-PH,c.z0)});cubs.sort((a,b)=>a.z0-b.z0||b.depth-a.depth);
  const poly=(pts,fill,shade,stroke,lw,tint)=>{ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();ctx.fillStyle=fill;ctx.fill();if(tint){ctx.fillStyle=tint;ctx.fill()}if(shade){ctx.fillStyle=`rgba(0,0,0,${shade})`;ctx.fill()}ctx.strokeStyle=stroke;ctx.lineWidth=lw;ctx.stroke()};
  cubs.forEach(c=>{if(c.k==='fall'){const v=c.v,ctr=[0,0,0];v.forEach(p=>{ctr[0]+=p[0]/8;ctr[1]+=p[1]/8;ctr[2]+=p[2]/8});BOXF.forEach(fc=>{const a=v[fc[0]],b_=v[fc[1]],d=v[fc[2]];let n=[(b_[1]-a[1])*(d[2]-a[2])-(b_[2]-a[2])*(d[1]-a[1]),(b_[2]-a[2])*(d[0]-a[0])-(b_[0]-a[0])*(d[2]-a[2]),(b_[0]-a[0])*(d[1]-a[1])-(b_[1]-a[1])*(d[0]-a[0])];
      const fcx=[0,0,0];fc.forEach(i=>{fcx[0]+=v[i][0]/4;fcx[1]+=v[i][1]/4;fcx[2]+=v[i][2]/4});if(n[0]*(fcx[0]-ctr[0])+n[1]*(fcx[1]-ctr[1])+n[2]*(fcx[2]-ctr[2])<0)n=n.map(x=>-x);const nl=Math.hypot(...n)||1;n=n.map(x=>x/nl);
      const ny1=n[0]*syw+n[1]*cyw,nx1=n[0]*cyw-n[1]*syw;if(-cp*ny1+spt*n[2]<=0)return;poly(fc.map(i=>P2(v[i][0],v[i][1],v[i][2])),c.c,n[2]>0.9?0:0.14+0.14*(nx1>0?1:0),TC.bad,1.2,'rgba(210,58,58,.55)')});return}
    const tint=c.sev==='bad'?'rgba(210,58,58,.7)':c.sev==='warn'?'rgba(242,179,55,.55)':null;const edge=c.sev==='bad'?TC.bad:c.cur&&!opts.full?TC.accent:(c.k==='b'?TC['kraft-edge']:TC['line-strong']),lw=c.sev||(c.cur&&!opts.full)?1.4:0.7;
    [[[1,0],[[c.x1,c.y0],[c.x1,c.y1]]],[[-1,0],[[c.x0,c.y1],[c.x0,c.y0]]],[[0,1],[[c.x1,c.y1],[c.x0,c.y1]]],[[0,-1],[[c.x0,c.y0],[c.x1,c.y0]]]].forEach(([n,[p1,p2]])=>{if(n[0]*syw+n[1]*cyw>=0)return;const nx=n[0]*cyw-n[1]*syw;
      poly([P2(p1[0],p1[1],c.z0),P2(p2[0],p2[1],c.z0),P2(p2[0],p2[1],c.z1),P2(p1[0],p1[1],c.z1)],c.c,0.14+0.14*(nx>0?1:0),edge,lw,tint);
      if(c.k==='b'&&!tint){const flen=Math.hypot(p2[0]-p1[0],p2[1]-p1[1]),isLong=Math.abs(flen-P.box.L)<1,ls=labelSides();
        if(ls&&(ls==='long'?isLong:(!isLong||P.box.L===P.box.W))){const lr=(a,b_,t)=>[a[0]+(b_[0]-a[0])*t,a[1]+(b_[1]-a[1])*t],u0=lr(p1,p2,.28),u1=lr(p1,p2,.72),zh=c.z1-c.z0,za=c.z0+zh*.28,zb=c.z0+zh*.66,
          q=[P2(u0[0],u0[1],za),P2(u1[0],u1[1],za),P2(u1[0],u1[1],zb),P2(u0[0],u0[1],zb)];ctx.beginPath();q.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();ctx.fillStyle=nx>0?'#d9dad6':'#f4f4f0';ctx.fill();
          if(Math.abs(q[1][0]-q[0][0])>14){ctx.strokeStyle='rgba(20,20,20,.75)';ctx.lineWidth=.7;ctx.beginPath();for(let i=0;i<9;i++){const t=.15+i*.08,a1=lr(u0,u1,t);const A=P2(a1[0],a1[1],za+zh*.06),B2=P2(a1[0],a1[1],zb-zh*.12);ctx.moveTo(A[0],A[1]);ctx.lineTo(B2[0],B2[1])}ctx.stroke()}}}});
    poly([P2(c.x0,c.y0,c.z1),P2(c.x1,c.y0,c.z1),P2(c.x1,c.y1,c.z1),P2(c.x0,c.y1,c.z1)],c.c,0,edge,lw,tint);
    if(c.k==='b'&&!tint){const alongX=Math.abs((c.x1-c.x0)-P.box.L)<1,tw=Math.min(48,Math.min(P.box.L,P.box.W)*0.16)/2,cx_=(c.x0+c.x1)/2,cy_=(c.y0+c.y1)/2,q=alongX?[[c.x0,cy_-tw],[c.x1,cy_-tw],[c.x1,cy_+tw],[c.x0,cy_+tw]]:[[cx_-tw,c.y0],[cx_+tw,c.y0],[cx_+tw,c.y1],[cx_-tw,c.y1]];
      ctx.beginPath();q.forEach((p,i)=>{const P_=P2(p[0],p[1],c.z1);i?ctx.lineTo(P_[0],P_[1]):ctx.moveTo(P_[0],P_[1])});ctx.closePath();ctx.fillStyle=TC.tape;ctx.globalAlpha=.9;ctx.fill();ctx.globalAlpha=1}});
  if(opts.robot){const sd=P.cell.side,pt=sd==='S'?[L/2,-260]:sd==='N'?[L/2,W+260]:sd==='W'?[-260,W/2]:[L+260,W/2];const[a,b]=P2(pt[0],pt[1],-PH);ctx.fillStyle=TC.brand;ctx.beginPath();ctx.arc(a,b,5,0,7);ctx.fill();ctx.font='600 10px '+TC.ui;ctx.textAlign='center';ctx.fillText('ROBOT',a,b+15)}if(only)drawDims(ctx,pr,P2,L,W,PH,only)}
function drawDims(ctx,pr,P2,L,W,PH,only){const H=only==='case'?P.box.H:PH,z0=only==='case'?0:-PH,dep=(x,y,z)=>pr(x,y,z)[2];
  if(only==='pallet'&&P.pallet.oh){const u=U();ctx.setLineDash([5,4]);ctx.strokeStyle=P.pallet.oh>0?TC.warn:TC.mute;ctx.lineWidth=1.2;ctx.beginPath();[[u.x0,u.y0],[u.x1,u.y0],[u.x1,u.y1],[u.x0,u.y1],[u.x0,u.y0]].forEach((q,i)=>{const p=P2(q[0],q[1],0);i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1])});ctx.stroke();ctx.setLineDash([])}
  const yN=dep(L/2,0,z0)<dep(L/2,W,z0)?0:W,xN=dep(0,W/2,z0)<dep(L,W/2,z0)?0:L,cc=P2(L/2,W/2,z0+H/2);
  const lab=(a,b,t)=>{const A=P2(...a),B=P2(...b),m=[(A[0]+B[0])/2,(A[1]+B[1])/2];let d=[m[0]-cc[0],m[1]-cc[1]];const n=Math.hypot(d[0],d[1])||1;d=[d[0]/n,d[1]/n];const o=16;
    ctx.strokeStyle=TC.accent;ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(A[0]+d[0]*o,A[1]+d[1]*o);ctx.lineTo(B[0]+d[0]*o,B[1]+d[1]*o);ctx.stroke();
    [A,B].forEach(q=>{ctx.beginPath();ctx.moveTo(q[0]+d[0]*(o-6),q[1]+d[1]*(o-6));ctx.lineTo(q[0]+d[0]*(o+6),q[1]+d[1]*(o+6));ctx.stroke()});
    ctx.font='600 13px '+TC.mono;const tw=ctx.measureText(t).width,px=m[0]+d[0]*(o+20),py=m[1]+d[1]*(o+14);ctx.fillStyle=TC.panel;ctx.strokeStyle=TC.line;ctx.lineWidth=1;ctx.beginPath();ctx.rect(px-tw/2-6,py-11,tw+12,22);ctx.fill();ctx.stroke();ctx.fillStyle=TC.ink;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(t,px,py)};
  lab([0,yN,z0],[L,yN,z0],'L '+fmt(L)+' mm');lab([xN,0,z0],[xN,W,z0],'W '+fmt(W)+' mm');if(H>0)lab([xN,yN,z0],[xN,yN,z0+H],'H '+fmt(H)+' mm')}
function setupOrbit(cv,key,after){let d=null;cv.addEventListener('pointerdown',e=>{cv.setPointerCapture(e.pointerId);d={x:e.clientX,y:e.clientY,yaw:UI[key].yaw,pitch:UI[key].pitch};cv.style.cursor='grabbing'});
  cv.addEventListener('pointermove',e=>{if(!d)return;UI[key].yaw=d.yaw-(e.clientX-d.x)*0.5;UI[key].pitch=Math.max(6,Math.min(88,d.pitch+(e.clientY-d.y)*0.3));after()});
  const up=()=>{d=null;cv.style.cursor='grab'};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up)}

function renderGallery(){$$('#panel .cand canvas').forEach(cv=>{const cd=UI.cands[+cv.dataset.ci],f=fit(cv);if(!f)return;const{ctx,w,h}=f;ctx.fillStyle=TC.canvas;ctx.fillRect(0,0,w,h);
  const m=6,s=Math.min((w-2*m)/P.pallet.L,(h-2*m)/P.pallet.W),ox=(w-P.pallet.L*s)/2,oy=(h+P.pallet.W*s)/2,view={s,w2s:(x,y)=>[ox+x*s,oy-y*s]};drawPalletTop(ctx,view);cd.items.forEach(b=>drawCase(ctx,b,view))})}
function renderGripPrev(){const cv=$('#gripPrev');if(!cv)return;const f=fit(cv);if(!f)return;const{ctx,w,h}=f,G=P.gripper,Z=zones();ctx.fillStyle=TC.canvas;ctx.fillRect(0,0,w,h);
  const s=Math.min((w-30)/G.L,(h-30)/G.W),cx=w/2,cy=h/2;ctx.fillStyle=TC.raised;ctx.fillRect(cx-G.L/2*s,cy-G.W/2*s,G.L*s,G.W*s);ctx.strokeStyle=TC.brand;ctx.lineWidth=1.5;ctx.strokeRect(cx-G.L/2*s,cy-G.W/2*s,G.L*s,G.W*s);
  const view={s,w2s:(x,y)=>[cx+x*s,cy-y*s]};Z.forEach((z,k)=>{const q=drawCase(ctx,{x:z.x,y:z.y,rot:0},view);ctx.strokeStyle=TC.accent;ctx.lineWidth=2;ctx.strokeRect(cx+(z.x-z.w/2)*s+2,cy+(-z.y-z.h/2)*s+2,z.w*s-4,z.h*s-4);
    ctx.fillStyle='#14202e';ctx.font='600 13px '+TC.ui;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('Z'+(k+1),cx+z.x*s,cy-z.y*s+q.h*0.25)});
  ctx.strokeStyle=TC.bad;ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(cx-9,cy);ctx.lineTo(cx+9,cy);ctx.moveTo(cx,cy-9);ctx.lineTo(cx,cy+9);ctx.stroke();
  ctx.fillStyle=TC.mute;ctx.font='600 10px '+TC.mono;ctx.textAlign='left';ctx.fillText(`TCP · ${fmt(G.L)} × ${fmt(G.W)} mm`,8,h-8)}

/* ================= gripper designer ================= */
let GV={s:1,ox:0,oy:0},gdrag=null;
const g2s=(x,y)=>[GV.ox+x*GV.s,GV.oy-y*GV.s],gs2w=(sx,sy)=>({x:(sx-GV.ox)/GV.s,y:(GV.oy-sy)/GV.s});
let CUPI={cups:new Map(),zones:[]};
function renderGrip(){const cv=$('#gcv'),f=fit(cv);if(!f)return;CUPI=cupIssues();const{ctx,w,h}=f,G=P.gripper,Z=zones();ctx.fillStyle=TC.canvas;ctx.fillRect(0,0,w,h);
  let ex=G.L/2,ey=G.W/2;Z.forEach(z=>{const r=zoneRect(z);ex=Math.max(ex,Math.abs(r.x0),Math.abs(r.x1));ey=Math.max(ey,Math.abs(r.y0),Math.abs(r.y1))});ex+=150;ey+=150;
  const s=Math.min(w/(2*ex),h/(2*ey));GV={s,ox:w/2,oy:h/2};
  ctx.strokeStyle=TC.grid;ctx.lineWidth=1;ctx.beginPath();for(let x=-Math.ceil(ex/50)*50;x<=ex;x+=50){const[a]=g2s(x,0);ctx.moveTo(Math.round(a)+.5,0);ctx.lineTo(Math.round(a)+.5,h)}for(let y=-Math.ceil(ey/50)*50;y<=ey;y+=50){const[,b]=g2s(0,y);ctx.moveTo(0,Math.round(b)+.5);ctx.lineTo(w,Math.round(b)+.5)}ctx.stroke();
  const iss=gripIssues(),steel=isDark()?'#8f99a5':'#8a939d',pr=Math.max(30,Math.min(60,Math.min(G.L,G.W)*0.06)),[fx,fy]=g2s(-G.L/2,G.W/2),FW=G.L*s,FH=G.W*s,ps=pr*s,[cx,cy]=g2s(0,0);
  ctx.fillStyle='rgba(109,110,113,.10)';ctx.fillRect(fx,fy,FW,FH);
  const bar=(x,y,ww,hh)=>{ctx.fillStyle=steel;ctx.fillRect(x,y,ww,hh);ctx.fillStyle='rgba(255,255,255,.22)';if(ww>hh)ctx.fillRect(x,y,ww,Math.max(1,hh*0.18));else ctx.fillRect(x,y,Math.max(1,ww*0.18),hh)};
  bar(fx,cy-ps*0.35,FW,ps*0.7);bar(cx-ps*0.35,fy,ps*0.7,FH);bar(fx,fy,FW,ps);bar(fx,fy+FH-ps,FW,ps);bar(fx,fy,ps,FH);bar(fx+FW-ps,fy,ps,FH);
  Z.forEach((z,k)=>{const r=zoneRect(z),[x,y]=g2s(r.x0,r.y1),zw=z.w*s,zh=z.h*s,alongX=!z.rot,sev=iss.bad.has(k)?'bad':iss.out.has(k)?'warn':null;
    ctx.fillStyle=TC.raised;ctx.fillRect(x,y,zw,zh);
    const cs=G.type==='vacuum'?zoneCupsRel(z):[];
    if(G.type==='vacuum'){const{d}=cupGeom();if(cs.length){let a0=1e9,b0=1e9,a1=-1e9,b1=-1e9;cs.forEach(c=>{a0=Math.min(a0,c.x);a1=Math.max(a1,c.x);b0=Math.min(b0,c.y);b1=Math.max(b1,c.y)});const pd=d/2+12,[vx,vy]=g2s(z.x+a0-pd,z.y+b1+pd);ctx.fillStyle='rgba(0,73,144,.16)';ctx.fillRect(vx,vy,(a1-a0+2*pd)*s,(b1-b0+2*pd)*s);ctx.strokeStyle=TC.brand;ctx.lineWidth=1;ctx.strokeRect(vx+.5,vy+.5,(a1-a0+2*pd)*s-1,(b1-b0+2*pd)*s-1)}}
    else if(G.type==='clamp'){const th=Math.max(4,25*s);ctx.fillStyle='#3a4552';if(alongX){ctx.fillRect(x,y-th,zw,th);ctx.fillRect(x,y+zh,zw,th)}else{ctx.fillRect(x-th,y,th,zh);ctx.fillRect(x+zw,y,th,zh)}}
    else{ctx.fillStyle='#3a4552';for(let i=0;i<3;i++){const o=(i+1)/4;if(alongX)ctx.fillRect(x-10*s,y+zh*o-18*s,zw+20*s,36*s);else ctx.fillRect(x+zw*o-18*s,y-10*s,36*s,zh+20*s)}}
    ctx.fillStyle=TC.kraft;ctx.globalAlpha=.42;ctx.fillRect(x,y,zw,zh);ctx.globalAlpha=.5;const tp=Math.max(2,Math.min(P.box.L,P.box.W)*0.13*s);ctx.fillStyle=TC.tape;if(alongX)ctx.fillRect(x,y+zh/2-tp/2,zw,tp);else ctx.fillRect(x+zw/2-tp/2,y,tp,zh);ctx.globalAlpha=1;
    if(sev==='bad'){ctx.fillStyle='rgba(210,58,58,.25)';ctx.fillRect(x,y,zw,zh)}
    ctx.lineWidth=UI.gsel===k?3.5:2.5;ctx.strokeStyle=UI.gsel===k?TC.brand:sev==='bad'?TC.bad:sev==='warn'?TC.warn:TC['kraft-edge'];ctx.setLineDash(sev==='warn'&&UI.gsel!==k?[6,4]:[]);ctx.strokeRect(x+1,y+1,zw-2,zh-2);ctx.setLineDash([]);
    {const t1='Zone '+(k+1),t2=G.type==='vacuum'?`${cs.length} cups${z.cups?' · manual':''}`:`${fmt(z.x)}, ${fmt(z.y)} · ${z.rot?90:0}°`;ctx.font='600 13px '+TC.ui;const bw=Math.max(ctx.measureText(t1).width,(ctx.font='500 10px '+TC.mono,ctx.measureText(t2).width))+14;
      ctx.fillStyle=TC.panel;ctx.globalAlpha=.7;ctx.fillRect(x+6,y+6,bw,34);ctx.globalAlpha=1;ctx.strokeStyle=TC.line;ctx.lineWidth=1;ctx.strokeRect(x+6.5,y+6.5,bw-1,33);ctx.textAlign='left';ctx.textBaseline='middle';ctx.fillStyle=TC.ink;ctx.font='600 13px '+TC.ui;ctx.fillText(t1,x+13,y+17);ctx.font='500 10px '+TC.mono;ctx.fillStyle=TC.mute;ctx.fillText(t2,x+13,y+31)}
    if(G.type==='vacuum'){const{d,m}=cupGeom();if(m>0&&z.w>2*m&&z.h>2*m){const[mx,my]=g2s(z.x-z.w/2+m,z.y+z.h/2-m);ctx.setLineDash([3,4]);ctx.strokeStyle=TC.brand;ctx.globalAlpha=.55;ctx.lineWidth=1;ctx.strokeRect(mx+.5,my+.5,(z.w-2*m)*s,(z.h-2*m)*s);ctx.globalAlpha=1;ctx.setLineDash([])}
      cs.forEach((c,i)=>{const[px,py]=g2s(z.x+c.x,z.y+c.y),rr=Math.max(3,d/2*s),cv=CUPI.cups.get(k+':'+i),sl=UI.gcup&&UI.gcup.z===k&&UI.gcup.i===i;
        ctx.beginPath();ctx.arc(px,py,rr,0,7);ctx.fillStyle='#2b333c';ctx.fill();ctx.lineWidth=Math.max(2,d*0.13*s);ctx.strokeStyle=sl?TC.brand:cv==='bad'?TC.bad:cv==='warn'?TC.warn:'#7d8995';ctx.stroke();
        ctx.beginPath();ctx.arc(px,py,rr*0.6,0,7);ctx.lineWidth=1;ctx.strokeStyle='rgba(255,255,255,.2)';ctx.stroke();ctx.beginPath();ctx.arc(px,py,Math.max(1.2,rr*0.14),0,7);ctx.fillStyle='#0f1316';ctx.fill();
        if(sl){ctx.beginPath();ctx.arc(px,py,rr+6,0,7);ctx.strokeStyle=TC.brand;ctx.lineWidth=2;ctx.setLineDash([4,3]);ctx.stroke();ctx.setLineDash([])}})}
});
  ctx.setLineDash([4,4]);ctx.beginPath();ctx.arc(cx,cy,Math.max(8,125*s),0,7);ctx.strokeStyle=TC.mute;ctx.lineWidth=1.2;ctx.stroke();ctx.setLineDash([]);for(let i=0;i<6;i++){const a=i*Math.PI/3;ctx.beginPath();ctx.arc(cx+Math.cos(a)*95*s,cy+Math.sin(a)*95*s,Math.max(1.5,7*s),0,7);ctx.strokeStyle=TC.mute;ctx.stroke()}
  ctx.strokeStyle=TC.accent;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+70,cy);ctx.moveTo(cx,cy);ctx.lineTo(cx,cy-70);ctx.stroke();ctx.fillStyle=TC.accent;ctx.font='700 11px '+TC.mono;ctx.textAlign='left';ctx.textBaseline='middle';ctx.fillText('X',cx+74,cy);ctx.fillText('Y',cx-4,cy-80);ctx.beginPath();ctx.arc(cx,cy,5,0,7);ctx.fill();ctx.fillStyle=TC.ink;ctx.fillText('TCP',cx+8,cy+14);
  ctx.strokeStyle=TC.mute;ctx.fillStyle=TC.mute;ctx.lineWidth=1;ctx.font='600 11px '+TC.mono;ctx.textAlign='center';
  const yb=fy+FH+24;ctx.beginPath();ctx.moveTo(fx,yb);ctx.lineTo(fx+FW,yb);ctx.moveTo(fx,yb-5);ctx.lineTo(fx,yb+5);ctx.moveTo(fx+FW,yb-5);ctx.lineTo(fx+FW,yb+5);ctx.stroke();ctx.fillText(`${fmt(G.L)} mm`,fx+FW/2,yb+13);
  const xl=fx-24;ctx.beginPath();ctx.moveTo(xl,fy);ctx.lineTo(xl,fy+FH);ctx.moveTo(xl-5,fy);ctx.lineTo(xl+5,fy);ctx.moveTo(xl-5,fy+FH);ctx.lineTo(xl+5,fy+FH);ctx.stroke();ctx.save();ctx.translate(xl-12,fy+FH/2);ctx.rotate(-Math.PI/2);ctx.fillText(`${fmt(G.W)} mm`,0,0);ctx.restore();
  [[G.L/2,0],[-G.L/2,0],[0,G.W/2],[0,-G.W/2]].forEach(([x,y])=>{const[a,b]=g2s(x,y);ctx.fillStyle=TC.panel;ctx.strokeStyle=TC.brand;ctx.lineWidth=2;ctx.fillRect(a-6,b-6,12,12);ctx.strokeRect(a-6,b-6,12,12)});
  $('#gripHud').innerHTML=`${esc(G.name).toUpperCase()}<br>${Z.length} ZONE${Z.length>1?'S':''} · ${G.type.toUpperCase()} · ${fmt(G.kg)} KG TOOL${G.type==='vacuum'?` · ${Z.reduce((a,z)=>a+zoneCupsRel(z).length,0)} CUPS`:''}<br>FULL LOAD ${fmt((+G.kg||0)+Z.length*P.box.kg,1)} KG`}
function gripSnap(k,x,y){const Z=zones(),G=P.gripper,z=Z[k],thr=10/GV.s,hw=z.w/2,hh=z.h/2,xs=[0,-G.L/2+hw,G.L/2-hw],ys=[0,-G.W/2+hh,G.W/2-hh];
  Z.forEach((o,i)=>{if(i===k)return;xs.push(o.x,o.x-o.w/2-hw,o.x+o.w/2+hw,o.x-o.w/2+hw,o.x+o.w/2-hw);ys.push(o.y,o.y-o.h/2-hh,o.y+o.h/2+hh,o.y-o.h/2+hh,o.y+o.h/2-hh)});
  const pk=(v,arr)=>{let b=null;arr.forEach(t=>{if(Math.abs(t-v)<thr&&(b===null||Math.abs(t-v)<Math.abs(b-v)))b=t});return b===null?Math.round(v/5)*5:b};return[pk(x,xs),pk(y,ys)]}
function makeManual(k){ensureZonesArr();const z=P.gripper.zones[k];if(!z)return;if(!Array.isArray(z.cups))z.cups=zoneCupsRel(zones()[k]);}
function turnZoneCups(z,newRot){const was=(((z.rot||0)%180)+180)%180?90:0,now=(((newRot||0)%180)+180)%180?90:0;if(was===now)return;[z.nx,z.ny]=[z.ny|0,z.nx|0];if(Array.isArray(z.cups))z.cups=z.cups.map(c=>now?{x:r1(-c.y),y:r1(c.x)}:{x:r1(c.y),y:r1(-c.x)})}
function cupSnap(k,i,x,y){const z=zones()[k],{d,m,pt}=cupGeom(),thr=8/GV.s,cs=zoneCupsRel(z),ex=z.w/2-m-d/2,ey=z.h/2-m-d/2,xs=[0,ex,-ex],ys=[0,ey,-ey];
  cs.forEach((c,j)=>{if(j===i)return;xs.push(c.x,c.x+pt,c.x-pt);ys.push(c.y,c.y+pt,c.y-pt)});const pk=(v,arr)=>{let b=null;arr.forEach(t=>{if(Math.abs(t-v)<thr&&(b===null||Math.abs(t-v)<Math.abs(b-v)))b=t});return b===null?Math.round(v):b};return[pk(x,xs),pk(y,ys)]}
function cupZone(){return UI.gcup?UI.gcup.z:UI.gsel}
function ensureZonesArr(){if(!P.gripper.zones.length)P.gripper.zones=[{x:0,y:0,rot:0}]}
function setupGrip(){const cv=$('#gcv'),pos=e=>{const r=cv.getBoundingClientRect();return{sx:e.clientX-r.left,sy:e.clientY-r.top}};
  const handleAt=(sx,sy)=>{const G=P.gripper;for(const[k,x,y]of[['L',G.L/2,0],['L',-G.L/2,0],['W',0,G.W/2],['W',0,-G.W/2]]){const[a,b]=g2s(x,y);if(Math.abs(sx-a)<11&&Math.abs(sy-b)<11)return k}return null};
  const cupAt=(sx,sy)=>{if(P.gripper.type!=='vacuum')return null;const Z=zones(),{d}=cupGeom(),rr=Math.max(d/2*GV.s,9);for(let k=Z.length-1;k>=0;k--){const cs=zoneCupsRel(Z[k]);for(let i=cs.length-1;i>=0;i--){const[a,b]=g2s(Z[k].x+cs[i].x,Z[k].y+cs[i].y);if(Math.hypot(sx-a,sy-b)<=rr)return{z:k,i}}}return null};
  const zoneAt=w=>{const Z=zones();for(let i=Z.length-1;i>=0;i--){const r=zoneRect(Z[i]);if(w.x>=r.x0&&w.x<=r.x1&&w.y>=r.y0&&w.y<=r.y1)return i}return -1};
  cv.addEventListener('pointerdown',e=>{cv.focus();cv.setPointerCapture(e.pointerId);const{sx,sy}=pos(e),w=gs2w(sx,sy),hd=handleAt(sx,sy);if(hd){gdrag={mode:hd,moved:false};return}
    const cp=cupAt(sx,sy);if(cp){UI.gcup=cp;UI.gsel=cp.z;const c=zoneCupsRel(zones()[cp.z])[cp.i];gdrag={mode:'cup',z:cp.z,i:cp.i,start:w,orig:{x:c.x,y:c.y},moved:false};renderGrip();renderPanel();return}
    UI.gcup=null;const k=zoneAt(w);UI.gsel=k;if(k>=0){ensureZonesArr();const z=P.gripper.zones[k];gdrag={mode:'zone',k,start:w,orig:{x:z.x,y:z.y},moved:false}}else gdrag=null;renderGrip();renderPanel()});
  cv.addEventListener('pointermove',e=>{const{sx,sy}=pos(e),w=gs2w(sx,sy);if(!gdrag){const hd=handleAt(sx,sy);cv.style.cursor=hd==='L'?'ew-resize':hd==='W'?'ns-resize':cupAt(sx,sy)?'grab':zoneAt(w)>=0?'move':'default';return}
    if(!gdrag.moved){if(!canEdit()){gdrag=null;return toast('Your account can view projects but not change them.')}gdrag.before=snap();gdrag.moved=true;if(gdrag.mode==='cup')makeManual(gdrag.z);else P.gripper.auto=false}
    if(gdrag.mode==='cup'){const c=P.gripper.zones[gdrag.z].cups[gdrag.i];let nx=gdrag.orig.x+(w.x-gdrag.start.x),ny=gdrag.orig.y+(w.y-gdrag.start.y);if(UI.gsnap)[nx,ny]=cupSnap(gdrag.z,gdrag.i,nx,ny);c.x=r1(nx);c.y=r1(ny);renderGrip();return}
    if(gdrag.mode==='L'||gdrag.mode==='W'){P.gripper[gdrag.mode]=Math.max(100,Math.round(2*Math.abs(gdrag.mode==='L'?w.x:w.y)/5)*5)}
    else{const z=P.gripper.zones[gdrag.k];let nx=gdrag.orig.x+(w.x-gdrag.start.x),ny=gdrag.orig.y+(w.y-gdrag.start.y);if(UI.gsnap)[nx,ny]=gripSnap(gdrag.k,nx,ny);z.x=r1(nx);z.y=r1(ny)}
    renderGrip()});
  const end=()=>{const g=gdrag;gdrag=null;if(!g||!g.moved)return;const G=P.gripper;if(g.mode==='cup'){const c=G.zones[g.z].cups[g.i];act('cup_move',{z:g.z,i:g.i,x:c.x,y:c.y},{base:g.before})}else if(g.mode==='zone'){const z=G.zones[g.k];act('zone_move',{k:g.k,x:z.x,y:z.y},{base:g.before})}else act('frame_set',g.mode==='L'?{L:G.L}:{W:G.W},{base:g.before})};cv.addEventListener('pointerup',end);cv.addEventListener('pointercancel',end)}
function isDark(){const a=document.documentElement.getAttribute('data-theme');return a?a==='dark':matchMedia('(prefers-color-scheme: dark)').matches}
