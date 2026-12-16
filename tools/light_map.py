"""Packs the baked light into small web images.  python tools/light_map.py work_dir"""
import sys, os, numpy as np, cv2
w, A = sys.argv[1], os.path.join(os.path.dirname(__file__), '..', 'broadcast', 'assets'); a = np.load(w + '/bake.npy').astype(np.float32); MAX = 4.0
print('light range', a.max(), 'over the limit', (a > MAX).mean())
v = (np.clip(a / MAX, 0, 1) ** (1 / 2.4) * 255)
v = cv2.bilateralFilter(v, 5, 9, 2.2)                         # the last of the render grain
v = np.clip(v + np.random.default_rng(1).uniform(-.5, .5, v.shape[:2])[..., None], 0, 255).round().astype(np.uint8)[..., ::-1]
for n, s in (('set_light', min(4096, len(v))), ('set_light_small', min(2048, len(v)))):
    cv2.imwrite(f'{A}/{n}.webp', v if s == len(v) else cv2.resize(v, (s, s), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 90]); print(n, s, os.path.getsize(f'{A}/{n}.webp') // 1000, 'KB')
