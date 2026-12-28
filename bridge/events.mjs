// Forwards every Eufy push to whoever is listening on GET /events, one JSON line each.
import { eufy, log } from './eufy.mjs';

const listeners = new Set();

eufy.on('pushConnect', () => log('push connected'));
eufy.on('pushDisconnect', () => log('push disconnected'));
eufy.on('push', ({ deviceSn, stationSn, eventType, eventName, payload }) => {
  log('push', { deviceSn, eventName });
  const line = `${JSON.stringify({ receivedAt: new Date().toISOString(), deviceSn, stationSn, eventType, eventName, payload })}\n`;
  for (const res of listeners) res.write(line);
});

export function streamEvents(req, res) {
  res.writeHead(200, { 'content-type': 'application/x-ndjson' });
  listeners.add(res);
  const heartbeat = setInterval(() => res.write('\n'), 15_000);
  req.on('close', () => {
    clearInterval(heartbeat);
    listeners.delete(res);
  });
}
