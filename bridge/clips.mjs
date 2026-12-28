// Recordings held by the HomeBase: list a day, or download one as an MP4 file.
import { spawn } from 'node:child_process';
import { mkdir, rm, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { DATA, camera, eufy, station } from './eufy.mjs';

const CLIPS = resolve(DATA, 'clips');
await mkdir(CLIPS, { recursive: true });

const history = day => eufy.readStationHistory(station, day);

export const recordings = async day =>
  (await history(day)).map(row => ({
    recordId: row.record_id,
    deviceSn: row.device_sn,
    path: row.storage_path,
    start: row.start_time,
    end: row.end_time,
    timeZone: row.time_zone,
    frames: row.frame_num,
    writeStatus: row.write_status,
  }));

const ffmpeg = args =>
  new Promise((ok, fail) => {
    const child = spawn('ffmpeg', ['-v', 'error', '-y', ...args], { stdio: ['ignore', 'ignore', 'pipe'] });
    let stderr = '';
    child.stderr.on('data', chunk => { stderr += chunk; });
    child.on('error', fail);
    child.on('close', code => (code === 0 ? ok() : fail(new Error(`ffmpeg failed: ${stderr.trim()}`))));
  });

// The SDK hands back raw video and audio streams; FFmpeg wraps them as MP4 without re-encoding.
async function writeMp4(base, clip) {
  const hevc = clip.codec !== 'h264';
  const inputs = ['-r', String(clip.fps), '-f', hevc ? 'hevc' : 'h264', '-i', `${base}.video`];
  try {
    await writeFile(`${base}.video`, clip.video);
    if (clip.audio) {
      await writeFile(`${base}.aac`, clip.audio);
      inputs.push('-i', `${base}.aac`);
    }
    await ffmpeg([...inputs, '-c', 'copy', '-tag:v', hevc ? 'hvc1' : 'avc1', '-movflags', '+faststart', `${base}.mp4`]);
  } finally {
    await Promise.all([rm(`${base}.video`, { force: true }), rm(`${base}.aac`, { force: true })]);
  }
  return `${base}.mp4`;
}

async function fetchClip({ day, recordId }) {
  const started = Date.now();
  const row = (await history(day)).find(r => String(r.record_id) === String(recordId));
  if (!row) throw Object.assign(new Error('Recording not found'), { status: 404 });
  const cam = await camera(row.device_sn);
  if (!cam?.downloadRecording) throw new Error('This camera does not support recording download');
  const clip = await cam.downloadRecording({
    recording: row.storage_path.split('/').at(-1).replace(/\.[^.]+$/, ''),
    cipherId: row.cipher_id,
    cipherUserId: row.account,
    storagePath: row.storage_path,
    timeoutMs: 60_000,
  });
  const path = await writeMp4(resolve(CLIPS, String(row.record_id)), clip);
  return {
    path,
    recordId: row.record_id,
    deviceSn: row.device_sn,
    start: row.start_time,
    end: row.end_time,
    timeZone: row.time_zone,
    frames: clip.frames,
    missingFrames: clip.missingFrames,
    durationMs: clip.durationMs,
    tookMs: Date.now() - started,
  };
}

// The HomeBase serves one download at a time, so requests wait their turn here.
let last = Promise.resolve();
export function download(request) {
  const job = last.then(() => fetchClip(request));
  last = job.catch(() => {});
  return job;
}
