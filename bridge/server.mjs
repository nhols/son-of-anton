// Eufy bridge: the only piece that talks to Eufy. Localhost HTTP for the Python process.
//   GET  /health                    login state
//   GET  /events                    NDJSON stream, one line per Eufy push (blank heartbeat every 15 s)
//   GET  /recordings?day=YYYYMMDD   recordings the HomeBase holds for that day
//   POST /download {day, recordId}  writes an MP4 to data/clips and returns its path
//   GET  /faces                     people the HomeBase has enrolled
//   GET  /snapshot?sn=SERIAL        a fresh live JPEG (wakes the camera, takes several seconds)
import { createServer } from 'node:http';
import { download, recordings } from './clips.mjs';
import { streamEvents } from './events.mjs';
import { camera, eufy, log, station } from './eufy.mjs';

const PORT = Number(process.env.BRIDGE_PORT ?? 3200);

const readJson = async req => {
  let text = '';
  for await (const chunk of req) text += chunk;
  return JSON.parse(text || '{}');
};

const routes = {
  'GET /health': () => ({ status: 'ok', station }),
  'GET /recordings': ({ query }) => recordings(query.get('day')),
  'POST /download': async ({ req }) => download(await readJson(req)),
  'GET /faces': () => eufy.getStationFaces(station),
  'GET /snapshot': async ({ query }) => (await (await camera(query.get('sn'))).snapshotLive()).jpeg,
};

createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const send = (status, body, type = 'application/json') => {
    res.writeHead(status, { 'content-type': type });
    res.end(Buffer.isBuffer(body) ? body : JSON.stringify(body));
  };
  if (req.method === 'GET' && url.pathname === '/events') return streamEvents(req, res);
  const route = routes[`${req.method} ${url.pathname}`];
  if (!route) return send(404, { error: 'Not found' });
  try {
    const result = await route({ req, query: url.searchParams });
    send(200, result, Buffer.isBuffer(result) ? 'image/jpeg' : undefined);
  } catch (err) {
    log('request failed', { path: url.pathname, error: err.message });
    send(err.status ?? 502, { error: err.message });
  }
}).listen(PORT, '127.0.0.1', () => log('listening', { port: PORT }));

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, async () => {
    await eufy.disconnect();
    process.exit(0);
  });
}
