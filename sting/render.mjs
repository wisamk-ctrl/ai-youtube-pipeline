// Renders the intro sting to an MP4: node sting/render.mjs [--lang en] [--out assets/intro_sting.mp4]
// Serves sting/ over a local http server (the page fetches beats.json and film.json), opens it in render mode,
// paints every frame with window.seek(t) and pipes the canvas into ffmpeg with audio/mix.wav.
// Needs Playwright's Chromium and ffmpeg. 1920x1080, 60 fps, the film's own duration (film.json).
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const { chromium } = createRequire(import.meta.url)('playwright');   // a global install resolves through require

const HERE = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const lang = opt('--lang', 'ar');
const out = resolve(opt('--out', join(HERE, '..', 'assets', lang === 'en' ? 'intro_sting_en.mp4' : 'intro_sting.mp4')));
const fps = Number(opt('--fps', 60));

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
  '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.wav': 'audio/wav', '.png': 'image/png' };
const server = createServer(async (req, res) => {
  try {
    const path = join(HERE, decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (!path.startsWith(HERE)) throw new Error('outside');
    const body = await readFile(path);
    res.writeHead(200, { 'content-type': TYPES[extname(path)] || 'application/octet-stream' });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const port = server.address().port;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on('console', (m) => { if (m.type() === 'error') console.error('page:', m.text()); });
await page.goto(`http://127.0.0.1:${port}/index.html?render=1&format=16x9&fps=${fps}${lang === 'en' ? '&lang=en' : ''}`);
await page.waitForFunction(() => window.filmReady === true, null, { timeout: 60000 });
const duration = await page.evaluate(() => window.DURATION);
const frames = Math.round(duration * fps);

const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-',
  '-i', join(HERE, 'audio', 'mix.wav'), '-map', '0:v', '-map', '1:a', '-t', String(duration),
  '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', String(fps),
  '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
const canvas = page.locator('#film');
for (let i = 0; i < frames; i++) {
  await page.evaluate((t) => window.seek(t), i / fps);
  const png = await canvas.screenshot({ type: 'png' });
  if (!ff.stdin.write(png)) await new Promise((ok) => ff.stdin.once('drain', ok));
}
ff.stdin.end();
const code = await new Promise((ok) => ff.on('close', ok));
await browser.close();
server.close();
if (code !== 0) { console.error(`ffmpeg exited with ${code}`); process.exit(1); }
console.log(`${out}: ${frames} frames, ${duration} s, ${lang}`);
