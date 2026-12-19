// Only cache the static release manifest. Never add user-selected paths or query strings.
const prefix = 'peptide-data-static-' + self.registration.scope + '-'
const urls = ASSET_LIST.map(file => new URL(file, self.registration.scope).href)
const key = prefix + RELEASE_HASH
self.addEventListener('install', e => e.waitUntil(
  caches.open(key).then(cache => cache.addAll(urls.map(url => new Request(url, {cache: "reload"}))))
))
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const name of await caches.keys()) {
    if(name.startsWith(prefix) && name !== key) await caches.delete(name)
  }
  await self.clients.claim()
})()))
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return
  const requested = new URL(e.request.url)
  requested.hash = ''
  // The fixed version marker bypasses older workers on newly added routes.
  // Only the current release can use this alias for a cached static file.
  if (requested.search === RELEASE_QUERY) requested.search = ''
  let url = requested.href
  if (url.endsWith('/')) url += 'index.html'
  if (!urls.includes(url)) return
  e.respondWith(caches.open(key).then(async cache => (await cache.match(url)) || fetch(e.request)))
})
