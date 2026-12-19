// node render.mjs page.html out.mp4 [fps]  — seeks window.TL frame by frame, screenshots, encodes with ffmpeg
import {chromium} from 'playwright'; import {spawn} from 'node:child_process'; import {resolve} from 'node:path';
const [,, page = 'title.html', out = 'out.mp4', fpsArg = '30'] = process.argv; const fps = +fpsArg;
const b = await chromium.launch(process.env.VAS_CHROME ? {executablePath: process.env.VAS_CHROME} : {}); const p = await b.newPage({viewport: {width: 1080, height: 1920}});
await p.goto('file://' + resolve(page)); await p.evaluate(() => document.fonts.ready.then(() => true));
const dur = await p.evaluate(() => window.TL.duration()); const n = Math.ceil(dur * fps);
const ff = spawn('ffmpeg', ['-v','error','-y','-f','image2pipe','-framerate',String(fps),'-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','18',out], {stdio:['pipe','inherit','inherit']});
for (let i = 0; i < n; i++) { await p.evaluate(t => { window.TL.seek(t, false); }, i / fps); ff.stdin.write(await p.screenshot({type: 'png'})); }
ff.stdin.end(); await new Promise(r => ff.on('close', r)); await b.close(); console.log(`${out}: ${n} frames, ${dur.toFixed(2)}s`);
