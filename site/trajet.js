// Trajet à ski le plus court dans le réseau pistes + remontées (reseau.json, fait par reseau.py). Tout se calcule sur le téléphone.
export const M=111320,KX=M*Math.cos(45.33*Math.PI/180),ATTENTE=180;
export function reseau(R){const x=[],y=[],z=[],l=[],n=[];R.l.forEach(([,,q],k)=>{let a=0,b=0,c=0;for(let i=0;i<q.length;i+=3){a+=q[i];b+=q[i+1];c+=q[i+2];x.push(a/1e5*KX);y.push(b/1e5*M);z.push(c);l.push(k)}});const n0=x.length;
for(const r of R.r)for(const p of[r[5],r[6]]){x.push(p[0]*KX);y.push(p[1]*M);z.push(p[2]);l.push(-1)}
const J=Array.from(x,()=>[]);for(let i=0;i<R.j.length;i+=3)J[R.j[i]].push(R.j[i+1],R.j[i+2]);return{R,x,y,z,l,J,n0}}
// point du réseau le plus proche : {i, d en mètres}
export function proche(N,lon,lat){const a=lon*KX,b=lat*M;let i=-1,d=1e18;for(let k=0;k<N.x.length;k++){const e=(N.x[k]-a)**2+(N.y[k]-b)**2;if(e<d){d=e;i=k}}return{i,d:Math.sqrt(d)}}
// temps en secondes depuis une position vers tous les points. piste(numéro, couleur) et remontee(r) disent ce qui est praticable
export function trajets(N,lon,lat,{piste,remontee}){const{R,x,y,z,l,J,n0}=N,n=x.length,T=new Float64Array(n).fill(1e9),P=new Int32Array(n).fill(-1),fait=new Uint8Array(n),pl=R.l.map(q=>piste(q[0],q[1])),rl=R.r.map(remontee);
const H=[],pose=(i,t,p)=>{if(t>=T[i])return;T[i]=t;P[i]=p;let k=H.length;H.push([t,i]);while(k){const q=k-1>>1;if(H[q][0]<=t)break;H[k]=H[q];k=q}H[k]=[t,i]},prend=()=>{const r=H[0],e=H.pop();if(H.length){let k=0;for(;;){let c=2*k+1;if(c>=H.length)break;if(c+1<H.length&&H[c+1][0]<H[c][0])c++;if(H[c][0]>=e[0])break;H[k]=H[c];k=c}H[k]=e}return r};
const libre=i=>i>=n0||pl[l[i]],a=lon*KX,b=lat*M,p=proche(N,lon,lat),ray=Math.max(200,p.d+100);
for(let i=0;i<n;i++){const d=Math.hypot(x[i]-a,y[i]-b);if(d<=ray&&(i>=n0?(i-n0)%2===0:true))pose(i,d/2+(libre(i)?0:120),-1)}
const pas=(i,j)=>{if(j<0||j>=n0||l[j]!==l[i])return;const d=Math.hypot(x[i]-x[j],y[i]-y[j]),e=z[j]-z[i];if(e<=.03*d+1)pose(j,T[i]+(e<-.03*d?d/5:e<=0?d/2.5:d),i)};
while(H.length){const[t,i]=prend();if(fait[i])continue;fait[i]=1;if(i>=n0){const k=(i-n0)>>1;if((i-n0)%2===0&&rl[k])pose(i+1,t+R.r[k][4]*60+ATTENTE,i)}else if(libre(i)||P[i]<0){pas(i,i+1);pas(i,i-1)}
for(let k=0;k<J[i].length;k+=2){const j=J[i][k];if(libre(j))pose(j,t+J[i][k+1],i)}}
return{T,P}}
// remontées prises, dans l'ordre, pour aller jusqu'au point i
export function chemin(N,P,i){const L=[];for(let k=i;k>=0;k=P[k])if(k>=N.n0&&(k-N.n0)%2===1&&P[k]===k-1)L.push(N.R.r[(k-N.n0)>>1]);return L.reverse()}
