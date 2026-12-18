# 1218 – motion text + SFX preview

- `make_overlay.py <font.ttf> <outdir>`: renders the two-line Arabic text animation as transparent PNG frames (0–4.67s). Font used: Tajawal Black (Google Fonts, OFL).
- `make_sfx.py`: synthesizes `sfx_boom.wav` (line 1, t=0.0s) and `sfx_whoosh.wav` (line 2, t=0.5s).
- Render (full video, not committed: >100 MB):

```bash
ffmpeg -i 1218.mov -framerate 30 -i ov/f_%04d.png -i sfx_boom.wav -i sfx_whoosh.wav -filter_complex "[0:v][1:v]overlay=0:0:eof_action=pass,format=yuv420p[v];[2:a]volume=0.42[b];[3:a]adelay=500|500,volume=0.34[w];[0:a][b][w]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.97[a]" -map "[v]" -map "[a]" -c:v libx264 -crf 17 -c:a aac -b:a 192k 1218_motion_text_preview.mp4
```
