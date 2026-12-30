"""Try branch only: asks Instagram's song search and prints what it offers. Posts and saves nothing."""
import sys, json, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import reel, music
t, a = os.environ['IG_ACCESS_TOKEN'], os.environ['IG_USER_ID']
say = lambda x: print('::notice::' + reel.one_line(x, 900))
for s in music.STYLES:
    try: d = reel.graph('GET', 'ig_audio', t, {'audio_type': 'music', 'user_id': a, 'search_query': s})
    except RuntimeError as e: say(f'{s}: {e}'); continue
    rows = d.get('audio') or d.get('data') or []
    say(f'{s} ({len(rows)}): ' + '; '.join(('' if music.fits(r) else 'NO ') + music.clean(r.get('title'), 45) + ' by ' + music.clean(r.get('display_artist'), 25) + f' {int((r.get("duration_in_ms") or 0) / 1000)}s' + (' [i]' if music.instrumental(r) else '') for r in rows[:12]))
if rows: say('fields: ' + ', '.join(sorted(rows[0])))
say('pick: ' + json.dumps(music.pick(reel.graph, t, a, [], log=lambda x: None), ensure_ascii=False))
raise SystemExit(1)   # stop here, so that no report is saved
