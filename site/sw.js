// Hors ligne : le réseau d'abord pour les données et la page, la copie gardée si le réseau manque ou traîne.
const N='previski-1',FIXE=/\/(three\.js|relief\.jpg|relief3d\.bin|icone-\d+\.png)$/,BASE=['./','app.js','manifest.webmanifest','pistes.json','sommets.json','data.json','ciel3d.json','webcams.json','mesures.json'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(N).then(c=>Promise.allSettled(BASE.map(u=>c.add(u)))))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('previski-')&&x!==N).map(x=>caches.delete(x)))).then(()=>clients.claim())));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
e.respondWith((async()=>{const c=await caches.open(N),g=await c.match(e.request,{ignoreSearch:true})||(e.request.mode==='navigate'?await c.match('./'):undefined);if(g&&FIXE.test(u.pathname))return g;
const r=fetch(e.request).then(x=>{if(x.ok)c.put(e.request,x.clone());return x});e.waitUntil(r.catch(()=>{}));
if(!g)return r;return Promise.race([r.then(x=>x.ok?x:g),new Promise(o=>setTimeout(()=>o(g),6000))]).catch(()=>g)})())});
