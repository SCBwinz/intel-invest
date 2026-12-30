"""Try branch only: measures how calm each fitting song is, from its preview. Posts and saves nothing."""
import sys, json, os, subprocess, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np, requests
import reel, music
t, a = os.environ['IG_ACCESS_TOKEN'], os.environ['IG_USER_ID']
say = lambda x: print('::notice::' + reel.one_line(x, 900))
rows = {}
for s in music.CALM + music.MORE:
    d = reel.graph('GET', 'ig_audio', t, {'audio_type': 'music', 'user_id': a, 'search_query': s})
    for r in d.get('audio') or d.get('data') or []:
        if music.fits(r): rows[r['audio_id']] = r
out = []
for r in rows.values():
    try:
        data = requests.get(r['download_url'], timeout=30).content
        with tempfile.NamedTemporaryFile() as f:
            f.write(data); f.flush()
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-t', '40', '-i', f.name, '-ac', '1', '-ar', '22050', '-f', 's16le', '-'], capture_output=True).stdout
        x = np.frombuffer(raw, np.int16) / 32768
        db = lambda y: 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-9)
        S = np.array([np.abs(np.fft.rfft(x[i:i + 1024] * np.hanning(1024))) for i in range(0, len(x) - 1024, 512)])
        L = np.log1p(100 * S); flux = np.maximum(0, np.diff(L, axis=0)).mean(1); fr = np.fft.rfftfreq(1024, 1 / 22050)
        bass = (S[:, fr < 150] ** 2).sum() / (S ** 2).sum(); cen = (S * fr).sum() / S.sum()
        out.append((float(np.percentile(flux, 95) / (flux.mean() + 1e-9)), float(flux.mean()), ('i ' if music.instrumental(r) else '- ') + f"{r['audio_id']} {music.clean(r['title'], 34)}/{music.clean(r.get('display_artist'), 18)} start {db(x[:33000]):.0f} all {db(x):.0f} flux {flux.mean():.3f} peak {np.percentile(flux, 95):.2f} bass {bass:.2f} bright {cen:.0f}"))
    except Exception as e: out.append((9, 9, f"{r['audio_id']} {type(e).__name__}"))
out.sort(key=lambda o: o[1])
for n in range(0, len(out), 6): say(' ;; '.join(o[2] for o in out[n:n + 6]))
raise SystemExit(1)   # stop here, so that no report is saved
