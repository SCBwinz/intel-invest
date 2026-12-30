"""Try branch only: runs the song picker as posting would, and prints its choice. Posts and saves nothing."""
import sys, json, os, shutil, datetime as real
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import reel, music
t, a = os.environ['IG_ACCESS_TOKEN'], os.environ['IG_USER_ID']
say = lambda x: print('::notice::' + reel.one_line(x, 900))
say('ffmpeg ' + ('there' if shutil.which('ffmpeg') else 'missing'))
rows, done = {}, []
for s in music.CALM + music.MORE:
    d = reel.graph('GET', 'ig_audio', t, {'audio_type': 'music', 'user_id': a, 'search_query': s})
    for r in d.get('audio') or d.get('data') or []:
        if music.fits(r) and music.instrumental(r): rows[r['audio_id']] = r
say(f'{len(rows)} songs fit: ' + '; '.join(f"{music.clean(r['title'], 40)} by {music.clean(r.get('display_artist'), 22)} {music.loudness(r.get('download_url'))}{' LATE' if music.late(music.loudness(r.get('download_url'))) else ''}" for r in rows.values()))
for n in range(14):      # as if fourteen Reels were posted one after another
    song = music.pick(reel.graph, t, a, done, log=lambda x: None); done.append({'music': song})
say('in a row: ' + '; '.join(x['music'].get('title') or x['music']['none'] for x in done))
raise SystemExit(1)   # stop here, so that no report is saved
