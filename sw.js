// Gjør at appen kan startes uten nett. Lagrer bare selve appen (HTML, biblioteker, skrifter og ikoner), aldri kundedata.
// Nett først: med dekning hentes alltid siste versjon. Svarer ikke nettet innen tre sekunder, brukes den lagrede.
// En ny versjon tas i bruk først når alle filene den trenger, er lagret.
// Må dette slås av: legg ut en sw.js som sletter lagrene og kaller self.registration.unregister(). Ikke bare slett filen.
const LAGER = 'vet-oppdrag-app-1';
const ROT = self.registration.scope;
const VENT_MS = 3000;
const erAppen = html => html.includes('const APP_VERSJON');
const filer = html => [...new Set([...html.matchAll(/(?:src|href)="((?:lib|fonts)\/[^"]+|[\w-]+\.(?:png|webmanifest))"|url\(["']?(fonts\/[^"')]+)["']?\)/g)].map(m => m[1] || m[2]))].map(f => new URL(f, ROT).href);

async function hentSiden(){
  const r = await fetch(ROT, {cache:'no-cache', credentials:'same-origin'});
  if(!r.ok || r.redirected) throw new Error('Svar ' + r.status);
  const html = await r.text();
  if(!erAppen(html)) throw new Error('Dette er ikke appen');   // for eksempel innloggingssiden til et åpent nett
  const h = new Headers(r.headers); ['content-encoding','content-length'].forEach(x => h.delete(x));
  return {html, svar: () => new Response(html, {status:200, headers:h})};
}
async function lagreSiden(s){
  const c = await caches.open(LAGER), trenger = filer(s.html);
  for(const u of trenger) if(!(await c.match(u))){ const r = await fetch(u, {cache:'no-cache'}); if(!r.ok) throw new Error('Mangler ' + u); await c.put(u, r); }
  await c.put(ROT, s.svar());
  for(const q of await c.keys()) if(q.url !== ROT && !trenger.includes(q.url)) await c.delete(q);
}
const lagret = async u => (await caches.open(LAGER)).match(u);

self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(hentSiden().then(lagreSiden)); });
self.addEventListener('activate', e => e.waitUntil((async () => {
  for(const k of await caches.keys()) if(k.startsWith('vet-oppdrag-app-') && k !== LAGER) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('fetch', e => {
  const q = e.request, u = q.url.split(/[?#]/)[0];
  if(q.method !== 'GET' || !u.startsWith(ROT)) return;
  const sti = u.slice(ROT.length);
  if(q.mode === 'navigate'){
    if(sti !== '' && sti !== 'index.html') return;   // adminsiden og andre sider går rett til nettet
    const nett = hentSiden();
    e.waitUntil(nett.then(lagreSiden).catch(() => {}));
    e.respondWith((async () => {
      const gammel = await lagret(ROT);
      if(!gammel) return (await nett).svar();
      const vent = new Promise(ok => setTimeout(() => ok(null), VENT_MS));
      const s = await Promise.race([nett.catch(() => null), vent]);
      return s ? s.svar() : gammel;
    })());
  } else if(/^(lib|fonts)\//.test(sti)){
    e.respondWith(lagret(u).then(r => r || fetch(q)));
  } else if(/^[\w-]+\.(png|webmanifest)$/.test(sti)){
    e.respondWith(fetch(q).catch(async f => (await lagret(u)) || Promise.reject(f)));
  }
});
