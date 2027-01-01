// Pour les tests : relais MQTT local (ws://localhost:1884) + dist/ servi sur http://localhost:8080
const http = require('http'), fs = require('fs'), path = require('path');
const { WebSocketServer, createWebSocketStream } = require('ws');
const Aedes = require('aedes');
const aedes = Aedes.createBroker ? Aedes.createBroker() : new Aedes();
const ws = http.createServer();
new WebSocketServer({ server: ws }).on('connection', s => aedes.handle(createWebSocketStream(s)));
ws.listen(1884);
const dist = path.resolve(__dirname, '..', 'dist');
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.wav': 'audio/wav', '.mp3': 'audio/mpeg' };
http.createServer((req, res) => {
  let p = decodeURIComponent(req.url.split('?')[0]); if (p === '/') p = '/index.html';
  const f = path.join(dist, p);
  if (!f.startsWith(dist) || !fs.existsSync(f)) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
}).listen(8080, () => console.log('prêt'));
