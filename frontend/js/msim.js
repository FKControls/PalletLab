"use strict";
/* ================= machine simulation (mechanical) ================= */
const MS={t:0,speed:2,playing:false,raf:0,last:0,key:'',D:null};
const CONV_TURN_X=-700,CONV_IN_X=-1500;

function msToggle(){const D=msData();if(MS.t>=D.T-1e-6)MS.t=0;MS.playing=!MS.playing;MS.last=performance.now();if(MS.playing&&!MS.raf)MS.raf=requestAnimationFrame(msTick);msUI()}
function msRestart(){MS.t=0;MS.playing=true;MS.last=performance.now();if(!MS.raf)MS.raf=requestAnimationFrame(msTick);msUI()}
function msTick(ts){MS.raf=0;if(UI.view!=='msim'){MS.playing=false;msUI();return}const D=msData();if(MS.playing){MS.t=Math.min(D.T,MS.t+Math.min(0.1,(ts-MS.last)/1000)*MS.speed);MS.last=ts;if(MS.t>=D.T){MS.playing=false;msUI()}}msDraw();if(MS.playing)MS.raf=requestAnimationFrame(msTick)}
function msUI(){const D=msData();$('#msPlay').textContent=MS.playing?'Pause':'Play';const b2=$('#msPlay2');if(b2)b2.textContent=MS.playing?'Pause':'Play';$('#msRange').max=D.T;$('#msRange').value=MS.t;$('#msTime').textContent=tm(MS.t)+' / '+tm(D.T)}
function msEnsure(){msData();msDraw();msUI()}
const lerp=(a,b,k)=>a+(b-a)*k,cl01=v=>Math.max(0,Math.min(1,v)),ease=k=>k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2,ph=(t,a,b)=>b<=a?(t>=b?1:0):cl01((t-a)/(b-a));
function msBoxAt(ctx,view,x,y,ang,alpha){const Bx=P.box,[sx,sy]=view.w2s(x,y),s=view.s;ctx.save();ctx.globalAlpha=alpha==null?1:alpha;ctx.translate(sx,sy);ctx.rotate(-ang*D2R);
  const w=Bx.L*s,h=Bx.W*s;ctx.fillStyle=TC.kraft;ctx.fillRect(-w/2,-h/2,w,h);ctx.fillStyle=TC.tape;ctx.fillRect(-w/2,-Math.min(h*.08,6),w,Math.min(h*.16,12));ctx.strokeStyle=TC['kraft-edge'];ctx.lineWidth=1;ctx.strokeRect(-w/2+.5,-h/2+.5,w-1,h-1);ctx.restore()}
function msRect(ctx,view,x0,y0,x1,y1,fill,stroke,dash){const[a,b]=view.w2s(x0,y1),w=(x1-x0)*view.s,h=(y1-y0)*view.s;if(fill){ctx.fillStyle=fill;ctx.fillRect(a,b,w,h)}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1.2;if(dash)ctx.setLineDash(dash);ctx.strokeRect(a+.5,b+.5,w,h);ctx.setLineDash([])}}
function msLabel(ctx,view,x,y,t,col,al){const[a,b]=view.w2s(x,y);ctx.font='600 11px '+TC.ui;ctx.fillStyle=col||TC.mute;ctx.textAlign=al||'center';ctx.textBaseline='middle';ctx.fillText(t,a,b)}
function msRoller(ctx,view,x0,y0,x1,y1){msRect(ctx,view,x0,y0,x1,y1,isDark()?'#1d2a3a':'#c9d2dc',TC['line-strong']);ctx.strokeStyle=isDark()?'#33465e':'#a7b3c0';ctx.lineWidth=1;ctx.beginPath();for(let x=x0+40;x<x1;x+=70){const[a,b]=view.w2s(x,y1),[,c]=view.w2s(x,y0);ctx.moveTo(a,b+2);ctx.lineTo(a,c-2)}ctx.stroke()}
function msDraw(){const cv=$('#mscv'),f=fit(cv);if(!f)return;const{ctx,w,h}=f,D=msData(),t=MS.t,{L,W}=P.pallet,Bx=P.box,sp=UI.A.sp;
  {const bg=ctx.createLinearGradient(0,0,0,h);bg.addColorStop(0,TC.raised);bg.addColorStop(1,TC.canvas);ctx.fillStyle=bg;ctx.fillRect(0,0,w,h)}
  const sideW=w>760?Math.min(260,w*0.26):0,tw=w-sideW,laneD=Math.max(Bx.L,Bx.W),laneY0=W+140;
  const ex=D.kind==='conv'?{x0:CONV_IN_X-80,x1:L+200,y0:-220,y1:laneY0+laneD+260}:{x0:-1700,x1:L+360,y0:-470,y1:W+470};
  const s=Math.min((tw-40)/(ex.x1-ex.x0),(h-70)/(ex.y1-ex.y0)),ox=20+(tw-40-(ex.x1-ex.x0)*s)/2-ex.x0*s,oy=40+(h-70+(ex.y1-ex.y0)*s)/2+ex.y0*s,view={s,w2s:(x,y)=>[ox+x*s,oy-y*s]};
  const seg=D.segs.find(o=>t<o.t1)||null,li=seg?seg.li:sp.rows.length,doneLayers=D.segs.filter(o=>t>=o.t1).length;
  let phase='Pallet complete';ctx.save();ctx.beginPath();ctx.rect(0,0,tw,h);ctx.clip();
  drawPalletTop(ctx,view);
  const prevRow=sp.rows[(seg?seg.li:sp.rows.length)-1];if(prevRow&&prevRow.p){ctx.globalAlpha=.32;prevRow.p.boxes.forEach(b=>drawCase(ctx,b,view));ctx.globalAlpha=1}
  if(D.kind==='conv'){const M=P.mech.conv;
    msRoller(ctx,view,CONV_IN_X,laneY0,L+40,laneY0+laneD);msLabel(ctx,view,CONV_IN_X+150,laneY0+laneD+60,'INFEED  →',TC.brand,'left');
    msRect(ctx,view,CONV_TURN_X-170,laneY0-40,CONV_TURN_X+170,laneY0+laneD+40,null,TC.accent,[5,4]);msLabel(ctx,view,CONV_TURN_X,laneY0+laneD+80,'LIFT AND TURN',TC.accent);
    msRect(ctx,view,L+40,laneY0-30,L+70,laneY0+laneD+30,TC.ink);msLabel(ctx,view,L+55,laneY0+laneD+80,'ROW GATE',TC.mute);
    msRect(ctx,view,-40,0,L+40,W,null,TC.brand,[6,4]);msLabel(ctx,view,L/2,-120,'LAYER PLATE, PALLET BELOW ON THE HOIST',TC.mute);
    let pushY=laneY0+laneD+40;
    if(seg){const o=seg;phase=`Layer ${o.li+1}`;
      if(o.pad&&t>=o.pad[0]&&t<o.pad[1]){const k=ease(ph(t,o.pad[0],o.pad[1]));msRect(ctx,view,lerp(L+600,0,k),0,lerp(L+600,0,k)+L,W,TC.pad+'cc',TC['line-strong']);phase+=' · pad sheet'}
      const lane=[];D.segs.forEach(q=>{if(t>=q.down[1])return;const dn=ph(t,q.down[0],q.down[1]),layA=dn>0?1-0.75*dn:1;
        q.rows.forEach(rw=>{const pk=ph(t,rw.push[0],rw.push[1]);rw.cs.forEach(c=>{if(t<c.t0)return;const b=c.b,dd=b.rot%180?Bx.L:Bx.W,ly=laneY0+dd/2;let x,a=0;
          if(t<c.ta)x=lerp(CONV_IN_X,CONV_TURN_X,ph(t,c.t0,c.ta));else if(t<c.tb){x=CONV_TURN_X;a=b.rot%180?90*ease(ph(t,c.ta,c.tb)):0}else{x=lerp(CONV_TURN_X,b.x,ph(t,c.tb,c.t1));a=b.rot%180?90:0}
          if(t<rw.push[0])lane.push({c,x,a,ly});else msBoxAt(ctx,view,x,lerp(ly,b.y,ease(pk)),a,pk>=1?layA:1)})})});
      lane.sort((p,q)=>p.c.t0-q.c.t0);const hx=a=>a>1&&a<89?Math.hypot(Bx.L,Bx.W)/2:(a>=89?Bx.W/2:Bx.L/2);lane.forEach((it,i)=>{if(i){const pv=lane[i-1],nx=Math.min(it.x,pv.x-hx(pv.a)-hx(it.a)-8);if(nx<it.x-1){it.x=nx;if(it.x<CONV_TURN_X-60)it.a=0}}if(it.x>CONV_IN_X+hx(it.a)-40)msBoxAt(ctx,view,it.x,it.ly,it.a,1)});
      o.rows.forEach(rw=>{if(t>=rw.push[0]&&t<rw.push[1]){pushY=lerp(laneY0+laneD+40,rw.y0+rw.depth+20,ease(ph(t,rw.push[0],rw.push[1])));phase+=` · pushing row ${rw.ri+1}`}else if(t<rw.push[0]&&rw.cs.some(c=>t>=c.t0)&&!phase.includes('forming'))phase+=` · forming row ${rw.ri+1}`});
      if(t>=o.sq[0]&&t<o.sq[1])phase+=' · squeezing the layer';if(t>=o.down[0])phase+=' · layer going down';
      const sq=ph(t,o.sq[0],o.sq[1]),dn=ph(t,o.down[0],o.down[1]),g=sq>0&&dn<=0?Math.sin(Math.PI*Math.min(1,sq))*30:0;[[-60+g,-10,-40+g,W+10],[L+40-g,-10,L+60-g,W+10],[-10,-60+g,L+10,-40+g]].forEach(r=>msRect(ctx,view,...r,TC.mute))}
    else if(t>=D.end[0]){phase='Pallet change'}
    msRect(ctx,view,-20,pushY,L+20,pushY+26,TC.brand);msLabel(ctx,view,L/2,pushY+70,'ROW PUSHER',TC.brand)}
  else{const M=P.mech.cmp,PP=D.PP,fx0=-1550,fx1=L+300,fy0=-350,fy1=W+350;
    msRect(ctx,view,fx0,fy0,fx1,fy1,null,TC['line-strong']);msLabel(ctx,view,(fx0+fx1)/2,fy0-110,`CMP FRAME ABOUT ${fmt((fx1-fx0)/1000,1)} × ${fmt((fy1-fy0)/1000,1)} M`,TC.mute);
    msRoller(ctx,view,-1650,PP.y-Bx.W/2-40,PP.x+Bx.L/2+20,PP.y+Bx.W/2+40);msLabel(ctx,view,-1500,PP.y+Bx.W/2+90,'INFEED  →',TC.brand,'left');
    msRect(ctx,view,fx0,fy0-30,fx1,fy0,TC.mute);msRect(ctx,view,fx0,fy1,fx1,fy1+30,TC.mute);
    let hx=PP.x,hy=PP.y,ha=0,carry=false,cb=null;
    if(seg){const o=seg;phase=`Layer ${o.li+1}`;if(o.pad&&t<o.pad[1]){phase+=' · pad sheet';const k=ease(ph(t,o.pad[0],o.pad[1]));msRect(ctx,view,lerp(L+700,0,k),0,lerp(L+700,0,k)+L,W,TC.pad+'cc',TC['line-strong'])}
      o.cs.forEach(c=>{if(t>=c.tl)drawCase(ctx,c.b,view)});
      const c=o.cs.find(c=>t>=c.t0&&t<c.t1);if(c){const b=c.b;cb=b;
        if(t<c.tp){phase+=' · picking'}else if(t<c.tm){const k=ease(ph(t,c.tp,c.tm));hx=lerp(PP.x,b.x,k);hy=lerp(PP.y,b.y,k);ha=(b.rot%180?90:0)*k;carry=true;phase+=' · moving'}
        else if(t<c.tl){hx=b.x;hy=b.y;ha=b.rot%180?90:0;carry=true;phase+=' · placing'}else{const k=ease(ph(t,c.tl,c.t1));hx=lerp(b.x,PP.x,k);hy=lerp(b.y,PP.y,k);ha=(b.rot%180?90:0)*(1-k);phase+=' · back to pick'}}}
    else if(t>=D.end[0])phase='Pallet change';
    if(!carry)msBoxAt(ctx,view,PP.x,PP.y,0,.95);else msBoxAt(ctx,view,hx,hy,ha,1);
    msRect(ctx,view,hx-70,fy0-20,hx+70,fy1+20,'rgba(0,73,144,.18)',TC.brand);msLabel(ctx,view,hx,fy1+90,'GANTRY BEAM',TC.brand);
    const[a,b2]=view.w2s(hx,hy);ctx.save();ctx.translate(a,b2);ctx.rotate(-ha*D2R);ctx.strokeStyle=TC.accent;ctx.lineWidth=2.5;const hw=Math.min(Bx.L,Bx.W)*0.8*s;ctx.strokeRect(-hw/2,-hw/2*0.7,hw,hw*0.7);ctx.fillStyle=TC.accent;ctx.beginPath();ctx.arc(0,0,4,0,7);ctx.fill();ctx.restore()}
  ctx.restore();
  if(sideW){const x0=tw+10,x1=w-14,y1=h-34,PH=P.pallet.H,top=Math.max(sp.stackH,1)+PH,plateH=D.kind==='conv'?top+120:top,scale=Math.min((x1-x0-60)/L,(h-110)/(plateH+300));
    ctx.strokeStyle=TC.line;ctx.beginPath();ctx.moveTo(x0,40);ctx.lineTo(x0,h-20);ctx.stroke();ctx.fillStyle=TC.mute;ctx.font='600 10.5px '+TC.ui;ctx.textAlign='left';ctx.fillText('SIDE VIEW',x0+12,52);
    const cx=(x0+x1)/2,bw=L*scale,downK=seg&&D.kind==='conv'?ph(t,seg.down[0],seg.down[1]):0,curL=seg?seg.li:sp.rows.length;
    let stackTop=0;for(let i=0;i<Math.min(curL,sp.rows.length);i++)stackTop=sp.rows[i].zt;
    const lift=D.kind==='conv'?(sp.stackH-stackTop)*scale:0,base=y1-(D.kind==='conv'?Math.max(0,(plateH-PH-stackTop-120)*scale):0)-0;
    const by=D.kind==='conv'?y1-((sp.stackH-stackTop))*scale:y1;
    ctx.fillStyle=TC.line;ctx.fillRect(x0+8,y1,x1-x0-8,2);
    ctx.fillStyle=TC.wood;ctx.fillRect(cx-bw/2,by-PH*scale,bw,PH*scale);
    for(let i=0;i<Math.min(curL,sp.rows.length);i++){const r=sp.rows[i],zb=by-(PH+r.zb)*scale,hh=Bx.H*scale;ctx.fillStyle=TC.kraft;ctx.fillRect(cx-bw/2,zb-hh,bw,hh);ctx.strokeStyle=TC['kraft-edge'];ctx.strokeRect(cx-bw/2+.5,zb-hh+.5,bw-1,hh-1);if(r.l.pad){ctx.fillStyle=TC.pad;ctx.fillRect(cx-bw/2,zb,bw,Math.max(2,P.pad.t*scale))}}
    if(D.kind==='conv'){if(lift>0){ctx.strokeStyle=TC.mute;ctx.setLineDash([3,3]);ctx.beginPath();ctx.moveTo(cx-bw/2-14,y1);ctx.lineTo(cx-bw/2-14,by);ctx.moveTo(cx+bw/2+14,y1);ctx.lineTo(cx+bw/2+14,by);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=TC.mute;ctx.textAlign='center';ctx.fillText('HOIST',cx,y1+14)}
      const topNow=by-(PH+stackTop)*scale,plY=topNow-Bx.H*scale-6;ctx.fillStyle=TC.brand;ctx.fillRect(cx-bw/2-6,plY+Bx.H*scale,bw+12,4);ctx.fillStyle=TC.brand;ctx.textAlign='right';ctx.fillText('LAYER PLATE',cx-bw/2-10,plY+Bx.H*scale+4);
      if(seg&&seg.rows.some(r=>t>=r.push[0])){const hh=Bx.H*scale,yy=lerp(plY,topNow-hh,ease(downK));ctx.fillStyle=TC.kraft;ctx.globalAlpha=.95;ctx.fillRect(cx-bw/2,yy,bw,hh);ctx.globalAlpha=1;ctx.strokeStyle=TC['kraft-edge'];ctx.strokeRect(cx-bw/2+.5,yy+.5,bw-1,hh-1)}}
    else{const c=seg&&seg.cs.find(c=>t>=c.t0&&t<c.t1),r=seg?sp.rows[seg.li]:null;if(r){const hh=Bx.H*scale,zb=by-(PH+r.zb)*scale,n=seg.cs.filter(c=>t>=c.tl).length,k=r.n?n/r.n:0;ctx.fillStyle=TC.kraft;ctx.fillRect(cx-bw/2,zb-hh,bw*k,hh)}
      const headY=c?(t>=c.tm&&t<c.tl?by-(PH+(r?r.zt:0))*scale-6:40+20):60;ctx.fillStyle=TC.accent;ctx.fillRect(cx-16,Math.min(headY,y1-20)-10,32,10);ctx.strokeStyle=TC.brand;ctx.beginPath();ctx.moveTo(cx,30);ctx.lineTo(cx,Math.min(headY,y1-20)-10);ctx.stroke()}
    ctx.fillStyle=TC.mute;ctx.textAlign='center';ctx.font='600 10.5px '+TC.mono;ctx.fillText(`${doneLayers} / ${sp.rows.length} LAYERS`,cx,y1+26)}
  const done=D.kind==='conv'?D.segs.reduce((s,o)=>s+(t>=o.down[1]?o.rows.reduce((a,r)=>a+r.cs.length,0):0),0):D.segs.reduce((s,o)=>s+o.cs.filter(c=>t>=c.tl).length,0);
  $('#msHud').innerHTML=`<b style="color:var(--ink);font-size:13px">${tm(t)}</b> / ${tm(D.T)} · ${MS.speed}×<br>LAYER ${Math.min(li+1,sp.rows.length)} / ${sp.rows.length} · CASES ${done} / ${sp.boxes}<br><span style="color:var(--accent)">${esc(phase.toUpperCase())}</span>`}

/* ================= equipment schematic ================= */
function renderEquip(){const cv=$('#eqcv'),f=fit(cv);if(!f)return;const{ctx,w,h}=f,{L,W}=P.pallet,Bx=P.box,k=P.equip;
  {const bg=ctx.createLinearGradient(0,0,0,h);bg.addColorStop(0,TC.raised);bg.addColorStop(1,TC.canvas);ctx.fillStyle=bg;ctx.fillRect(0,0,w,h)}
  const ex=k==='conv'?{x0:-1700,x1:L+1700,y0:-500,y1:W+Math.max(Bx.L,Bx.W)+500}:k==='cmp'?{x0:-1900,x1:L+500,y0:-650,y1:W+650}:{x0:-1900,x1:L+400,y0:-1700,y1:W+400};
  const s=Math.min((w-60)/(ex.x1-ex.x0),(h-120)/(ex.y1-ex.y0)),ox=30+(w-60-(ex.x1-ex.x0)*s)/2-ex.x0*s,oy=90+(h-120+(ex.y1-ex.y0)*s)/2+ex.y0*s,view={s,w2s:(x,y)=>[ox+x*s,oy-y*s]};
  const callout=(x,y,tx,ty,t)=>{const[a,b]=view.w2s(x,y),[c,d]=view.w2s(tx,ty);ctx.strokeStyle=TC.accent;ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(c,d);ctx.stroke();ctx.fillStyle=TC.accent;ctx.beginPath();ctx.arc(a,b,3.5,0,7);ctx.fill();
    ctx.font='600 12px '+TC.ui;const tw2=ctx.measureText(t).width+14;ctx.fillStyle=TC.panel;ctx.strokeStyle=TC.line;ctx.beginPath();ctx.rect(c-tw2/2,d-11,tw2,22);ctx.fill();ctx.stroke();ctx.fillStyle=TC.ink;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(t,c,d)};
  drawPalletTop(ctx,view);const best=(UI.cands.find(c=>c.best)||{}).items||[];
  if(k==='conv'){const lY=W+140,lD=Math.max(Bx.L,Bx.W);msRoller(ctx,view,-1600,lY,L+40,lY+lD);msRect(ctx,view,-870,lY-40,-530,lY+lD+40,null,TC.accent,[5,4]);msRect(ctx,view,-20,lY+lD+40,L+20,lY+lD+66,TC.brand);msRect(ctx,view,L+40,lY-30,L+70,lY+lD+30,TC.ink);
    msRect(ctx,view,-40,0,L+40,W,null,TC.brand,[6,4]);[[-60,-10,-40,W+10],[L+40,-10,L+60,W+10],[-10,-60,L+10,-40],[-10,W+40,L+10,W+60]].forEach(r=>msRect(ctx,view,...r,TC.mute));
    best.slice(0,Math.ceil(best.length/2)).forEach(b=>drawCase(ctx,b,view));msBoxAt(ctx,view,-1300,lY+P.box.W/2,0);msBoxAt(ctx,view,-700,lY+P.box.L/2,90);
    msRoller(ctx,view,L+400,0,L+400+L,W);msLabel(ctx,view,L+400+L/2,W/2,'PALLET OUT →',TC.mute);
    callout(-700,lY+lD,-700,lY+lD+380,'Lift-and-turn station');callout(-1300,lY+lD/2,-1300,lY-330,'Infeed conveyor');callout(L/2,lY+lD+53,L/2+300,lY+lD+380,'Row pusher');callout(L+55,lY+lD/2,L+800,lY+lD+150,'Row gate');
    callout(L/2,W/2,L/2-200,-330,'Layer plate, pallet on hoist below');callout(L+50,W/2,L+700,-330,'Squeeze plates, all four sides')}
  else if(k==='cmp'){const fx0=-1550,fx1=L+300,fy0=-350,fy1=W+350,py=W/2;msRect(ctx,view,fx0,fy0,fx1,fy1,null,TC['line-strong']);msRect(ctx,view,fx0,fy0-30,fx1,fy0,TC.mute);msRect(ctx,view,fx0,fy1,fx1,fy1+30,TC.mute);
    msRoller(ctx,view,-1850,py-Bx.W/2-40,-200,py+Bx.W/2+40);msBoxAt(ctx,view,-450,py,0);best.slice(0,Math.ceil(best.length*0.6)).forEach(b=>drawCase(ctx,b,view));
    const gx=L*0.62;msRect(ctx,view,gx-70,fy0-20,gx+70,fy1+20,'rgba(0,73,144,.18)',TC.brand);const[a,b2]=view.w2s(gx,W*0.62);ctx.strokeStyle=TC.accent;ctx.lineWidth=2.5;ctx.strokeRect(a-30,b2-22,60,44);
    callout(-1100,py,-1100,fy1+260,'Infeed conveyor');callout(gx,fy1,gx+250,fy1+260,'Servo gantry beam (X)');callout(gx,W*0.62,gx+500,W*0.62+120,'Vacuum head: Y, Z and turn');callout(fx0,fy0,fx0+400,fy0-280,'Compact frame, about 3.0 × 1.9 m');callout(L/2,W/2,L/2-200,fy0-280,'Pallet in and out')}
  else{const bx=L/2,by=-1000,[a,b2]=view.w2s(bx,by);ctx.fillStyle=TC.brand;ctx.beginPath();ctx.arc(a,b2,320*s,0,7);ctx.fill();const n=k==='robot1'?1:2,gx=L*0.55,gy=W*0.55,[c,d]=view.w2s(gx,gy);
    ctx.strokeStyle=TC.brand;ctx.lineWidth=Math.max(10,170*s);ctx.lineCap='round';ctx.beginPath();ctx.moveTo(a,b2);ctx.lineTo(c,d);ctx.stroke();ctx.lineCap='butt';
    msRoller(ctx,view,-1850,W/2-Bx.W/2-40,-200,W/2+Bx.W/2+40);msBoxAt(ctx,view,-500,W/2,0);best.slice(0,Math.ceil(best.length*0.5)).forEach(b2=>drawCase(ctx,b2,view));
    for(let i=0;i<n;i++)msBoxAt(ctx,view,gx,gy+(i-(n-1)/2)*Bx.W,0,.9);ctx.strokeStyle=TC.accent;ctx.lineWidth=2.5;const[e1,e2]=view.w2s(gx-Bx.L/2-20,gy+n*Bx.W/2+20);ctx.strokeRect(e1,e2,(Bx.L+40)*s,(n*Bx.W+40)*s);
    callout(bx,by,bx+900,by-300,'Palletising robot');callout(gx,gy,gx+600,W+250,n>1?'Multi-pick gripper, '+zones().length+' zones':'Single-pick gripper');callout(-1100,W/2,-1100,W+250,'Infeed conveyor')}
  ctx.textAlign='left';ctx.textBaseline='alphabetic';ctx.fillStyle=TC.mute;ctx.font='600 10.5px '+TC.ui;ctx.fillText('TOP VIEW · SCHEMATIC, NOT TO SCALE FOR THE MACHINE',22,h-16);
  $('#eqHud').innerHTML=`<span class="eqfam">${esc(EQ[k].fam.toUpperCase())} PALLETISER</span><b>${esc(EQ[k].t)}</b>`}
