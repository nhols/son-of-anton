// The Eufy client: one login, shared by every other module.
import { resolve } from 'node:path';
import { EufyMega, FileFcmStore, FileSessionStore } from '@mega-yfue/eufy-sdk';

export const DATA = resolve(process.env.BRIDGE_DATA ?? '../data');

export const log = (msg, extra = {}) =>
  console.log(JSON.stringify({ at: new Date().toISOString(), msg, ...extra }));

export const eufy = new EufyMega({
  email: process.env.EUFY_EMAIL,
  password: process.env.EUFY_PASSWORD,
  countryCode: process.env.EUFY_COUNTRY ?? 'GB',
  // Eufy sends pushes to the last login per account and device id, so each machine needs its own.
  openudid: process.env.EUFY_OPENUDID,
  store: new FileSessionStore(resolve(DATA, 'eufy-session.json')),
  pushStore: new FileFcmStore(resolve(DATA, 'eufy-push.json')),
  pollMs: 0,
});

eufy.on('error', err => log('sdk error', { error: err.message }));
eufy.on('sessionExpired', err => log('session expired', { error: err.message }));

const login = await eufy.login();
if (login.status !== 'ok') {
  log('login needs attention', { status: login.status });
  process.exit(2);
}

// Cameras behind a HomeBase report it as their station; its history table lists their recordings.
const devices = await eufy.getDevices();
export const station = devices.find(d => d.stationSn !== d.sn)?.stationSn;
log('logged in', { station, devices: devices.map(d => `${d.name} (${d.model})`) });

export const camera = async sn => (await eufy.getDevice(sn)).camera?.();
