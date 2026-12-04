"use strict";
const CACHE='quality-shell-v4';
const OFFLINE='/static/offline.html';
const PUBLIC_ASSETS=[OFFLINE,'/static/quality.svg','/static/quality-192.png','/static/quality-512.png'];
self.addEventListener('install',event=>{event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(PUBLIC_ASSETS)));self.skipWaiting()});
self.addEventListener('activate',event=>{event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('quality-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',event=>{
 const u=new URL(event.request.url);
 // Nunca guardar sesiones, imágenes privadas, subidas ni respuestas de API.
 if(event.request.method!=='GET'||u.origin!==self.location.origin||u.pathname.startsWith('/api/'))return;
 if(event.request.mode==='navigate'){
   event.respondWith(fetch(event.request).catch(()=>caches.match(OFFLINE)));return;
 }
 if(PUBLIC_ASSETS.includes(u.pathname))event.respondWith(caches.match(event.request).then(cached=>cached||fetch(event.request)));
});
