// Carte 3D : relief, nuages en volume et vent. Prévision par altitude corrigée par les webcams (volume.json + ciel3d.json).
import * as T from './three.js';
T.ColorManagement.enabled=false;
const LX=18.8,LY=23.38,EX=1.7,NX=160,NY=200,U=LX/2,W=LY/2; // km ; hauteurs exagérées 1,7 fois
const alt=m=>(m-1200)/1000*EX;
export async function carte3d(boite,{D,V,Z,IT,etat,choisir,X,Y,C,ok,etiquettes,place,om}){
const B=await fetch('relief3d.bin').then(r=>{if(!r.ok)throw 0;return r.arrayBuffer()}),H=new Uint16Array(B);
const im=await new Promise((o,n)=>{const i=new Image;i.onload=()=>o(i);i.onerror=n;i.src='relief.jpg'});
const R=new T.WebGLRenderer({antialias:true,powerPreference:'low-power'});R.outputColorSpace=T.LinearSRGBColorSpace;R.setPixelRatio(Math.min(devicePixelRatio||1,1.6));R.setClearColor(0xcfe1f8);
const cv=R.domElement,ov=document.createElement('canvas');cv.className='gl';ov.className='gl';cv.setAttribute('aria-hidden','true');ov.setAttribute('role','img');ov.setAttribute('aria-label','Carte en relief des nuages et du vent. Les zones sont aussi dans le classement.');boite.append(cv,ov);
const S=new T.Scene,K=new T.PerspectiveCamera(38,1,.1,200);
const h=(x,z)=>{const a=Math.max(0,Math.min(NX-1.001,(x+U)/LX*(NX-1))),b=Math.max(0,Math.min(NY-1.001,(z+W)/LY*(NY-1))),i=a|0,j=b|0,u=a-i,v=b-j,q=j*NX+i;return(H[q]*(1-u)+H[q+1]*u)*(1-v)+(H[q+NX]*(1-u)+H[q+NX+1]*u)*v};
// relief avec les pistes peintes dessus
const fond=document.createElement('canvas');fond.width=1500;fond.height=1869;const f=fond.getContext('2d'),tf=new T.CanvasTexture(fond);tf.anisotropy=4;
function pistes(){f.drawImage(im,0,0,1500,1869);f.globalCompositeOperation='multiply';f.fillStyle='#d3e2f8';f.fillRect(0,0,1500,1869);f.globalCompositeOperation='source-over';f.fillStyle='#ffffff60';f.fillRect(0,0,1500,1869);f.lineJoin=f.lineCap='round';for(const r of IT){if(!r.g)continue;f.globalAlpha=!etat().col(r)?.12:ok(r)?1:.3;f.strokeStyle=C[r.c];f.lineWidth=etat().col(r)&&(etat().open===r.zi||etat().mini===r.zi)?13:4.5;for(const g of r.g){f.beginPath();g.forEach((p,i)=>f[i?'lineTo':'moveTo'](X(p[0])*1.5,Y(p[1])*1.5));f.stroke()}}f.globalAlpha=1;tf.needsUpdate=true}
const G=new T.PlaneGeometry(LX,LY,NX-1,NY-1);G.rotateX(-Math.PI/2);{const p=G.attributes.position;for(let i=0;i<p.count;i++)p.setY(i,alt(H[i]))}
const mt=new T.MeshBasicMaterial({map:tf}),so={t:{value:0},f:{value:0},c:{value:1},n:{value:0}};
// ombre du relief : une image toutes les 10 min, fondues entre elles pour que l'ombre glisse sur les pentes
if(om){const d=new Uint8Array(om.v.length);for(let i=0;i<d.length;i++)d[i]=om.v[i]*255;const x=new T.Data3DTexture(d,om.nx,om.ny,om.nt);x.format=T.RedFormat;x.type=T.UnsignedByteType;x.minFilter=x.magFilter=T.LinearFilter;x.unpackAlignment=1;x.needsUpdate=true;
// ombre des nuages, une image par heure ; sans elle, la même lumière partout
const nn=om.nu||{v:new Uint8Array([255]),nx:1,ny:1,nt:1},y=new T.Data3DTexture(nn.v,nn.nx,nn.ny,nn.nt);y.format=T.RedFormat;y.type=T.UnsignedByteType;y.minFilter=y.magFilter=T.LinearFilter;y.unpackAlignment=1;y.needsUpdate=true;
mt.onBeforeCompile=s=>{Object.assign(s.uniforms,{nua:{value:y},omN:so.n,om:{value:x},omT:so.t,omF:so.f,omC:so.c});s.fragmentShader='uniform highp sampler3D om,nua;uniform float omT,omF,omC,omN;\n'+s.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
{vec2 n=vec2(${om.nx}.,${om.ny}.),q=(vec2(vMapUv.x,1.-vMapUv.y)*(n-1.)+.5)/n;float e=omC;${om.nu?`{vec2 m=vec2(${om.nu.nx}.,${om.nu.ny}.);e=texture(nua,vec3((vec2(vMapUv.x,1.-vMapUv.y)*(m-1.)+.5)/m,(omN+.5)/${om.nu.nt}.)).r;}`:''}float l=smoothstep(.25,.75,texture(om,vec3(q,(omT+.5)/${om.nt}.)).r);
diffuseColor.rgb*=mix(vec3(1.),mix(mix(vec3(.55,.62,.74),vec3(.47,.62,.92),e),mix(vec3(.6,.63,.68),vec3(1.24,1.21,1.1),e),l),omF);}`)}}
S.add(new T.Mesh(G,mt));
// socle, pour que le bord du terrain ne flotte pas
{const b=[],s=(i,j,k,l)=>{const p=(a,c)=>[(a/(NX-1)-.5)*LX,alt(H[c*NX+a]),(c/(NY-1)-.5)*LY],q=p(i,j),r=p(k,l),y=-1.6;b.push(...q,q[0],y,q[2],...r,...r,q[0],y,q[2],r[0],y,r[2])};
for(let i=0;i<NX-1;i++){s(i,0,i+1,0);s(i,NY-1,i+1,NY-1)}for(let j=0;j<NY-1;j++){s(0,j,0,j+1);s(NX-1,j,NX-1,j+1)}
const g=new T.BufferGeometry;g.setAttribute('position',new T.Float32BufferAttribute(b,3));S.add(new T.Mesh(g,new T.MeshBasicMaterial({color:0x1d3d73,side:T.DoubleSide})))}
// nuages : on avance le long de chaque rayon dans le volume, en s'arrêtant au relief
const nx=V.nx,ny=V.ny,nz=V.z.length,z0=V.z[0],z1=V.z[nz-1],dv=new Uint8Array(nx*ny*nz),t3=new T.Data3DTexture(dv,nx,ny,nz);t3.format=T.RedFormat;t3.type=T.UnsignedByteType;t3.minFilter=t3.magFilter=T.LinearFilter;t3.unpackAlignment=1;
const hf=new Uint16Array(NX*NY);for(let i=0;i<hf.length;i++)hf[i]=T.DataUtils.toHalfFloat(alt(H[i]));const th=new T.DataTexture(hf,NX,NY,T.RedFormat,T.HalfFloatType);th.minFilter=th.magFilter=T.LinearFilter;th.needsUpdate=true;
const y0=alt(z0-300),y1=alt(z1),nu=new T.Mesh(new T.BoxGeometry(LX,y1-y0,LY),new T.ShaderMaterial({glslVersion:T.GLSL3,side:T.BackSide,transparent:true,depthTest:false,depthWrite:false,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,
uniforms:{n:{value:t3},r:{value:th},a:{value:new T.Vector3(-U,y0,-W)},b:{value:new T.Vector3(U,y1,W)},g:{value:new T.Vector2(alt(z0),y1)},d:{value:0}},
vertexShader:'out vec3 p;void main(){vec4 w=modelMatrix*vec4(position,1.);p=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}',
fragmentShader:`precision highp float;precision highp sampler3D;in vec3 p;out vec4 o;uniform sampler3D n;uniform sampler2D r;uniform vec3 a,b;uniform vec2 g;uniform float d;
float q(vec3 v){v=fract(v*.1031);v+=dot(v,v.zyx+31.32);return fract((v.x+v.y)*v.z);}
float s(vec3 v){vec3 i=floor(v),f=fract(v);f=f*f*(3.-2.*f);return mix(mix(mix(q(i),q(i+vec3(1,0,0)),f.x),mix(q(i+vec3(0,1,0)),q(i+vec3(1,1,0)),f.x),f.y),mix(mix(q(i+vec3(0,0,1)),q(i+vec3(1,0,1)),f.x),mix(q(i+vec3(0,1,1)),q(i+vec3(1,1,1)),f.x),f.y),f.z);}
float N(vec3 v){vec3 u=(v-a)/(b-a);return texture(n,vec3(u.x,1.-u.z,clamp((v.y-g.x)/(g.y-g.x),0.,1.))).r;}
void main(){vec3 c=cameraPosition,v=normalize(p-c),t1=(a-c)/v,t2=(b-c)/v,lo=min(t1,t2),hi=max(t1,t2);float e=max(max(lo.x,max(lo.y,lo.z)),0.),x=min(hi.x,min(hi.y,hi.z)),k=(x-e)/56.;if(k<=0.)discard;
float t=e+k*q(vec3(gl_FragCoord.xy,1.)),A=0.;vec3 L=vec3(0);
for(int i=0;i<56;i++){vec3 w=c+v*t;if(w.y<texture(r,vec2((w.x-a.x)/(b.x-a.x),(w.z-a.z)/(b.z-a.z))).r)break;
float m=N(w);if(m>.08){float z=s(w*1.1+vec3(d,0,0))*.6+s(w*2.7+vec3(d*1.6,3.,0))*.4;m=smoothstep(.34,.62,m+(z-.5)*.8);
if(m>.01){float j=1.-exp(-m*k*6.),l=(1.-smoothstep(.15,.9,N(w+vec3(0,.3,0))))*.55+clamp((z-.3)*1.3,0.,.45);L+=(1.-A)*j*mix(vec3(.66,.73,.84),vec3(1.),l);A+=(1.-A)*j;if(A>.97)break;}}t+=k;}
o=vec4(L,A)*.93;}`}));nu.renderOrder=2;S.add(nu);
// vent : filets qui suivent le vent à leur altitude
const NP=420,P=[],pg=new T.BufferGeometry,pa=new Float32Array(NP*6);pg.setAttribute('position',new T.BufferAttribute(pa,3));const ve=new T.LineSegments(pg,new T.LineBasicMaterial({color:0x04184a,transparent:true,opacity:.5}));ve.frustumCulled=false;ve.renderOrder=3;S.add(ve);
let UV;const vent=(x,z,m)=>{const a=(x+U)/LX*(nx-1),b=(W-z)/LY*(ny-1),c=Math.max(0,Math.min(nz-1,Math.round((m-z0)/(V.z[1]-z0)))),i=Math.max(0,Math.min(nx-1,Math.round(a))),j=Math.max(0,Math.min(ny-1,Math.round(b)));return[UV[0][c][j][i],UV[1][c][j][i]]};
const naitre=p=>{p.x=(Math.random()-.5)*LX;p.z=(Math.random()-.5)*LY;p.h=60+Math.random()*350;p.v=1+Math.random()*4};for(let i=0;i<NP;i++){const p={};naitre(p);P.push(p)}
function souffle(dt){for(let i=0;i<NP;i++){const p=P[i],m=h(p.x,p.z)+p.h,[u,v]=vent(p.x,p.z,m);p.v-=dt;p.x+=u*dt*.045;p.z-=v*dt*.045;if(p.v<0||Math.abs(p.x)>U||Math.abs(p.z)>W)naitre(p);const y=alt(m),l=.03;pa.set([p.x,y,p.z,p.x-u*l,alt(h(p.x-u*l,p.z+v*l)+p.h),p.z+v*l],i*6)}pg.attributes.position.needsUpdate=true}
// vue
let az=.35,el=.62,di=33,montre={n:true,v:true,o:true},sale=true;const visee=new T.Vector3(1.6,.4,1);if(place){({az,el,di,montre}=place);visee.copy(place.visee)}
const som=IT.filter(o=>o.zone).map(o=>{const x=(o.lon-6.46)/.24*LX-U,z=Y(o.lat)/1246*LY-W;return{o,p:new T.Vector3(x,alt(h(x,z))+.12,z)}});let pt=[];
function dessus(){const w=boite.clientWidth,c=ov.getContext('2d'),r=ov.width/w,{h:hh}=etat(),q=new T.Vector3;c.setTransform(r,0,0,r,0,0);c.clearRect(0,0,w,boite.clientHeight);astre();
pt=som.filter(s=>s.o.nt>0).map(s=>{q.copy(s.p).project(K);return{o:s.o,x:(q.x+1)/2*w,y:(1-q.y)/2*boite.clientHeight,e:etat().teinte(hh,s.o.i),w:etat().coupee(hh,s.o.i),n:etat().note(hh,s.o.i)}}).sort((a,b)=>b.n-a.n);const pris=[];c.font='600 14px Barlow,system-ui,sans-serif';c.lineWidth=2;
for(const p of[...pt].reverse()){const ra=p.o.i===etat().mini?11:7.5;if(p.w){c.beginPath();c.arc(p.x,p.y,ra,0,Math.PI,p.w!=='haut');c.fillStyle=etat().sombre;c.fill();c.beginPath();c.arc(p.x,p.y,ra,0,Math.PI,p.w==='haut')}else{c.beginPath();c.arc(p.x,p.y,ra,0,7)}c.fillStyle=p.e;c.fill();c.beginPath();c.arc(p.x,p.y,ra,0,7);c.strokeStyle='#0a1f44';c.stroke();if(!ok(p.o)){c.beginPath();c.moveTo(p.x-6,p.y-6);c.lineTo(p.x+6,p.y+6);c.moveTo(p.x+6,p.y-6);c.lineTo(p.x-6,p.y+6);c.strokeStyle='#c4122b';c.lineWidth=3.5;c.stroke();c.lineWidth=2}}
const moi=etat().moi;if(moi){const x=(moi.lon-6.46)/.24*LX-U,z=Y(moi.lat)/1246*LY-W;if(Math.abs(x)<U&&Math.abs(z)<W){q.set(x,alt(h(x,z))+.08,z).project(K);c.beginPath();c.arc((q.x+1)/2*w,(1-q.y)/2*boite.clientHeight,7.5,0,7);c.fillStyle='#0b6bff';c.fill();c.lineWidth=3;c.strokeStyle='#fff';c.stroke();c.lineWidth=2}}
const g=boite.clientHeight,b=etat().mini==null?0:170;etiquettes(pt.filter(p=>ok(p.o)||p.o.i===etat().mini).map(p=>({p,x:p.x,y:p.y,l:c.measureText(p.o.nc).width+4})),{r:9,h:18,max:12,cadre:[2,60,w-2,g-4-b],pris:[...pt.map(p=>[p.x-8,p.y-8,16,16]),[w-60,0,60,etat().haut],[4,g-60,54,60],...zs?[zs]:[]]},(e,k)=>{e.p.b=k;c.lineWidth=4;c.strokeStyle='#fff';c.lineJoin='round';c.strokeText(e.p.o.nc,k[0]+2,k[1]+14);c.fillStyle='#0a1f44';c.fillText(e.p.o.nc,k[0]+2,k[1]+14)})}
// soleil : sa vraie direction, sur un dôme autour du domaine (hauteurs exagérées comme le relief), avec sa course de la journée
let mn=etat().min,mv=mn;const RD=9.5,lieuSoleil=m=>{const[e,a]=om.soleil(m),t=Math.atan(Math.tan(e*Math.PI/180)*EX),r=a*Math.PI/180;return new T.Vector3(RD*Math.sin(r)*Math.cos(t),alt(2000)+RD*Math.sin(t),-RD*Math.cos(r)*Math.cos(t))};
const ecran=(p,w,g)=>{const q=p.clone().applyMatrix4(K.matrixWorldInverse),d=q.z>-1;if(d)return{x:w/2+q.x*1e4,y:g/2-q.y*1e4,d};q.applyMatrix4(K.projectionMatrix);return{x:(q.x+1)/2*w,y:(1-q.y)/2*g,d}};
function astre(){zs=null;if(!om||!montre.o)return;const c=ov.getContext('2d'),w=boite.clientWidth,g=boite.clientHeight,bas=etat().mini==null?0:170;
const A=[];for(let m=om.m0;m<=om.m0+(om.nt-1)*om.pas;m+=10)if(om.soleil(m)[0]>0)A.push([m,ecran(lieuSoleil(m),w,g)]);c.save();c.lineCap='round';
for(const[l,k]of[[4,'#0a1f4440'],[2,'#ffd21f']]){c.lineWidth=l;c.strokeStyle=k;c.beginPath();let v=false;for(const[,p]of A){if(p.d){v=false;continue}c[v?'lineTo':'moveTo'](p.x,p.y);v=true}c.stroke()}
for(const[m,p]of A)if(m%60===0&&!p.d){c.beginPath();c.arc(p.x,p.y,3.5,0,7);c.fillStyle='#ffd21f';c.fill();c.lineWidth=1.5;c.strokeStyle='#0a1f44';c.stroke()}
if(om.soleil(mv)[0]>0){const p=ecran(lieuSoleil(mv),w,g),x0=26,x1=w-26,y0=112,y1=g-26-bas,cx=w/2,cy=(y0+y1)/2,dx=p.x-cx,dy=p.y-cy,k=Math.min(1,(dx>0?x1-cx:cx-x0)/Math.abs(dx||1e-9),(dy>0?y1-cy:cy-y0)/Math.abs(dy||1e-9)),x=cx+dx*k,y=cy+dy*k,an=Math.atan2(dy,dx);
c.translate(x,y);for(const[l,q]of[[6,'#0a1f44'],[3,'#ffd21f']]){c.lineWidth=l;c.strokeStyle=q;c.beginPath();for(let i=0;i<8;i++){const a=i*Math.PI/4;c.moveTo(15*Math.cos(a),15*Math.sin(a));c.lineTo(20*Math.cos(a),20*Math.sin(a))}c.stroke()}
c.beginPath();c.arc(0,0,11,0,7);c.fillStyle='#ffd21f';c.fill();c.lineWidth=2;c.strokeStyle='#0a1f44';c.stroke();
if(k<1){c.rotate(an);c.beginPath();c.moveTo(6,0);c.lineTo(-3,-5);c.lineTo(-3,5);c.fillStyle='#0a1f44';c.fill()}zs=[x-22,y-22,44,44]}c.restore()}
let zs=null;
function boussole(){const c=ov.getContext('2d'),x=30,y=boite.clientHeight-34;c.save();c.translate(x,y);c.beginPath();c.arc(0,0,18,0,7);c.fillStyle='#ffffffd9';c.fill();c.lineWidth=1.5;c.strokeStyle='#0a1f44';c.stroke();c.rotate(az);c.beginPath();c.moveTo(0,-15);c.lineTo(5,-3);c.lineTo(-5,-3);c.fillStyle='#c4122b';c.fill();c.fillStyle='#0a1f44';c.font='700 12px Barlow,system-ui,sans-serif';c.textAlign='center';c.fillText('N',0,10);c.restore()}
function taille(){const w=boite.clientWidth,g=boite.clientHeight,r=Math.min(devicePixelRatio||1,2);if(!w)return;R.setSize(w,g,false);ov.width=w*r;ov.height=g*r;K.aspect=w/g;K.updateProjectionMatrix();sale=true}
function rendre(){K.position.set(visee.x+di*Math.sin(az)*Math.cos(el),visee.y+di*Math.sin(el),visee.z+di*Math.cos(az)*Math.cos(el));K.lookAt(visee);K.updateMatrixWorld();nu.visible=montre.n;ve.visible=montre.v;if(om){so.t.value=(mv-om.m0)/om.pas;so.f.value=montre.o?1:0;so.c.value=etat().clair;const i=etat().h,d=om.debut;so.n.value=Math.max(0,Math.min(d.length-1,i+Math.max(-i%8,(mv-d[i])/60)))}R.render(S,K);dessus();boussole()}
const calme=matchMedia('(prefers-reduced-motion:reduce)').matches;let vu=true,actif=true,av=0,id=0;
function boucle(t){id=requestAnimationFrame(boucle);if(!vu||!actif||document.hidden||t-av<32)return;const dt=Math.min(.1,(t-av)/1000);av=t;if(mv!==mn){const e=mn-mv,p=Math.max(40,Math.abs(e)*1.8)*dt;mv=calme||Math.abs(e)<=p?mn:mv+Math.sign(e)*p;sale=true}if(!calme&&montre.v){souffle(dt);nu.material.uniforms.d.value+=dt*.02;sale=true}if(sale){sale=false;rendre()}}
new IntersectionObserver(e=>{vu=e[0].isIntersecting}).observe(boite);new ResizeObserver(taille).observe(boite);
// gestes : un doigt tourne et incline ; deux doigts zooment vers l'endroit pincé, tournent, et inclinent quand ils glissent ensemble
const D2=new Map;let ec=null,bg=0;const ry=new T.Raycaster,sol=new T.Plane(new T.Vector3(0,1,0),-.4),cible=new T.Vector3;
const zoom=(f,x,y)=>{const n=Math.max(9,Math.min(50,di*f)),k=1-n/di;di=n;if(x!=null){const b=ov.getBoundingClientRect();ry.setFromCamera(new T.Vector2((x-b.left)/b.width*2-1,1-(y-b.top)/b.height*2),K);if(ry.ray.intersectPlane(sol,cible)&&cible.distanceTo(visee)<30){visee.x=Math.max(-U,Math.min(U,visee.x+(cible.x-visee.x)*k));visee.z=Math.max(-W,Math.min(W,visee.z+(cible.z-visee.z)*k))}}sale=true},pencher=d=>{el=Math.max(.12,Math.min(1.45,el+d*.006))};
ov.addEventListener('pointerdown',e=>{D2.set(e.pointerId,[e.clientX,e.clientY]);ov.setPointerCapture(e.pointerId);if(D2.size===1)bg=0;else bg=99;ec=null});
ov.addEventListener('pointermove',e=>{const p=D2.get(e.pointerId);if(!p)return;const dx=e.clientX-p[0],dy=e.clientY-p[1];p[0]=e.clientX;p[1]=e.clientY;bg+=Math.abs(dx)+Math.abs(dy);
if(D2.size===2){const[a,b]=[...D2.values()],n={d:Math.max(20,Math.hypot(a[0]-b[0],a[1]-b[1])),r:Math.atan2(b[1]-a[1],b[0]-a[0]),x:(a[0]+b[0])/2,y:(a[1]+b[1])/2};if(ec){zoom(ec.d/n.d,n.x,n.y);az+=Math.atan2(Math.sin(n.r-ec.r),Math.cos(n.r-ec.r));pencher(n.y-ec.y)}ec=n}else if(D2.size===1){az-=dx*.008;pencher(dy)}sale=true});
const fin=e=>{D2.delete(e.pointerId);ec=null};
// choix au « click », jamais au relâchement : sinon le même appui touche aussi ce qui apparaît dessous
ov.addEventListener('click',e=>{if(bg>=8)return;const b=ov.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top,l=pt.find(p=>p.b&&x>=p.b[0]&&x<=p.b[0]+p.b[2]&&y>=p.b[1]-8&&y<=p.b[1]+p.b[3]+8),p=[...pt].sort((a,b)=>Math.hypot(a.x-x,a.y-y)-Math.hypot(b.x-x,b.y-y))[0],d=p?Math.hypot(p.x-x,p.y-y):99;if(d<12||(d<28&&!l))choisir(p.o.i);else if(l)choisir(l.o.i)});
ov.addEventListener('wheel',e=>{if(e.ctrlKey){e.preventDefault();zoom(e.deltaY>0?1.06:.94)}},{passive:false});
ov.addEventListener('pointerup',fin);ov.addEventListener('pointercancel',fin);
function maj(){mn=etat().min;const i=etat().h,z=Z&&Z.h[i]||{},n=z.n||V.n[i];let k=0;for(let a=0;a<nz;a++)for(let b=0;b<ny;b++)for(let c=0;c<nx;c++)dv[k++]=n[a][b][c]*2.55;t3.needsUpdate=true;UV=[z.u||V.u[i],z.v||V.v[i]];pistes();if(calme)souffle(.01);sale=true}
maj();taille();souffle(.01);rendre();id=requestAnimationFrame(boucle);
return{fin(){cancelAnimationFrame(id);actif=false;R.dispose();R.forceContextLoss();return{az,el,di,montre,visee}},maj,zoom,tourne(a){az+=a;sale=true},depart(){az=.35;el=.62;di=33;visee.set(1.6,.4,1);sale=true},incline(){el=el<.45?.62:el<1?1.35:.28;sale=true},bascule(k){montre[k]=!montre[k];sale=true;return montre[k]},actif(b){actif=b;ov.hidden=cv.hidden=!b;if(b)taille()}}}
