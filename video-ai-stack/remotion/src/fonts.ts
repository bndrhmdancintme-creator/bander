import {staticFile, continueRender, delayRender} from 'remotion';
const faces: [string, string, string][] = [
  ['Tajawal', 'fonts/Tajawal-Black.ttf', '900'],
  ['Tajawal', 'fonts/Tajawal-ExtraBold.ttf', '800'],
  ['IBM Plex Sans Arabic', 'fonts/IBMPlexSansArabic-Bold.ttf', '700'],
  ['Cairo', 'fonts/Cairo-VF.ttf', '200 1000'],
];
const h = delayRender('fonts');
Promise.all(faces.map(([fam, src, w]) => {
  const f = new FontFace(fam, `url(${staticFile(src)})`, {weight: w});
  (document.fonts as unknown as {add:(x:FontFace)=>void}).add(f); return f.load();
})).then(() => continueRender(h)).catch((e) => {console.error(e); continueRender(h);});
