// Do not cache any authenticated content or user traffic.
self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
self.addEventListener('fetch',e=>{
 if(e.request.mode!=='navigate'||new URL(e.request.url).origin!==self.location.origin)return
 e.respondWith(fetch(e.request).catch(()=>new Response('<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Chưa kết nối</title><body style="font:18px/1.6 system-ui;max-width:34em;margin:10vh auto;padding:24px;color:#123d40"><h2>Bình Tân AI</h2><p>Máy chủ Bình Tân AI đang khởi động hoặc mất kết nối mạng. Vui lòng thử lại sau vài giây.</p><a href="/">Kết nối lại</a></body></html>',{headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}})))
})
