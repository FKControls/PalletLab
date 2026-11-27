"use strict";
/* ================= simulation (built-in 3D renderer, no libraries) ================= */
const SIM={playing:false,t:0,speed:2,sig:'',data:null,stat:null,bounds:null,raf:0,last:0,camSet:false,cam:{theta:0,phi:1,r:8000,tx:0,ty:0,tz:0},placed:0,layerNow:0,pose:null,k:null};
const tm=s=>{s=Math.max(0,s||0);const m=Math.floor(s/60),x=Math.floor(s%60);return m+':'+String(x).padStart(2,'0')};
const vA=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],vS=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],vK=(a,k)=>[a[0]*k,a[1]*k,a[2]*k],vD=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
  vC=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],vN=a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return[a[0]/l,a[1]/l,a[2]/l]};
const BOXF=[[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]];
function mkPoly(v,f,col,o){const mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9],c=[0,0,0];v.forEach(p=>{for(let k=0;k<3;k++){if(p[k]<mn[k])mn[k]=p[k];if(p[k]>mx[k])mx[k]=p[k];c[k]+=p[k]/v.length}});return Object.assign({v,f,col,mn,mx,c,a:1,sh:true,edge:true},o||{})}
function obox(c,ax,ay,az,hx,hy,hz,col,o){const v=[];for(const sx of[-1,1])for(const sy of[-1,1])for(const sz of[-1,1])v.push([c[0]+ax[0]*sx*hx+ay[0]*sy*hy+az[0]*sz*hz,c[1]+ax[1]*sx*hx+ay[1]*sy*hy+az[1]*sz*hz,c[2]+ax[2]*sx*hx+ay[2]*sy*hy+az[2]*sz*hz]);const pp=mkPoly(v,BOXF,col,o);pp.he=[hx,hy,hz];return pp}
function cub(x,y,z,lx,ly,lz,col,o){const a=((o&&o.yaw)||0)*D2R,c=Math.cos(a),s=Math.sin(a);return obox([x,y,z],[c,s,0],[-s,c,0],[0,0,1],Math.max(0.5,lx/2),Math.max(0.5,ly/2),Math.max(0.5,lz/2),col,o)}
function beam(p,q,w,h,col,side,o){o=o||{};const d=vS(q,p),len=Math.hypot(d[0],d[1],d[2])||1,u=vN(d),v=vN(side),wv=vN(vC(u,v));return obox(vK(vA(p,q),0.5),u,v,wv,len/2,w/2,h/2,col,o)}
function cyl(p,q,r,n,col,o){const u=vN(vS(q,p)),a=Math.abs(u[2])<0.9?[0,0,1]:[1,0,0],b1=vN(vC(u,a)),b2=vC(u,b1),v=[];for(const e of[p,q])for(let i=0;i<n;i++){const t=i/n*Math.PI*2;v.push(vA(e,vA(vK(b1,Math.cos(t)*r),vK(b2,Math.sin(t)*r))))}
  const f=[];for(let i=0;i<n;i++){const j=(i+1)%n;f.push([i,j,n+j,n+i])}f.push([...Array(n).keys()].reverse());f.push([...Array(n).keys()].map(i=>n+i));return mkPoly(v,f,col,o)}
const RGB={};function rgbOf(h){if(RGB[h])return RGB[h];let x=h.replace('#','');if(x.length===3)x=x.split('').map(c=>c+c).join('');const n=parseInt(x,16);return RGB[h]=[(n>>16)&255,(n>>8)&255,n&255]}
const LIGHT=vN([0.42,-0.3,0.86]),SUN=vN([-0.42,0.3,-0.86]);
function ensureSim(){if(UI.view!=='sim')return;try{const sig=snap()+'|'+TC.canvas;if(sig!==SIM.sig){SIM.sig=sig;SIM.data=getSim();if(!SIM.data)return;SIM.stat=buildStatic();SIM.t=Math.min(SIM.t,SIM.data.T);if(!SIM.camSet){camPreset('cell');SIM.camSet=true}}simMsg('');startLoop()}catch(e){simMsg('The simulation could not start: '+e.message);console.error(e)}}
function simMsg(t){const m=$('#simMsg');m.hidden=!t;m.textContent=t||''}
function buildStatic(){const D=SIM.data,c=P.cell,PL=P.pallet,PH=PL.H,G=D.G,fz=-PH,dark=isDark(),out=[],flat=[];
  const pts=[[0,0],[PL.L,PL.W],[G.bx,G.by],[D.conv.x0,D.conv.y0],[D.conv.x1,D.conv.y1]];if(D.np)pts.push([D.pd.x-PL.L/2,D.pd.y-PL.W/2],[D.pd.x+PL.L/2,D.pd.y+PL.W/2]);
  const x0=Math.min(...pts.map(p=>p[0]))-900,x1=Math.max(...pts.map(p=>p[0]))+900,y0=Math.min(...pts.map(p=>p[1]))-900,y1=Math.max(...pts.map(p=>p[1]))+900;
  SIM.bounds={x0,x1,y0,y1,cx:(x0+x1)/2,cy:(y0+y1)/2,size:Math.max(x1-x0,y1-y0),fz};
  const amber='#f2b337',m0=150,mk=45,fl=(ax,ay,bx,by,col)=>flat.push({pts:[[ax,ay,fz+1],[bx,ay,fz+1],[bx,by,fz+1],[ax,by,fz+1]],col});
  fl(-m0-mk/2,-m0-mk/2,PL.L+m0+mk/2,-m0+mk/2,amber);fl(-m0-mk/2,PL.W+m0-mk/2,PL.L+m0+mk/2,PL.W+m0+mk/2,amber);fl(-m0-mk/2,-m0,-m0+mk/2,PL.W+m0,amber);fl(PL.L+m0-mk/2,-m0,PL.L+m0+mk/2,PL.W+m0,amber);
  {const r=Math.max(500,G.R*0.17);fl(G.bx-r,G.by-r,G.bx+r,G.by+r,dark?'#13253c':'#c4cfdb')}
  const WT={tx:'wood',spec:0.02,fcol:'#c4a47a'},WT2={tx:'wood',spec:0.02,fcol:'#a98a62'},wood='#fff4e6',wood2='#d6c2a6',tb=22,bb=22,blk=Math.max(20,PH-tb-bb-22),n=7,bw=Math.min(145,PL.W/(n*1.15)),gp=(PL.W-n*bw)/(n-1);
  [0.07,0.5,0.93].forEach(f=>out.push(cub(PL.L/2,PL.W*f,fz+bb/2,PL.L,120,bb,wood,WT)));
  [0.07,0.5,0.93].forEach(a=>[0.07,0.5,0.93].forEach(b=>out.push(cub(PL.L*a,PL.W*b,-tb-22-blk/2,120,140,blk,wood2,WT2))));
  [0.07,0.5,0.93].forEach(f=>out.push(cub(PL.L*f,PL.W/2,-tb-11,100,PL.W,22,wood2,WT2)));
  for(let i=0;i<n;i++)out.push(cub(PL.L/2,i*(bw+gp)+bw/2,-tb/2,PL.L,bw,tb,wood,WT));
  const cv=D.conv,u=cv.u,ax=!!u.x,len=cv.len,wd=cv.width,mid=[(cv.x0+cv.x1)/2,(cv.y0+cv.y1)/2],zc=cv.z,frame='#3a4656',roll='#cfd5dc',galv='#a9b2bc',at=(t,off,z)=>[cv.x0+(cv.x1-cv.x0)*t+(ax?0:off),cv.y0+(cv.y1-cv.y0)*t+(ax?off:0),z];
  out.push(cub(mid[0],mid[1],zc-80,ax?len:wd,ax?wd:len,30,dark?'#1b2633':'#3b4756'));
  [-1,1].forEach(sg=>{const o1=sg*(wd/2+30),o2=sg*(wd/2+46);out.push(cub(mid[0]+(ax?0:o1),mid[1]+(ax?o1:0),zc-50,ax?len:12,ax?12:len,130,frame,{spec:.35}));out.push(cub(mid[0]+(ax?0:o2),mid[1]+(ax?o2:0),zc-112,ax?len:36,ax?36:len,8,frame,{spec:.35}));out.push(cub(mid[0]+(ax?0:o2),mid[1]+(ax?o2:0),zc+12,ax?len:36,ax?36:len,8,frame,{spec:.35}))});
  const nR=Math.min(48,Math.floor(len/85));for(let i=0;i<nR;i++){const t=(i+0.5)/nR;out.push(cyl(at(t,-wd/2-22,zc-25),at(t,wd/2+22,zc-25),25,10,roll,{sh:false,spec:.8,edge:false}))}
  [-1,1].forEach(sg=>{const A=at(0.5,sg*(wd/2+8),zc+75);out.push(cub(A[0],A[1],A[2],ax?len:12,ax?12:len,24,galv,{spec:.6}));for(let i=0;i<=Math.floor(len/700);i++){const Bp=at(Math.min(1,i*700/len),sg*(wd/2+30),zc+35);out.push(cub(Bp[0],Bp[1],Bp[2],14,14,90,galv,{spec:.5}))}});
  const legH=zc-95-fz;if(legH>0)for(let i=0;i<=Math.floor(len/1100);i++){const t=Math.min(1,i*1100/len);[-1,1].forEach(sg=>{const Lp=at(t,sg*(wd/2+30),0);out.push(cub(Lp[0],Lp[1],fz+legH/2,50,50,legH,frame,{spec:.3}));out.push(cub(Lp[0],Lp[1],fz+5,110,110,10,'#20262d'))});const Cb=at(t,0,fz+legH*0.35);out.push(cub(Cb[0],Cb[1],Cb[2],ax?40:wd+60,ax?wd+60:40,30,frame))}
  {const Mo=at(0.12,0,zc-205);out.push(cub(Mo[0],Mo[1],Mo[2],ax?280:200,ax?200:280,150,'#2f3a47',{spec:.3}));out.push(cyl(at(0.12,wd/2-40,zc-205),at(0.12,wd/2+170,zc-205),70,14,'#1659ad',{spec:.45}))}
  out.push(cub(cv.x1+u.x*15,cv.y1+u.y*15,zc+40,ax?20:wd+120,ax?wd+120:20,140,amber,{spec:.3}));
  {const tp=1-170/len,pe=at(tp,wd/2+70,zc+70),pr2=at(tp,-wd/2-70,zc+70);out.push(cub(pe[0],pe[1],pe[2],40,40,70,'#20262d',{spec:.4}));out.push(cub(pr2[0],pr2[1],pr2[2],40,40,70,'#20262d',{spec:.4}));const led=at(tp,wd/2+70,zc+110);out.push(cub(led[0],led[1],led[2],18,18,14,'#e2463b',{spec:.6,sh:false}))}
  if(D.np){const sh=D.magBase-fz,st=dark?'#4a5868':'#7d8a99';out.push(cub(D.pd.x,D.pd.y,D.magBase-15,PL.L*0.92,PL.W*0.92,30,st));[[-1,-1],[1,-1],[1,1],[-1,1]].forEach(([a,b])=>out.push(cub(D.pd.x+a*PL.L*0.42,D.pd.y+b*PL.W*0.42,fz+(sh-30)/2,60,60,sh-30,st)));[[-1,-1],[1,-1],[1,1],[-1,1]].forEach(([a,b])=>out.push(cub(D.pd.x+a*(PL.L/2+30),D.pd.y+b*(PL.W/2+30),D.magBase+250,40,40,620,amber)))}
  const FH=2000,fx0=x0+250,fx1=x1-250,fy0=y0+250,fy1=y1-250,panel=dark?'#8fb2dc':'#2e4560';
  [[fx0,fy0,fx1,fy0],[fx1,fy0,fx1,fy1],[fx1,fy1,fx0,fy1],[fx0,fy1,fx0,fy0]].forEach(([ax_,ay,bx,by])=>{const Lg=Math.hypot(bx-ax_,by-ay),nn=Math.max(1,Math.ceil(Lg/1400));
    for(let i=0;i<nn;i++){const t0=i/nn,t1=(i+1)/nn,px=ax_+(bx-ax_)*(t0+t1)/2,py=ay+(by-ay)*(t0+t1)/2,yaw=Math.atan2(by-ay,bx-ax_)/D2R;
      out.push(cub(px,py,fz+150+(FH-250)/2,Lg/nn-70,8,FH-250,'#ffffff',{yaw,tx:'mesh',fcol:panel,fa:dark?0.13:0.14,edge:false,sh:false,fence:true,spec:0}));
      out.push(cub(ax_+(bx-ax_)*t0,ay+(by-ay)*t0,fz+FH/2,60,60,FH,amber,{fence:true,spec:.3}));out.push(cub(ax_+(bx-ax_)*t0,ay+(by-ay)*t0,fz+5,140,140,10,amber,{fence:true}));
      out.push(cub(px,py,fz+FH-40,Lg/nn,40,40,amber,{yaw,fence:true,spec:.3}));out.push(cub(px,py,fz+130,Lg/nn,40,40,amber,{yaw,fence:true,spec:.3}))}});
  return{polys:out,flat}}
function robotPolys(k,G,a,out){const PH=P.pallet.H,ca=Math.cos(k.th),sa=Math.sin(k.th),W=(r,z)=>[G.bx+r*ca,G.by+r*sa,z-PH],nr=[-sa,ca,0],navy='#1659ad',wht=isDark()?'#d3dbe5':'#edf1f5',dk='#38434f',fz=-PH,pedH=G.h1-0.17*G.R,tH=G.h1-pedH,pn={spec:.42},pw={spec:.35},pd={spec:.3};
  out.push(cub(G.bx,G.by,fz+15,1000,1000,30,'#5b6570',{spec:.25}));[[-1,-1],[1,-1],[1,1],[-1,1]].forEach(([i,j])=>out.push(cyl([G.bx+i*420,G.by+j*420,fz+30],[G.bx+i*420,G.by+j*420,fz+54],24,8,'#2a3138',{spec:.5,sh:false})));
  out.push(cyl([G.bx,G.by,fz+30],[G.bx,G.by,fz+pedH-40],360,20,dk,pd));out.push(cyl([G.bx,G.by,fz+pedH-60],[G.bx,G.by,fz+pedH],410,20,'#2a333c',pd));
  out.push(obox([G.bx+40*ca,G.by+40*sa,fz+pedH+tH/2],[ca,sa,0],[-sa,ca,0],[0,0,1],380,330,tH/2,navy,pn));
  out.push(cyl(vA([G.bx-200*ca,G.by-200*sa,fz+pedH+tH*0.55],vK(nr,330)),vA([G.bx-200*ca,G.by-200*sa,fz+pedH+tH*0.55],vK(nr,450)),120,14,wht,pw));
  const S=W(k.S.r,k.S.z),E=W(k.E.r,k.E.z),Wp=W(k.W.r,k.W.z),F=W(k.F.r,k.F.z),dEW=vN(vS(E,Wp)),back=vA(E,vK(dEW,300));
  out.push(beam(S,E,300,270,navy,nr,pn));out.push(beam(back,Wp,230,200,navy,nr,pn));out.push(beam(vA(back,vK(dEW,170)),back,360,360,dk,nr,pd));
  out.push(cyl(vA(S,vK(nr,-235)),vA(S,vK(nr,235)),170,18,wht,pw));out.push(cyl(vA(E,vK(nr,-185)),vA(E,vK(nr,185)),130,18,wht,pw));
  out.push(beam(vA(W(k.S.r-240,k.S.z+210),vK(nr,215)),vA(W(k.W.r-70,k.W.z+170),vK(nr,215)),46,46,wht,nr,pw));
  out.push(cyl(vA(W(-120,G.h1+60),vK(nr,-250)),vA(vK(vA(S,E),0.5),vK(nr,-175)),30,8,'#1b1f24',{spec:.25}));out.push(cyl(vA(vK(vA(S,E),0.5),vK(nr,-175)),vA(E,vK(nr,-205)),30,8,'#1b1f24',{spec:.25}));
  out.push(beam(W(k.W.r-110,k.W.z),W(k.F.r+110,k.W.z),230,230,navy,nr,pn));out.push(cyl(W(k.F.r,k.W.z-115),F,95,16,dk,pd));
  gripperPolys(F,a,out)}
function gripperPolys(F,a,out){const G=P.gripper,Z=zones(),H=Math.max(120,+G.hgt||300),c=Math.cos(a*D2R),s=Math.sin(a*D2R),T=(x,y,z)=>[F[0]+x*c-y*s,F[1]+x*s+y*c,F[2]+z],ax=[c,s,0],ay=[-s,c,0],az=[0,0,1],steel=isDark()?'#9aa3ad':'#a3acb6',dk='#2c3540';
  const B=(x,y,z,lx,ly,lz,col)=>out.push(obox(T(x,y,z),ax,ay,az,Math.max(1,lx/2),Math.max(1,ly/2),Math.max(1,lz/2),col,{spec:col===steel?.6:.3}));let nCup=0;
  out.push(cyl(F,[F[0],F[1],F[2]-40],130,12,dk));const fy=-70,pr=Math.max(30,Math.min(60,Math.min(G.L,G.W)*0.06));
  B(0,G.W/2-pr/2,fy,G.L,pr,50,steel);B(0,-G.W/2+pr/2,fy,G.L,pr,50,steel);B(G.L/2-pr/2,0,fy,pr,G.W-2*pr,50,steel);B(-G.L/2+pr/2,0,fy,pr,G.W-2*pr,50,steel);B(0,0,fy+5,G.L-2*pr,pr*0.7,40,steel);
  Z.forEach(z=>{const zb=-H;
    if(G.type==='vacuum'){const{d}=cupGeom(),cs=zoneCupsRel(z),post=(fy-25)-(zb+60);let a0=-40,b0=-40,a1=40,b1=40;if(cs.length){a0=1e9;b0=1e9;a1=-1e9;b1=-1e9;cs.forEach(c=>{a0=Math.min(a0,c.x);a1=Math.max(a1,c.x);b0=Math.min(b0,c.y);b1=Math.max(b1,c.y)})}
      const pd=d/2+12;B(z.x+(a0+a1)/2,z.y+(b0+b1)/2,zb+45,a1-a0+2*pd,b1-b0+2*pd,30,dk);cs.forEach(c=>{if(nCup>=128)return;nCup++;out.push(cyl(T(z.x+c.x,z.y+c.y,zb+2),T(z.x+c.x,z.y+c.y,zb+30),d/2,8,'#1d2228',{spec:.15}))});
      if(post>0)B(z.x,z.y,(fy-25+zb+60)/2,60,60,post,steel);B(z.x+Math.min(z.w/2-50,110),z.y,fy+48,70,90,46,'#f2b337')}
    else if(G.type==='clamp'){const plH=Math.min(P.box.H*0.8,420),cz=zb+40-plH/2;if(!z.rot){B(z.x,z.y+z.h/2+12,cz,z.w,20,plH,dk);B(z.x,z.y-z.h/2-12,cz,z.w,20,plH,dk)}else{B(z.x+z.w/2+12,z.y,cz,20,z.h,plH,dk);B(z.x-z.w/2-12,z.y,cz,20,z.h,plH,dk)}B(z.x,z.y,(fy-25+zb+40)/2,60,60,(fy-25)-(zb+40),steel)}
    else{for(let i=0;i<3;i++){const o=(i+1)/4;if(!z.rot)B(z.x,z.y-z.h/2+z.h*o,zb-P.box.H-12,z.w+40,40,20,dk);else B(z.x-z.w/2+z.w*o,z.y,zb-P.box.H-12,40,z.h+40,20,dk)}const hh=(fy-25)-(zb-P.box.H-12);B(z.x-z.w/2-22,z.y,(fy-25+zb-P.box.H-12)/2,30,60,hh,dk)}})}
function casePoly(x,y,z,rot,out){const B=P.box,a=rot*D2R,c=Math.cos(a),s=Math.sin(a);out.push(cub(x,y,z,B.L,B.W,B.H,'#ffffff',{yaw:rot,tx:'case',spec:.06,fcol:TC.kraft,tape:{c:[x,y,z+B.H/2+0.6],ax:[c,s,0],ay:[-s,c,0],hx:B.L/2,tw:Math.min(B.L,B.W)*0.065}}))}
function simDynamic(t){const D=SIM.data,c=P.cell,B=P.box,G=D.G,pose=poseAt(t),k=ik(pose,G),Z=zones(),u=D.conv.u,out=[];SIM.pose=pose;SIM.k=k;
  robotPolys(k,G,pose.a,out);const tcp={x:k.Fw.x,y:k.Fw.y,z:k.Fw.z-G.toolH},PHY=physics();let placed=0,layer=0,fell=0;
  D.cases.forEach(cs=>{if(t<cs.appear)return;const z=Z[cs.zi]||Z[0];
    if(t<cs.attach){const v=rotV(z.x,z.y,D.aPick),p=Math.min(1,Math.max(0,(t-cs.appear)/Math.max(0.01,cs.arrive-cs.appear))),bk=(1-p)*2600;casePoly(c.inX+v.x-u.x*bk,c.inY+v.y-u.y*bk,+c.inZ+B.H/2,D.aPick+z.rot,out)}
    else if(t<cs.release){const v=rotV(z.x,z.y,pose.a);casePoly(tcp.x+v.x,tcp.y+v.y,tcp.z-B.H/2,pose.a+z.rot,out)}
    else{const fl=PHY.falls.get(cs.layer+':'+cs.b.id);if(fl){const X=fallXform(fl,t-cs.release);out.push(obox(X.c,X.ax,X.ay,X.az,B.L/2,B.W/2,B.H/2,'#ffffff',{tx:'case',spec:.06,fcol:TC.kraft}));fell++}else casePoly(cs.b.x,cs.b.y,cs.zb+B.H/2,cs.b.rot,out);placed++;layer=Math.max(layer,cs.layer+1)}});SIM.fell=fell;
  const t2=Math.max(3,P.pad.t),PL=P.pallet,pc=isDark()?'#7590b2':'#aabdd2';
  D.pads.forEach(pd=>{let x,y,zz;if(t<pd.pick){x=D.pd.x;y=D.pd.y;zz=pd.magTop-t2/2}else if(t<pd.rel){x=tcp.x;y=tcp.y;zz=tcp.z-t2/2}else{x=PL.L/2;y=PL.W/2;zz=pd.z-t2/2}out.push(cub(x,y,zz,PL.L,PL.W,t2,'#ffffff',{tx:'pad',fcol:pc,spec:.02}))});
  SIM.placed=placed;SIM.layerNow=layer;return out}
function camBasis(w,h){const C=SIM.cam,st=Math.sin(C.phi),pos=[C.tx+C.r*st*Math.cos(C.theta),C.ty+C.r*st*Math.sin(C.theta),C.tz+C.r*Math.cos(C.phi)],f=vN(vS([C.tx,C.ty,C.tz],pos));let r=vC(f,[0,0,1]);r=Math.hypot(...r)<1e-6?[1,0,0]:vN(r);return{pos,f,r,u:vC(r,f),foc:h/2/Math.tan(19*D2R),w,h}}
function toCam(p,B){const d=vS(p,B.pos);return[vD(d,B.r),vD(d,B.u),vD(d,B.f)]}
function clipNear(cs,near){const out=[];for(let i=0;i<cs.length;i++){const a=cs[i],b=cs[(i+1)%cs.length],ia=a[2]>=near,ib=b[2]>=near;if(ia)out.push(a);if(ia!==ib){const t=(near-a[2])/(b[2]-a[2]);out.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,near])}}return out}
const scr=(q,B)=>[B.w/2+q[0]/q[2]*B.foc,B.h/2-q[1]/q[2]*B.foc];
function fillPoly(ctx,pts){ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath()}
function hull(pts){pts=pts.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1]);const cr=(o,a,b)=>(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]),lo=[],up=[];for(const p of pts){while(lo.length>=2&&cr(lo[lo.length-2],lo[lo.length-1],p)<=0)lo.pop();lo.push(p)}for(let i=pts.length-1;i>=0;i--){const p=pts[i];while(up.length>=2&&cr(up[up.length-2],up[up.length-1],p)<=0)up.pop();up.push(p)}up.pop();lo.pop();return lo.concat(up)}
function cmpPoly(A,B,cp){for(let k=2;k>=0;k--){if(A.mx[k]<=B.mn[k]+0.5)return cp[k]>=B.mn[k]?-1:1;if(B.mx[k]<=A.mn[k]+0.5)return cp[k]>=A.mn[k]?1:-1}return B.dist-A.dist}
let shadowCv=null;
function simRender(){const cv=$('#simcv'),ft=fit(cv);if(!ft||!SIM.data)return;const{ctx,w,h}=ft,Bc=camBasis(w,h),b=SIM.bounds,fz=b.fz,dark=isDark(),near=80;
  const g=ctx.createLinearGradient(0,0,0,h);g.addColorStop(0,dark?'#081321':'#eef3f8');g.addColorStop(1,dark?'#0c1c30':'#dfe6ee');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
  const drawFlat=(pts3,fill,stroke)=>{const c=clipNear(pts3.map(p=>toCam(p,Bc)),near);if(c.length<3)return;fillPoly(ctx,c.map(q=>scr(q,Bc)));if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.stroke()}};
  const E=9000;drawFlat([[b.x0-E,b.y0-E,fz],[b.x1+E,b.y0-E,fz],[b.x1+E,b.y1+E,fz],[b.x0-E,b.y1+E,fz]],dark?'#0b1829':'#d3dbe4');
  ctx.lineWidth=1;ctx.strokeStyle=dark?'rgba(80,130,190,.18)':'rgba(70,95,125,.16)';ctx.beginPath();
  const gx0=Math.floor((b.x0-3000)/500)*500,gx1=b.x1+3000,gy0=Math.floor((b.y0-3000)/500)*500,gy1=b.y1+3000,seg=(p,q)=>{let a=toCam(p,Bc),c=toCam(q,Bc);if(a[2]<near&&c[2]<near)return;if(a[2]<near){const t=(near-a[2])/(c[2]-a[2]);a=[a[0]+(c[0]-a[0])*t,a[1]+(c[1]-a[1])*t,near]}if(c[2]<near){const t=(near-c[2])/(a[2]-c[2]);c=[c[0]+(a[0]-c[0])*t,c[1]+(a[1]-c[1])*t,near]}const A=scr(a,Bc),C=scr(c,Bc);ctx.moveTo(A[0],A[1]);ctx.lineTo(C[0],C[1])};
  for(let x=gx0;x<=gx1;x+=500)seg([x,gy0,fz],[x,gy1,fz]);for(let y=gy0;y<=gy1;y+=500)seg([gx0,y,fz],[gx1,y,fz]);ctx.stroke();
  SIM.stat.flat.forEach(fp=>drawFlat(fp.pts,fp.col));
  const polys=SIM.stat.polys.concat(simDynamic(SIM.t));
  if(!shadowCv)shadowCv=document.createElement('canvas');if(shadowCv.width!==cv.width||shadowCv.height!==cv.height){shadowCv.width=cv.width;shadowCv.height=cv.height}
  const sc=shadowCv.getContext('2d'),dpr=cv.width/w;sc.setTransform(1,0,0,1,0,0);sc.clearRect(0,0,shadowCv.width,shadowCv.height);sc.setTransform(dpr,0,0,dpr,0,0);sc.fillStyle='#000';
  polys.forEach(p=>{if(!p.sh)return;const pts=[];for(const v of p.v){const dz=(v[2]-fz)/SUN[2],q=toCam([v[0]-SUN[0]*dz,v[1]-SUN[1]*dz,fz],Bc);if(q[2]<near)return;pts.push(scr(q,Bc))}const hl=hull(pts);if(hl.length<3)return;fillPoly(sc,hl);sc.fill()});
  ctx.save();ctx.globalAlpha=dark?0.34:0.2;ctx.setTransform(1,0,0,1,0,0);ctx.drawImage(shadowCv,0,0);ctx.restore();
  const cp=Bc.pos;polys.forEach(p=>p.dist=Math.hypot(p.c[0]-cp[0],p.c[1]-cp[1],p.c[2]-cp[2]));polys.sort((A,B)=>cmpPoly(A,B,cp));
  ctx.lineJoin='round';
  polys.forEach(p=>{const cam=p.v.map(v=>toCam(v,Bc)),base=rgbOf(p.fcol||p.col);if(cam.some(q=>q[2]<near)&&!p.fence)return;ctx.globalAlpha=p.fa!=null?p.fa:p.a;
    for(const f of p.f){const v0=p.v[f[0]],n0=vN(vC(vS(p.v[f[1]],v0),vS(p.v[f[2]],v0)));let fc=[0,0,0];f.forEach(i=>{fc=vA(fc,vK(p.v[i],1/f.length))});const n=vD(n0,vS(fc,p.c))<0?vK(n0,-1):n0;
      if(vD(n,vS(cp,fc))<=0)continue;const cs=f.map(i=>cam[i]);if(cs.some(q=>q[2]<near))continue;const sp=cs.map(q=>scr(q,Bc));
      const k=0.5+0.42*Math.max(0,vD(n,LIGHT))+(n[2]>0.9?0.08:0);ctx.fillStyle=`rgb(${Math.min(255,base[0]*k)|0},${Math.min(255,base[1]*k)|0},${Math.min(255,base[2]*k)|0})`;fillPoly(ctx,sp);ctx.fill();
      if(p.edge){ctx.strokeStyle='rgba(10,20,30,.22)';ctx.lineWidth=0.7;ctx.stroke()}
      if(p.tape&&n[2]>0.9){const T=p.tape,q=[vA(vA(T.c,vK(T.ax,-T.hx)),vK(T.ay,-T.tw)),vA(vA(T.c,vK(T.ax,T.hx)),vK(T.ay,-T.tw)),vA(vA(T.c,vK(T.ax,T.hx)),vK(T.ay,T.tw)),vA(vA(T.c,vK(T.ax,-T.hx)),vK(T.ay,T.tw))].map(v=>toCam(v,Bc));
        if(q.every(x=>x[2]>=near)){const tb=rgbOf(TC.tape);ctx.fillStyle=`rgb(${Math.min(255,tb[0]*k)|0},${Math.min(255,tb[1]*k)|0},${Math.min(255,tb[2]*k)|0})`;fillPoly(ctx,q.map(x=>scr(x,Bc)));ctx.fill()}}}
    ctx.globalAlpha=1})}
/* ---------- realistic materials: shared helpers ---------- */
function seeded(n){let s=(n>>>0)||1;return()=>{s=(s*1664525+1013904223)>>>0;return s/4294967296}}
function shadeHex(h,f){const c=rgbOf(h.trim?h.trim():h),m=f<0?0:255,t=Math.abs(f);return`rgb(${Math.round(c[0]+(m-c[0])*t)},${Math.round(c[1]+(m-c[1])*t)},${Math.round(c[2]+(m-c[2])*t)})`}
function noiseFill(g,x,y,w,h,amp,seed){x=Math.max(0,x|0);y=Math.max(0,y|0);w=Math.max(1,w|0);h=Math.max(1,h|0);const id=g.getImageData(x,y,w,h),d=id.data,r=seeded(seed);for(let i=0;i<d.length;i+=4){if(!d[i+3])continue;const n=(r()-0.5)*amp;d[i]+=n;d[i+1]+=n;d[i+2]+=n}g.putImageData(id,x,y)}
const MAT={kraft:'#c9a26b',kraftD:'#8a6638',tape:'#b0834a',wood:'#c7a477',woodD:'#8f6c43',pad:'#bda07a'};
function labelSides(){const l=P.box.label;return l==='L'?'long':l==='W'?'short':''}
/* label artwork, drawn in mm units (g already scaled so 1 unit = 1 mm) */
function drawLabelArt(g,cx,cy,lw,lh,seed){const r=seeded(seed);g.save();g.translate(cx-lw/2,cy-lh/2);
  g.fillStyle='rgba(0,0,0,.18)';g.fillRect(1.2,1.6,lw,lh);g.fillStyle='#fbfbf8';g.fillRect(0,0,lw,lh);g.strokeStyle='#c9c9c4';g.lineWidth=0.6;g.strokeRect(0.3,0.3,lw-0.6,lh-0.6);
  const pad=lw*0.06,tx=pad;g.fillStyle='#1d2329';g.textBaseline='top';g.font=`700 ${lh*0.11}px Arial,Helvetica,sans-serif`;
  const nm=(P.box.name||'CASE').toUpperCase();g.fillText(nm.length>26?nm.slice(0,25)+'…':nm,tx,pad*0.8,lw-2*pad);
  g.font=`500 ${lh*0.075}px Arial,Helvetica,sans-serif`;g.fillStyle='#3a434c';g.fillText(`${P.box.L} x ${P.box.W} x ${P.box.H} mm   ${P.box.kg} kg`,tx,pad*0.8+lh*0.15,lw-2*pad);
  g.fillRect(tx,pad*0.8+lh*0.27,lw-2*pad,0.5);
  const by=pad*0.8+lh*0.33,bh=lh*0.42,bx0=tx+lw*0.04,bx1=lw-pad-lw*0.04;let x=bx0;g.fillStyle='#111';
  while(x<bx1){const wbar=(0.35+r()*1.1)*lw/150;if(r()>0.42)g.fillRect(x,by,Math.min(wbar,bx1-x),bh);x+=wbar+(0.3+r()*0.9)*lw/150}
  g.font=`500 ${lh*0.075}px "Courier New",monospace`;g.fillStyle='#1d2329';g.textAlign='center';g.fillText('(00) 3 9312345 '+String(100000000+Math.floor(r()*899999999))+' 7',lw/2,by+bh+lh*0.03,lw-2*pad);g.restore()}
function drawThisWayUp(g,x,y,s,col){g.save();g.strokeStyle=col;g.fillStyle=col;g.lineWidth=s*0.09;g.lineCap='round';
  for(const dx of[-s*0.28,s*0.28]){g.beginPath();g.moveTo(x+dx,y+s*0.45);g.lineTo(x+dx,y-s*0.2);g.stroke();g.beginPath();g.moveTo(x+dx-s*0.17,y-s*0.12);g.lineTo(x+dx,y-s*0.42);g.lineTo(x+dx+s*0.17,y-s*0.12);g.closePath();g.fill()}
  g.beginPath();g.moveTo(x-s*0.5,y+s*0.55);g.lineTo(x+s*0.5,y+s*0.55);g.stroke();g.restore()}
/* one carton face, mm units. kind: top | bottom | long | short */
function drawCartonFace(g,w,h,kind,seed){const r=seeded(seed),side=kind==='long'||kind==='short';
  const gr=g.createLinearGradient(0,0,w,h);gr.addColorStop(0,shadeHex(MAT.kraft,.06));gr.addColorStop(.6,MAT.kraft);gr.addColorStop(1,shadeHex(MAT.kraft,-.06));g.fillStyle=gr;g.fillRect(0,0,w,h);
  g.globalAlpha=.035;for(let i=0;i<10;i++){g.fillStyle=r()>.5?'#5a3d15':'#fff3d6';const xx=r()*w,ww=r()*w*0.12;g.fillRect(xx,0,ww,h)}g.globalAlpha=1;
  const eg=(x0,y0,x1,y1)=>{const q=g.createLinearGradient(x0,y0,x1,y1);q.addColorStop(0,'rgba(70,45,15,.28)');q.addColorStop(1,'rgba(70,45,15,0)');return q},e=Math.min(w,h)*0.05;
  g.fillStyle=eg(0,0,e,0);g.fillRect(0,0,e,h);g.fillStyle=eg(w,0,w-e,0);g.fillRect(w-e,0,e,h);g.fillStyle=eg(0,0,0,e);g.fillRect(0,0,w,e);g.fillStyle=eg(0,h,0,h-e);g.fillRect(0,h-e,w,e);
  const tw=Math.min(48,Math.min(P.box.L,P.box.W)*0.16);
  if(kind==='top'){g.strokeStyle='rgba(60,38,12,.55)';g.lineWidth=1.1;g.beginPath();g.moveTo(0,h/2);g.lineTo(w,h/2);g.stroke();
    g.fillStyle='rgba(176,131,74,.92)';g.fillRect(0,h/2-tw/2,w,tw);g.fillStyle='rgba(255,240,210,.28)';g.fillRect(0,h/2-tw*0.32,w,tw*0.16);g.fillStyle='rgba(90,60,25,.25)';g.fillRect(0,h/2+tw/2-1,w,1)}
  if(kind==='bottom'){g.strokeStyle='rgba(60,38,12,.4)';g.lineWidth=1;g.beginPath();g.moveTo(0,h/2);g.lineTo(w,h/2);g.stroke()}
  if(side){g.strokeStyle='rgba(70,45,15,.35)';g.lineWidth=0.9;[h*0.025,h*0.975].forEach(yy=>{g.beginPath();g.moveTo(0,yy);g.lineTo(w,yy);g.stroke()})}
  if(kind==='short'){const tl=Math.min(70,h*0.3);g.fillStyle='rgba(176,131,74,.92)';g.fillRect(w/2-tw/2,0,tw,tl);g.fillRect(w/2-tw/2,h-tl,tw,tl);g.fillStyle='rgba(255,240,210,.25)';g.fillRect(w/2-tw*0.3,0,tw*0.14,tl);g.fillRect(w/2-tw*0.3,h-tl,tw*0.14,tl)}
  const lab=labelSides()===kind;
  if(lab){const lw=Math.min(150,w*0.62),lh=Math.min(100,h*0.62,lw*0.7);drawLabelArt(g,kind==='short'?w*0.5+(w*0.5-lw/2>tw?0:0):w*0.55,h*0.55,lw,lh,seed+7)}
  else if(kind==='short'||(kind==='long'&&labelSides()==='')){const s=Math.min(h*0.22,w*0.2,60);drawThisWayUp(g,w-s*0.9,s*0.95,s,'rgba(55,35,12,.75)')}
  if(kind==='long'&&!lab){g.fillStyle='rgba(55,35,12,.6)';g.font=`700 ${Math.min(h*0.09,24)}px Arial,Helvetica,sans-serif`;g.textBaseline='bottom';g.fillText('FRAGILE · HANDLE WITH CARE',w*0.06,h*0.92,w*0.7)}}
function drawWoodPlank(g,w,h,seed){const r=seeded(seed);g.fillStyle=MAT.wood;g.fillRect(0,0,w,h);
  for(let i=0;i<Math.round(h/10);i++){const y=r()*h,a=0.05+r()*0.12,amp=1+r()*4,fq=0.004+r()*0.01,ph=r()*6;g.strokeStyle=`rgba(${r()>.5?'95,62,28':'230,200,150'},${a})`;g.lineWidth=0.6+r()*1.6;g.beginPath();for(let x=0;x<=w;x+=8){const yy=y+Math.sin(x*fq+ph)*amp;x?g.lineTo(x,yy):g.moveTo(x,yy)}g.stroke()}
  for(let k=0;k<2;k++){const kx=r()*w,ky=r()*h,rr=4+r()*8;const q=g.createRadialGradient(kx,ky,0,kx,ky,rr);q.addColorStop(0,'rgba(80,50,20,.7)');q.addColorStop(1,'rgba(80,50,20,0)');g.fillStyle=q;g.beginPath();g.ellipse(kx,ky,rr*2.2,rr,0,0,7);g.fill()}}

/* ---------- texture atlas for the 3D simulation ---------- */
const ATLAS_N=2048,ATLAS_C=512,ATLAS_PAD=12;let ATL=null;
function makeAtlas(){const cv=document.createElement('canvas');cv.width=cv.height=ATLAS_N;const g=cv.getContext('2d'),B=P.box,k=(ATLAS_C-2*ATLAS_PAD)/Math.max(B.L,B.W,B.H),cells=[];
  const cell=(i,wmm,hmm,fn,bg)=>{const cx=(i%4)*ATLAS_C,cy=Math.floor(i/4)*ATLAS_C;g.fillStyle=bg;g.fillRect(cx,cy,ATLAS_C,ATLAS_C);g.save();g.translate(cx+ATLAS_PAD,cy+ATLAS_PAD);g.scale(k,k);fn(g,wmm,hmm);g.restore();
    cells[i]=[(cx+ATLAS_PAD+0.5)/ATLAS_N,(cy+ATLAS_PAD+0.5)/ATLAS_N,(wmm*k-1)/ATLAS_N,(hmm*k-1)/ATLAS_N];noiseFill(g,cx,cy,ATLAS_C,ATLAS_C,10,i*97+3)};
  cell(0,B.L,B.W,(g,w,h)=>drawCartonFace(g,w,h,'top',11),MAT.kraft);cell(1,B.L,B.H,(g,w,h)=>drawCartonFace(g,w,h,'long',23),MAT.kraft);
  cell(2,B.W,B.H,(g,w,h)=>drawCartonFace(g,w,h,'short',37),MAT.kraft);cell(3,B.L,B.W,(g,w,h)=>drawCartonFace(g,w,h,'bottom',41),MAT.kraft);
  {const cx=0,cy=ATLAS_C,s=ATLAS_C-2*ATLAS_PAD;g.save();g.translate(cx+ATLAS_PAD,cy+ATLAS_PAD);drawWoodPlank(g,s,s,5);g.restore();cells[4]=[(ATLAS_PAD+0.5)/ATLAS_N,(cy+ATLAS_PAD+0.5)/ATLAS_N,(s-1)/ATLAS_N,(s-1)/ATLAS_N];noiseFill(g,cx,cy,ATLAS_C,ATLAS_C,12,51)}
  {const cx=ATLAS_C*2,cy=ATLAS_C,s=ATLAS_C-2*ATLAS_PAD;g.fillStyle=MAT.pad;g.fillRect(cx,cy,ATLAS_C,ATLAS_C);const r=seeded(9);g.globalAlpha=.12;for(let i=0;i<260;i++){g.strokeStyle=r()>.5?'#5d4426':'#efe0c4';g.lineWidth=1;const x=cx+r()*ATLAS_C,y=cy+r()*ATLAS_C,a=r()*6.3,l=4+r()*14;g.beginPath();g.moveTo(x,y);g.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);g.stroke()}g.globalAlpha=1;
    cells[6]=[(cx+ATLAS_PAD+0.5)/ATLAS_N,(cy+ATLAS_PAD+0.5)/ATLAS_N,(s-1)/ATLAS_N,(s-1)/ATLAS_N];noiseFill(g,cx,cy,ATLAS_C,ATLAS_C,8,77)}
  return{cv,cells}}
function makeFloorTex(){const N=512,cv=document.createElement('canvas');cv.width=cv.height=N;const g=cv.getContext('2d'),dark=isDark(),r=seeded(1234),base=dark?'#17273a':'#c9d0d7';g.fillStyle=base;g.fillRect(0,0,N,N);
  for(let i=0;i<26;i++){const x=r()*N,y=r()*N,rr=30+r()*120,a=0.035+r()*0.05,col=r()>.5?(dark?'255,255,255':'255,255,255'):'0,0,0';for(const ox of[-N,0,N])for(const oy of[-N,0,N]){const q=g.createRadialGradient(x+ox,y+oy,0,x+ox,y+oy,rr);q.addColorStop(0,`rgba(${col},${a})`);q.addColorStop(1,`rgba(${col},0)`);g.fillStyle=q;g.fillRect(x+ox-rr,y+oy-rr,2*rr,2*rr)}}
  noiseFill(g,0,0,N,N,dark?10:14,99);g.fillStyle=dark?'rgba(0,0,0,.45)':'rgba(70,80,92,.35)';g.fillRect(0,0,N,2);g.fillRect(0,0,2,N);return cv}
function makeMeshTex(){const N=256,cv=document.createElement('canvas');cv.width=cv.height=N;const g=cv.getContext('2d'),dark=isDark();g.fillStyle=dark?'rgba(140,175,215,.07)':'rgba(40,60,85,.06)';g.fillRect(0,0,N,N);
  g.fillStyle=dark?'rgba(30,38,48,.75)':'rgba(28,34,42,.6)';for(let i=0;i<N;i+=32){g.fillRect(i,0,2,N);g.fillRect(0,i,N,2)}return cv}

/* ---------- WebGL renderer (textures, hemisphere light, highlights, stencil shadows) ---------- */
let GL=null;
function glInit(){if(GL!==null)return GL;const cv=$('#simcv');let gl=null;try{gl=cv.getContext('webgl',{antialias:true,alpha:true,premultipliedAlpha:false,stencil:true,preserveDrawingBuffer:true})||cv.getContext('experimental-webgl')}catch(e){}
  if(!gl){GL=false;return GL}
  const vs='attribute vec3 p;attribute vec3 n;attribute vec4 c;attribute vec2 uv;attribute vec2 m;uniform mat4 mvp;varying vec4 vc;varying vec3 vn;varying vec3 vp;varying vec2 vuv;varying vec2 vm;void main(){gl_Position=mvp*vec4(p,1.0);vc=c;vn=n;vp=p*0.001;vuv=uv;vm=m;}';
  const fs='precision mediump float;varying vec4 vc;varying vec3 vn;varying vec3 vp;varying vec2 vuv;varying vec2 vm;uniform sampler2D tex;uniform vec3 L;uniform vec3 eye;uniform vec3 fogc;uniform vec2 fogr;uniform vec3 sky;uniform vec3 gnd;'+
   'void main(){vec4 base=vc;if(vm.x>0.5){vec4 t=texture2D(tex,vuv);base=vec4(t.rgb*vc.rgb,t.a*vc.a);if(base.a<0.02)discard;}vec3 col;float ln=length(vn);'+
   'if(ln<0.1){col=base.rgb;}else{vec3 N=vn/ln;float d=max(dot(N,L),0.0);vec3 amb=mix(gnd,sky,N.z*0.5+0.5);vec3 V=normalize(eye-vp);vec3 H=normalize(L+V);float sp=pow(max(dot(N,H),0.0),40.0)*vm.y;col=base.rgb*(amb*0.6+vec3(1.0,0.97,0.92)*d*0.6)+vec3(sp);}'+
   'float f=clamp((distance(vp,eye)-fogr.x)/(fogr.y-fogr.x),0.0,1.0);gl_FragColor=vec4(mix(col,fogc,f*0.6),base.a);}';
  const sh=(t,src)=>{const s=gl.createShader(t);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(s));return s};
  try{const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,vs));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,fs));gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw new Error('link');
    const U=k=>gl.getUniformLocation(pr,k);GL={gl,pr,a:['p','n','c','uv','m'].map(k=>gl.getAttribLocation(pr,k)),u:{mvp:U('mvp'),L:U('L'),eye:U('eye'),fogc:U('fogc'),fogr:U('fogr'),sky:U('sky'),gnd:U('gnd'),tex:U('tex')},
      dyn:gl.createBuffer(),stat:null,statSig:'',tex:{},aniso:gl.getExtension('EXT_texture_filter_anisotropic')||gl.getExtension('WEBKIT_EXT_texture_filter_anisotropic')}}
  catch(e){console.error(e);GL=false}return GL}
function glCol(h,a){const c=rgbOf(h);return[c[0]/255,c[1]/255,c[2]/255,a==null?1:a]}
function pushV(A,p,n,c,uv,m){A.push(p[0],p[1],p[2],n[0],n[1],n[2],c[0],c[1],c[2],c[3],uv[0],uv[1],m[0],m[1])}
const UV0=[0,0],N0=[0,0,0];
function boxUV(fi,vi){const bx=(vi>>2)&1,by=(vi>>1)&1,bz=vi&1;switch(fi){case 0:return[1-by,1-bz];case 1:return[by,1-bz];case 2:return[bx,1-bz];case 3:return[1-bx,1-bz];case 4:return[bx,by];default:return[bx,1-by]}}
function atlasUV(ci,u,v){const c=ATL.cells[ci];return[c[0]+u*c[2],c[1]+v*c[3]]}
function faceUV(p,fi,vi){let[u,v]=boxUV(fi,vi);const h=p.he;
  if(p.tx==='case')return atlasUV(fi<2?2:fi<4?1:fi===4?3:0,u,v);
  const ud=fi<2?h[1]:h[0],vd=fi<4?h[2]:h[1];
  if(p.tx==='wood'){if(ud<vd)[u,v]=[v,u];return atlasUV(4,u,v)}
  if(p.tx==='pad')return atlasUV(6,u*Math.min(1,ud/600),v*Math.min(1,vd/600));
  if(p.tx==='mesh')return[u*ud*2/400,v*vd*2/400];return[u,v]}
function pushPolyGL(T,Ln,p){const c=glCol(p.col,p.a),sp=p.spec==null?0.1:p.spec,isBox=p.f===BOXF&&p.he&&p.tx;
  p.f.forEach((f,fi)=>{const v0=p.v[f[0]],n0=vN(vC(vS(p.v[f[1]],v0),vS(p.v[f[2]],v0)));let fc=[0,0,0];f.forEach(i=>{fc=vA(fc,vK(p.v[i],1/f.length))});const n=vD(n0,vS(fc,p.c))<0?vK(n0,-1):n0;
    const uvs=isBox?f.map(vi=>faceUV(p,fi,vi)):null,m=[isBox?1:0,sp];
    for(let i=1;i<f.length-1;i++){pushV(T,v0,n,c,uvs?uvs[0]:UV0,m);pushV(T,p.v[f[i]],n,c,uvs?uvs[i]:UV0,m);pushV(T,p.v[f[i+1]],n,c,uvs?uvs[i+1]:UV0,m)}
    if(Ln&&p.edge){const ec=p.tx==='case'?[0.3,0.2,0.08,0.35]:[0.05,0.09,0.14,0.22];for(let i=0;i<f.length;i++){pushV(Ln,p.v[f[i]],N0,ec,UV0,[0,0]);pushV(Ln,p.v[f[(i+1)%f.length]],N0,ec,UV0,[0,0])}}});
  if(p.tape&&!p.tx){const t=p.tape,tc=glCol(TC.tape),q=[vA(vA(t.c,vK(t.ax,-t.hx)),vK(t.ay,-t.tw)),vA(vA(t.c,vK(t.ax,t.hx)),vK(t.ay,-t.tw)),vA(vA(t.c,vK(t.ax,t.hx)),vK(t.ay,t.tw)),vA(vA(t.c,vK(t.ax,-t.hx)),vK(t.ay,t.tw))];[0,1,2,0,2,3].forEach(i=>pushV(T,q[i],[0,0,1],tc,UV0,[0,0.1]))}}
function pushShadow(S,p,fz,col){if(!p.sh)return;const pts=p.v.map(v=>{const dz=(v[2]-fz)/SUN[2];return[v[0]-SUN[0]*dz,v[1]-SUN[1]*dz]}),h=hull(pts);if(h.length<3)return;
  for(let i=1;i<h.length-1;i++){pushV(S,[h[0][0],h[0][1],fz+2],N0,col,UV0,[0,0]);pushV(S,[h[i][0],h[i][1],fz+2],N0,col,UV0,[0,0]);pushV(S,[h[i+1][0],h[i+1][1],fz+2],N0,col,UV0,[0,0])}}
function glStatic(){const b=SIM.bounds,fz=b.fz,dark=isDark(),E=14000,F=[],Mk=[],T=[],Ln=[],Me=[],Sh=[],wc=[1,1,1,1];
  const q=[[b.x0-E,b.y0-E,fz],[b.x1+E,b.y0-E,fz],[b.x1+E,b.y1+E,fz],[b.x0-E,b.y1+E,fz]];[0,1,2,0,2,3].forEach(i=>pushV(F,q[i],[0,0,1],wc,[q[i][0]/4000,q[i][1]/4000],[1,0.05]));
  SIM.stat.flat.forEach(f=>{const c=glCol(f.col);[0,1,2,0,2,3].forEach(i=>pushV(Mk,[f.pts[i][0],f.pts[i][1],fz+1],[0,0,1],c,UV0,[0,0.05]))});
  const sc=[0,0,0,dark?0.42:0.26];SIM.stat.polys.forEach(p=>{if(p.tx==='mesh')pushPolyGL(Me,null,p);else{pushPolyGL(T,Ln,p);pushShadow(Sh,p,fz,sc)}});
  return{F,Mk,T,Ln,Me,Sh,sc}}
function glBuf(gl,arr){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(arr),gl.STATIC_DRAW);return{b,n:arr.length/14}}
function glTex(G,src,repeat){const gl=G.gl,t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,src);gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);const w=repeat?gl.REPEAT:gl.CLAMP_TO_EDGE;gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,w);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,w);
  if(G.aniso)gl.texParameterf(gl.TEXTURE_2D,G.aniso.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(G.aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));return t}
function glDraw(G,buf,mode){const gl=G.gl;if(!buf.n)return;gl.bindBuffer(gl.ARRAY_BUFFER,buf.b);const[ap,an,ac,au,am]=G.a;gl.vertexAttribPointer(ap,3,gl.FLOAT,false,56,0);gl.vertexAttribPointer(an,3,gl.FLOAT,false,56,12);gl.vertexAttribPointer(ac,4,gl.FLOAT,false,56,24);gl.vertexAttribPointer(au,2,gl.FLOAT,false,56,40);gl.vertexAttribPointer(am,2,gl.FLOAT,false,56,48);gl.drawArrays(mode,0,buf.n)}
function glDyn(G,arr){const gl=G.gl;gl.bindBuffer(gl.ARRAY_BUFFER,G.dyn);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(arr),gl.DYNAMIC_DRAW);return{b:G.dyn,n:arr.length/14}}
function persp(fy,asp,n,f){const t=1/Math.tan(fy/2);return[t/asp,0,0,0,0,t,0,0,0,0,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0]}
function viewM(B){const r=B.r,u=B.u,f=B.f,e=B.pos;return[r[0],u[0],-f[0],0,r[1],u[1],-f[1],0,r[2],u[2],-f[2],0,-vD(r,e),-vD(u,e),vD(f,e),1]}
function mul4(a,b){const o=new Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+j]*b[i*4+k];o[i*4+j]=s}return o}
function glRender(){const G=GL,gl=G.gl,cv=$('#simcv'),dpr=Math.min(2,window.devicePixelRatio||1),w=cv.clientWidth,h=cv.clientHeight;if(!w||!h||!SIM.data)return;
  if(cv.width!==Math.round(w*dpr)||cv.height!==Math.round(h*dpr)){cv.width=Math.round(w*dpr);cv.height=Math.round(h*dpr)}gl.viewport(0,0,cv.width,cv.height);
  if(G.statSig!==SIM.sig){if(G.stat)['F','Mk','T','Ln','Me','Sh'].forEach(k=>gl.deleteBuffer(G.stat[k].b));Object.values(G.tex).forEach(t=>gl.deleteTexture(t));
    ATL=makeAtlas();G.tex={atlas:glTex(G,ATL.cv,false),floor:glTex(G,makeFloorTex(),true),mesh:glTex(G,makeMeshTex(),true)};
    const s=glStatic();G.stat={};['F','Mk','T','Ln','Me','Sh'].forEach(k=>G.stat[k]=glBuf(gl,s[k]));G.sc=s.sc;G.statSig=SIM.sig}
  const B=camBasis(w,h),far=Math.max(90000,SIM.cam.r*8),M=mul4(persp(38*D2R,w/h,Math.max(40,SIM.cam.r*0.01),far),viewM(B)),bg=glCol(TC.canvas),dark=isDark(),U=G.u;
  gl.clearColor(0,0,0,0);gl.clearStencil(0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT|gl.STENCIL_BUFFER_BIT);gl.useProgram(G.pr);G.a.forEach(a=>{if(a>=0)gl.enableVertexAttribArray(a)});
  gl.uniformMatrix4fv(U.mvp,false,new Float32Array(M));gl.uniform3fv(U.L,LIGHT);gl.uniform3fv(U.eye,vK(B.pos,0.001));gl.uniform3fv(U.fogc,bg.slice(0,3));gl.uniform2fv(U.fogr,[SIM.bounds.size*1.6/1000,SIM.bounds.size*5/1000]);
  gl.uniform3fv(U.sky,dark?[0.62,0.68,0.8]:[0.9,0.94,1.0]);gl.uniform3fv(U.gnd,dark?[0.3,0.29,0.3]:[0.56,0.52,0.48]);gl.uniform1i(U.tex,0);gl.activeTexture(gl.TEXTURE0);
  gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.disable(gl.CULL_FACE);gl.disable(gl.BLEND);gl.depthMask(true);
  const dynP=simDynamic(SIM.t),T=[],Ln=[],Sh=[];dynP.forEach(p=>{pushPolyGL(T,Ln,p);pushShadow(Sh,p,SIM.bounds.fz,G.sc)});
  gl.bindTexture(gl.TEXTURE_2D,G.tex.floor);glDraw(G,G.stat.F,gl.TRIANGLES);glDraw(G,G.stat.Mk,gl.TRIANGLES);
  gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);gl.enable(gl.STENCIL_TEST);gl.stencilFunc(gl.EQUAL,0,0xff);gl.stencilOp(gl.KEEP,gl.KEEP,gl.INCR);
  glDraw(G,G.stat.Sh,gl.TRIANGLES);glDraw(G,glDyn(G,Sh),gl.TRIANGLES);gl.disable(gl.STENCIL_TEST);gl.disable(gl.BLEND);gl.depthMask(true);
  gl.bindTexture(gl.TEXTURE_2D,G.tex.atlas);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);glDraw(G,G.stat.T,gl.TRIANGLES);glDraw(G,glDyn(G,T),gl.TRIANGLES);gl.disable(gl.POLYGON_OFFSET_FILL);
  gl.enable(gl.BLEND);gl.depthMask(false);glDraw(G,G.stat.Ln,gl.LINES);glDraw(G,glDyn(G,Ln),gl.LINES);gl.bindTexture(gl.TEXTURE_2D,G.tex.mesh);glDraw(G,G.stat.Me,gl.TRIANGLES);gl.depthMask(true);gl.disable(gl.BLEND)}

function segAt(t){const S=SIM.data.segs;let lo=0,hi=S.length-1;while(lo<hi){const m=(lo+hi)>>1;if(S[m].t1<t)lo=m+1;else hi=m}return S[lo]}
function poseAt(t){const D=SIM.data;if(!D.segs.length)return{...D.home,text:'Idle'};const s=segAt(Math.min(t,D.T)),u=s.t1>s.t0?Math.min(1,Math.max(0,(t-s.t0)/(s.t1-s.t0))):1,e=u*u*(3-2*u),f=s.from,o=s.to;
  return{x:f.x+(o.x-f.x)*e,y:f.y+(o.y-f.y)*e,z:f.z+(o.z-f.z)*e,a:f.a+normDeg(o.a-f.a)*e,text:t>=D.T-1e-6?'Pallet complete':s.text}}
function camPreset(k){const b=SIM.bounds;if(!b||!SIM.data)return;const C=SIM.cam,PL=P.pallet,G=SIM.data.G,ang=Math.atan2(G.by-PL.W/2,G.bx-PL.L/2);C.tx=b.cx;C.ty=b.cy;C.tz=-PL.H+650;
  if(k==='infeed'){const cv=SIM.data.conv,t=0.78,px=cv.x0+(cv.x1-cv.x0)*t,py=cv.y0+(cv.y1-cv.y0)*t,pp=[-cv.u.y,cv.u.x],sg=((px-G.bx)*pp[0]+(py-G.by)*pp[1])>=0?1:-1;C.tx=px;C.ty=py;C.tz=cv.z+P.box.H*0.6;C.r=Math.max(1700,P.box.L*4.5);C.phi=0.95;C.theta=Math.atan2(pp[1]*sg,pp[0]*sg)+0.45;return}
  if(k==='top'){C.phi=0.06;C.theta=ang;C.r=b.size*1.3}else if(k==='side'){C.phi=1.25;C.theta=ang+Math.PI/2;C.r=b.size*1.15}else{C.phi=0.92;C.theta=ang+Math.PI-0.65;C.r=b.size*1.08}}
function setupSimOrbit(){const cv=$('#simcv');let d=null;cv.addEventListener('contextmenu',e=>e.preventDefault());
  cv.addEventListener('pointerdown',e=>{cv.setPointerCapture(e.pointerId);const C=SIM.cam;d={x:e.clientX,y:e.clientY,th:C.theta,ph:C.phi,pan:e.shiftKey||e.button===2,tx:C.tx,ty:C.ty,tz:C.tz};cv.style.cursor='grabbing'});
  cv.addEventListener('pointermove',e=>{if(!d)return;const dx=e.clientX-d.x,dy=e.clientY-d.y,C=SIM.cam;if(d.pan){const Bc=camBasis(cv.clientWidth||1,cv.clientHeight||1),k=C.r/900;C.tx=d.tx-Bc.r[0]*dx*k+Bc.u[0]*dy*k;C.ty=d.ty-Bc.r[1]*dx*k+Bc.u[1]*dy*k;C.tz=d.tz+Bc.u[2]*dy*k}else{C.theta=d.th-dx*0.006;C.phi=Math.min(1.48,Math.max(0.05,d.ph-dy*0.005))}if(!SIM.playing)drawSimFrame()});
  const up=()=>{d=null;cv.style.cursor='grab'};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
  cv.addEventListener('wheel',e=>{e.preventDefault();SIM.cam.r=Math.min(60000,Math.max(1200,SIM.cam.r*Math.exp(e.deltaY*0.0012)));if(!SIM.playing)drawSimFrame()},{passive:false})}
function updateSimHud(){const D=SIM.data,t=SIM.t;$('#simHud').innerHTML=`<b style="color:var(--ink);font-size:13px">${tm(t)}</b> / ${tm(D.T)} · ${SIM.speed}×<br>LAYER ${Math.max(1,SIM.layerNow)} / ${UI.A.sp.rows.length} · CASES ${SIM.placed} / ${D.cases.length}<br><span style="color:var(--accent)">${esc((SIM.pose&&SIM.pose.text)||'').toUpperCase()}</span>${SIM.k&&!SIM.k.ok?'<br><span style="color:var(--bad)">OUT OF REACH HERE</span>':''}${SIM.fell?`<br><span style="color:var(--bad)">${SIM.fell} CASE${SIM.fell>1?'S':''} FELL</span>`:''}`;
  const r=$('#simRange');r.max=D.T.toFixed(2);if(document.activeElement!==r)r.value=t;$('#simTime').textContent=tm(t)+' / '+tm(D.T);const lb=SIM.playing?'Pause':'Play';$('#simPlay').textContent=lb;const b2=$('#simPlay2');if(b2&&b2.textContent!==lb)b2.textContent=lb}
function drawSimFrame(){if(!SIM.data)return;try{if(glInit())glRender();else simRender();updateSimHud()}catch(e){SIM.playing=false;simMsg('The simulation stopped with an error: '+e.message);console.error(e)}}
function startLoop(){if(SIM.raf)return;SIM.last=performance.now();const step=now=>{SIM.raf=0;if(UI.view!=='sim'||!SIM.data)return;const dt=Math.min(0.1,(now-SIM.last)/1000);SIM.last=now;
  if(SIM.playing){SIM.t+=dt*SIM.speed;if(SIM.t>=SIM.data.T){SIM.t=SIM.data.T;SIM.playing=false}}drawSimFrame();SIM.raf=requestAnimationFrame(step)};SIM.raf=requestAnimationFrame(step)}
function showSim(){if(UI.view!=='sim'){UI.view='sim';renderViewBar();renderViews()}}
function simToggle(){if(SIM.data&&SIM.t>=SIM.data.T-0.01)SIM.t=0;SIM.playing=!SIM.playing;showSim();const b=$('#simPlay2');if(b)b.textContent=SIM.playing?'Pause':'Play'}
function simRestart(){SIM.t=0;SIM.playing=true;showSim()}

