// Hors ligne : le réseau d'abord pour les données et la page, la copie gardée si le réseau manque ou traîne.
// __V__ est remplacé à la mise en ligne : chaque version du code a son propre cache, les gros fichiers fixes gardent le leur.
const N='previski-__V__',G='fixe-1',FIXE=/\/(three\.js|relief\.jpg|relief3d\.bin|icone-\d+\.png)$/,CODE=['./','app.js?v=__V__','pistes.json','sommets.json','zones.json'],PLUS=['data.json','ciel3d.json','ombre.json','webcams.json','mesures.json','manifest.webmanifest','3d.js?v=__V__','trajet.js?v=__V__','reseau.json'];
const neuf=u=>new Request(u,{cache:'reload'});
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil((async()=>{const c=await caches.open(N),g=await caches.open(G);await c.addAll(CODE.map(neuf));await Promise.allSettled([...PLUS.map(u=>c.add(neuf(u))),g.match('relief.jpg').then(x=>x||g.add('relief.jpg'))])})())});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==N&&x!==G).map(x=>caches.delete(x)))).then(()=>clients.claim())));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
const fixe=FIXE.test(u.pathname),code=u.searchParams.has('v');
e.respondWith((async()=>{const c=await caches.open(fixe?G:N),g=await c.match(e.request)||(e.request.mode==='navigate'?await c.match('./'):undefined);if(g&&(fixe||code))return g;
let tard=false;const vieux=g&&/(data|ciel3d)\.json$/.test(u.pathname)?g.clone():null;
const r=fetch(e.request).then(async x=>{if(x.ok){const k=x.clone(),t=vieux&&tard?x.clone():null;await c.put(e.request,k);if(t&&await t.text()!==await vieux.text()){const p=await clients.get(e.clientId);p&&p.postMessage('neuf')}}return x});
e.waitUntil(r.catch(()=>{}));if(!g)return r;
return Promise.race([r.then(x=>x.ok?x:g),new Promise(o=>setTimeout(()=>{tard=true;o(g)},6000))]).catch(()=>g)})())});
