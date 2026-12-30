"""Try branch only: runs the finished song picker as posting would, and prints its choices. Posts and saves nothing."""
import sys, json, os, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import reel, music
t, a = os.environ['IG_ACCESS_TOKEN'], os.environ['IG_USER_ID']
say = lambda x: print('::notice::' + reel.one_line(x, 900))
done, kept, start = [], {}, time.time()
def hear(url):
    if url not in kept: kept[url] = music.listen(url)
    return kept[url]
first = music.pick(reel.graph, t, a, [], log=lambda x: None); took = time.time() - start
for n in range(14):      # as if fourteen Reels were posted one after another
    song = music.pick(reel.graph, t, a, done, hear=hear, log=lambda x: None); done.append({'music': song})
say(f'first pick took {took:.0f} s: {json.dumps(first, ensure_ascii=False)}; sent as {music.configuration(first)}; heard {sum(v is not None for v in kept.values())} of {len(kept)}')
say('in a row: ' + '; '.join(x['music'].get('title') + ' by ' + x['music']['artist'] if 'title' in x['music'] else x['music']['none'] for x in done))
raise SystemExit(1)   # stop here, so that no report is saved
