"""Train a small meat-marbling classifier (low / medium / high) from labelled images and save model.joblib.
Data: a folder with labels.csv (columns: file,label) + the images (e.g. patches from 01_reference/meat_photos, or the export of the web test page's data collection).
Features = colour statistics (Lab mean/std/percentiles, HSV mean, fat-area fraction by a* threshold) over the central region, so it works on photos AND on camera frames of printed cards.
Honest limits: tiny dataset, labels = visual estimate, NOT expert grading; use only to validate the pipeline. Run:  python train.py <folder> [--out model.joblib]"""
import argparse, csv, os, sys
import cv2, numpy as np

def features(bgr):
    h, w = bgr.shape[:2]
    c = bgr[int(h * .1):int(h * .9), int(w * .1):int(w * .9)]
    c = cv2.resize(c, (160, 120), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB).astype(np.float32); lab[..., 0] *= 100 / 255; lab[..., 1:] -= 128
    hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV).astype(np.float32)
    L, a, b = lab[..., 0].ravel(), lab[..., 1].ravel(), lab[..., 2].ravel()
    fat = float(np.mean((a < np.percentile(a, 100) * 0.0 + 12) | (L > 75)))      # pale / low-redness pixels = fat-like area
    gx = cv2.Sobel(lab[..., 0], cv2.CV_32F, 1, 0); gy = cv2.Sobel(lab[..., 0], cv2.CV_32F, 0, 1)
    tex = float(np.mean(np.hypot(gx, gy)))                                           # marbling texture
    return np.array([L.mean(), L.std(), a.mean(), a.std(), b.mean(), b.std(), *np.percentile(L, [10, 50, 90]), *np.percentile(a, [10, 50, 90]),
                     hsv[..., 1].mean(), hsv[..., 2].mean(), fat, tex], np.float32)

def augment(im, rng):
    h, w = im.shape[:2]; s = rng.uniform(.6, 1.0); ch, cw = int(h * s), int(w * s)
    y, x = rng.integers(0, h - ch + 1), rng.integers(0, w - cw + 1); o = im[y:y + ch, x:x + cw].astype(np.float32)
    o = o * rng.uniform(.75, 1.2) + rng.uniform(-12, 12)                            # exposure
    o *= rng.uniform(.93, 1.07, 3)                                                  # white-balance drift
    o = cv2.GaussianBlur(o, (0, 0), rng.uniform(0, 1.6))
    return np.clip(o, 0, 255).astype(np.uint8)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('folder'); ap.add_argument('--out', default='model.joblib'); ap.add_argument('--aug', type=int, default=40)
    a = ap.parse_args()
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import GroupKFold
    from sklearn.metrics import confusion_matrix, classification_report
    import joblib
    rows = list(csv.DictReader(open(os.path.join(a.folder, 'labels.csv'), encoding='utf-8-sig')))
    rng = np.random.default_rng(0); X, y, g = [], [], []
    for gi, r in enumerate(rows):
        im = cv2.imread(os.path.join(a.folder, r['file']))
        if im is None: print('skip', r['file']); continue
        for k in range(a.aug + 1):
            X.append(features(im if k == 0 else augment(im, rng))); y.append(r['label']); g.append(gi)
    X, y, g = np.array(X), np.array(y), np.array(g); classes = sorted(set(y))
    print(len(rows), 'images ->', len(X), 'samples, classes', {c: int((y == c).sum() // (a.aug + 1)) for c in classes})
    # cross-validation grouped by source image (no leakage between augmentations of the same photo)
    pred = np.empty_like(y)
    for tr, te in GroupKFold(n_splits=min(5, len(rows))).split(X, y, g):
        m = RandomForestClassifier(300, random_state=0, class_weight='balanced').fit(X[tr], y[tr]); pred[te] = m.predict(X[te])
    print('grouped CV accuracy: %.2f' % (pred == y).mean()); print(confusion_matrix(y, pred, labels=classes), classes); print(classification_report(y, pred, zero_division=0))
    m = RandomForestClassifier(300, random_state=0, class_weight='balanced').fit(X, y); joblib.dump({'model': m, 'classes': classes}, a.out); print('saved', a.out)

if __name__ == '__main__': main()
