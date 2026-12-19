import cv2, numpy as np, sys, glob, os
def clean(path, out):
    im = cv2.imread(path); h, w = im.shape[:2]; s = w / 1080
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    band = np.zeros((h, w), np.uint8); band[int(1040*s):int(1460*s), :] = 255
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(17*s),)*2))
    white = (hsv[...,2] > 225) & (hsv[...,1] < 45) & (th > 35)
    gold = (hsv[...,0] >= 12) & (hsv[...,0] <= 32) & (hsv[...,1] > 110) & (hsv[...,2] > 130)
    m = ((white | gold) & (band > 0)).astype(np.uint8) * 255
    # keep only glyph-sized components, drop big blobs (jacket patches)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    for i in range(1, n):
        x, y, ww, hh, a = st[i]
        if a < 25000*s*s and hh < 120*s: keep[lab == i] = 255
    keep = cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(13*s),)*2))  # include drop shadow
    keep[int(185*s):int(305*s), int(660*s):int(1078*s)] = 255                            # old tag pill + dots
    res = cv2.inpaint(im, keep, 9, cv2.INPAINT_NS)
    cv2.imwrite(out, res); return keep.mean() / 255
os.makedirs("clean", exist_ok=True)
for p in sorted(glob.glob("fr/*.png")):
    print(os.path.basename(p), "masked %.1f%%" % (100 * clean(p, "clean/" + os.path.basename(p))))
