"""1218 merge: 12:18 A-roll (master audio) + Graphics #1 (film-1218), 2.5 s hook break, 6-frame dissolves."""
import json, subprocess, sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 30
D = "/tmp/claude-0/s/834544229853/scratchpad/merge/"
AROLL, G1, BOARD = D + "aroll30.mp4", D + "film/film-1218/out/g1_0_29.mp4", D + "film/film-1218/out/board_0_29.mp4"
CUT = 139                      # 4.633 s: end of the hook (ما أنصحك / تطبقها), before «أنا» at 4.675
BREAK = 75                     # 2.5 s
END = 863                      # 28.767 s: end of «حتى أن أقدر أغير حياتي»
XF = 6                         # dissolve length, frames
# (orig_start, orig_end, source) in original 12:18 seconds
SEGS = [(0.0, 4.633, "A"), (4.633, 9.02, "G"), (9.02, 14.10, "A"), (14.10, 18.38, "G"),
        (18.38, 21.64, "A"), (21.64, 25.55, "G"), (25.55, 28.767, "A")]


def reader(path, start_frame=0, n=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"select=gte(n\\,{start_frame})", "-vsync", "0",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    k = 0
    while n is None or k < n:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3); k += 1
    p.kill()


def g_weight(t):
    """0 = A-roll, 1 = Graphics #1, with XF-frame dissolves centred on each seam (original time t)."""
    src = next((s for a, b, s in SEGS if a <= t < b), SEGS[-1][2])
    w = 1.0 if src == "G" else 0.0
    half = XF / 2 / FPS
    for a, b, s in SEGS[1:]:
        if abs(t - a) < half and a != SEGS[1][0]:          # the seam out of the break is continuous (G->G)
            prev = next(x for x in SEGS if x[1] == a)[2]
            u = (t - a + half) / (2 * half); u = u * u * (3 - 2 * u)
            w0, w1 = (1.0 if prev == "G" else 0.0), (1.0 if s == "G" else 0.0)
            w = w0 + (w1 - w0) * u
    return w


def flare(img, p):
    """Horizontal lens light sweep, right to left, p 0..1."""
    if p <= 0 or p >= 1:
        return img
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    y = 1250; fx = int(W * (1.15 - 1.3 * p))
    for i in range(0, W, 4):
        a = max(0.0, 1 - abs(i - fx) / 620) ** 1.3 * np.sin(np.pi * p)
        d.line([(i, y), (i + 4, y)], fill=int(255 * a), width=5)
    d.ellipse([fx - 46, y - 46, fx + 46, y + 46], fill=int(230 * np.sin(np.pi * p)))
    m = m.filter(ImageFilter.GaussianBlur(3))
    return Image.composite(Image.new("RGB", (W, H), (255, 224, 158)), img, m)


def break_frames():
    """Tight cutaway from Graphics #1 (its own clean board at 4.60 s, no text): slow pull 106 -> 100 %
    so it lands exactly on the board's own next frame, one lens sweep, a breath of darkness."""
    src = Image.fromarray(next(reader(BOARD, CUT - 1, 1)))
    for i in range(BREAK):
        u = i / (BREAK - 1); e = 0.5 - 0.5 * np.cos(np.pi * u)
        z = 1.06 - 0.06 * e
        w, h = W / z, H / z; x0, y0 = (W - w) / 2, (H - h) / 2
        im = src.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.LANCZOS)
        dark = 0.80 + 0.20 * e                                   # opens from a cinema dip
        im = Image.eval(im, lambda v, k=dark: int(v * k))
        im = flare(im, (i - 12) / 30)                            # sweep 0.4 s -> 1.4 s into the break
        yield np.asarray(im)


def main():
    out = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                            "-pix_fmt", "yuv420p", D + "video_noaudio.mp4"], stdin=subprocess.PIPE)
    A, G = reader(AROLL), reader(G1)
    log = []
    for n in range(END):
        if n == CUT:
            for f in break_frames():
                out.stdin.write(f.tobytes()); log.append("B")
        a, g = next(A), next(G)
        t = n / FPS
        w = g_weight(t)
        f = a if w == 0 else g if w == 1 else (a * (1 - w) + g * w).astype(np.uint8)
        out.stdin.write(np.ascontiguousarray(f).tobytes())
        log.append("G" if w >= 0.5 else "A")
    out.stdin.close(); out.wait()
    json.dump({"frames": "".join(log)}, open(D + "frame_log.json", "w"))
    print("frames", len(log), "A", log.count("A"), "G", log.count("G"), "break", log.count("B"))


if __name__ == "__main__":
    main()
