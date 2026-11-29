// Static server for the local review copy: same address rules as the site (page.html, folder/index.html, 404.html)
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'

const dir = process.argv[2]
const port = +(process.argv[3] || 8090)
const types = { html: 'text/html; charset=utf-8', css: 'text/css', js: 'text/javascript', json: 'application/json', txt: 'text/plain; charset=utf-8', xml: 'application/xml', svg: 'image/svg+xml', png: 'image/png', ico: 'image/x-icon', woff2: 'font/woff2', webmanifest: 'application/manifest+json' }
http.createServer((q, s) => {
  const u = decodeURIComponent(q.url.split('?')[0])
  for (const f of [u + '.html', path.join(u, 'index.html'), u, '/404.html']) {
    const abs = path.join(dir, f)
    if (abs.startsWith(dir) && fs.existsSync(abs) && fs.statSync(abs).isFile()) {
      s.writeHead(f === '/404.html' ? 404 : 200, { 'content-type': types[f.split('.').pop()] ?? 'application/octet-stream' })
      return fs.createReadStream(abs).pipe(s)
    }
  }
  s.writeHead(404).end('not found')
}).listen(port, '127.0.0.1', () => console.log('http://127.0.0.1:' + port))
