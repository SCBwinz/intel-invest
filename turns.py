"""Posts the Reels in approved.json, each once and in its turn. approved.json holds only exact videos that the owner said yes to:
"reels" have their day, and "spares" wait for a day that has no other Reel.

  python turns.py pick   say which one is due now, if any (nothing is due outside 9 AM to 11 PM India time)
  python turns.py post   check it once more, then post it
  python turns.py check  try the sources and the account for every Reel still to go, and post nothing

A spare goes up only when the run is asked for one (SPARE is "next" or a run ID), which no timed run does.

A timed GitHub run can start hours late or not at all, so the workflow looks many times a day, and each look posts at most one.
When something could be wrong (the Reel is on the account already, Meta refuses, or it is unclear whether a
post went out), the reason is kept in state.json under "held" and nothing more is posted until someone has looked and cleared it.
A Reel whose source has changed is only set aside itself ("set_aside"), and the ones after it still go."""
import datetime as dt, json, os, sys
from pathlib import Path

import news
from news import IST

PLAN = Path('approved.json')


class Wait(RuntimeError):
    """Not now: a later look may post it."""


class Changed(RuntimeError):
    """A source no longer says what this Reel says, so this Reel never goes up."""


def every(p):
    return p['reels'] + p.get('spares', [])


def plan(sha=None):
    p = json.loads(PLAN.read_text(encoding='utf-8')) if PLAN.exists() else None
    return p if p and (sha is None or any(r['sha256'] == sha for r in every(p))) else None


def due(p, state, now, spare=''):
    """The first Reel whose turn has come and that is not posted yet, or None. spare is "next" or a run ID when a spare is asked for:
    one goes only on a day that has had no Reel and has none still to come."""
    if state.get('held') or state.get('pending') or not 9 <= now.astimezone(IST).hour < 23: return None
    done, today = gone(state), now.astimezone(IST).date().isoformat()
    left = lambda reels: [r for r in reels if r['sha256'] not in done and today <= r['last_day']]
    dated = [(dt.datetime.fromisoformat(r['not_before']), r) for r in left(p['reels'])]
    if ready := next((r for at, r in dated if at <= now), None): return ready
    if not spare or any(x.get('date') == today for x in state['published']) or any(at.astimezone(IST).date().isoformat() == today for at, _ in dated): return None
    return next((r for r in left(p.get('spares', [])) if spare in ('next', r['run_id'])), None)


def gone(state):
    """The videos that are up, or that were set aside."""
    return {x.get('video_sha256') for x in state['published']} | set(state.get('set_aside') or {})


def first_line(caption):
    return news.flat(next((x for x in str(caption or '').split('\n') if x.strip()), '')).strip(' .?!')


def room(posts, caption, state, p, now):
    """Is there room on the account for this Reel? posts is what Instagram lists, newest first."""
    ours, line = {x.get('media_id') for x in state['published']}, first_line(caption)
    for x in posts:
        if line and first_line(x.get('caption')) == line: raise RuntimeError('This Reel is on the account already, perhaps posted by hand, so nothing was posted.')
        at = dt.datetime.fromisoformat(x['timestamp'].replace('+0000', '+00:00'))
        if x['id'] not in ours and at > dt.datetime.fromisoformat(p['since']): raise RuntimeError('There is a newer post on the account that did not come from here. It may be one of these Reels, so nothing was posted.')
        if now - at < dt.timedelta(hours=p['hours_apart']): raise Wait(f'the last post is less than {p["hours_apart"]} hours old')


def sources_hold(d, channel, opened=news.open_page):
    """Every quote is still on its page. Money Flow's row and our own sums are dated in the video and have no page to change."""
    pages = {}
    for f in d['facts']:
        if f['publisher'] == 'Money Flow' or f.get('sum'): continue
        pub = next((x for x in channel['publishers'] if x['name'] == f['publisher'] and news.on_domain(f['url'], x['domain'])), None)
        if not pub: raise RuntimeError(f'No page is known for a source of this Reel ({f["publisher"]}), so nothing was posted.')
        if f['url'] not in pages:
            try: pages[f['url']] = opened({'url': f['url'], 'publisher': pub['name'], 'domain': pub['domain'], 'official': bool(pub.get('official')), 'title': '', 'at': None})['text']
            except news.Closed as e: raise Wait(f'a source page did not open: {pub["name"]} ({e})') from None
        if not news.quoted(f['quote'], pages[f['url']]): raise Changed(f'A quote is not on its page any more ({f["publisher"]}), so nothing was posted.')
    print(f'Sources: {len(pages)} pages opened, every quote is still there.')


def main():
    import reel
    state, now = json.loads(reel.STATE.read_text()), dt.datetime.now(dt.timezone.utc)
    p = plan()
    spare = os.getenv('SPARE', '').strip()
    if spare and not reel.re.fullmatch(r'next|\d+', spare): raise RuntimeError('A spare is asked for by "next" or by its run ID.')
    r = due(p, state, now, spare) if p else None
    if sys.argv[1:] == ['pick']:
        if state.get('held'): print('::warning::Posting is on hold: ' + reel.one_line(state['held'].get('why'), 220))
        elif state.get('pending'): print('::warning::It is unclear whether the last post went out. Look at Instagram first.')
        elif not r: print('::notice::Nothing is due now.')
        else: print(f'::notice::Due now: the {"spare" if r in p.get("spares", []) else "Reel"} from run ' + r['run_id'])
        reel.output('run_id', r['run_id'] if r else ''); reel.output('sha256', r['sha256'] if r else '')
        return
    if sys.argv[1:] == ['check']:
        posts = reel.graph('GET', reel.require('IG_USER_ID') + '/media', reel.require('IG_ACCESS_TOKEN'), {'fields': 'id,timestamp,caption', 'limit': 60}).get('data', [])
        posted, today = {x.get('video_sha256') for x in state['published']}, now.astimezone(IST).date().isoformat()
        for x in every(p) if p else []:
            if x['sha256'] in gone(state): print(f'::notice::{x["run_id"]}: ' + ('posted' if x['sha256'] in posted else 'set aside, because a source changed')); continue
            folder = Path('waiting') / x['run_id']; d = json.loads((folder / 'script.json').read_text())
            same = reel.hashlib.sha256((folder / 'reel.mp4').read_bytes()).hexdigest() == x['sha256'] and d['caption'] == (folder / 'caption.txt').read_text()
            told = ['the approved video and caption' if same else 'NOT the approved video or caption']
            for name, test in (('age', lambda: reel.in_time(d)), ('sources', lambda: sources_hold(d, reel.CHANNEL)), ('account', lambda: room(posts, d['caption'], state, p, now))):
                try: test(); told.append(name + ' fine')
                except RuntimeError as e: told.append(f'{name}: {reel.one_line(e, 160)}')
            print(f'::notice::{x["run_id"]}{" (spare)" if x in p.get("spares", []) else ""}: ' + '; '.join(told))
        ready = sorted(x['last_day'] for x in (p or {}).get('spares', []) if x['sha256'] not in gone(state) and today <= x['last_day'])
        print(f'::notice::Spares ready: {len(ready)}' + (f', the first until {ready[0]}' if ready else ''))
        return
    if not r or r['sha256'] != os.getenv('APPROVED_SHA256'): raise RuntimeError('That Reel is not due now.')
    try:
        d = reel.reviewed()
        sources_hold(d, reel.CHANNEL)
        reel.publish_instagram(state, d, reel.OUT / 'reel.mp4')
    except Wait as e: print('::notice::Not posted yet: ' + reel.one_line(e, 200)); return
    except Changed as e:
        why = reel.one_line(e, 300)
        state.setdefault('set_aside', {})[r['sha256']] = {'run_id': r['run_id'], 'why': why, 'at': now.isoformat(timespec='seconds')}; reel.persist(state)
        print('::error::Set aside: ' + why); sys.exit(1)
    except Exception as e:
        if isinstance(e, RuntimeError) and reel.re.match(reel.BUSY, str(e)) and not state.get('pending'):   # a hiccup before anything was posted
            print('::notice::Not posted yet: ' + reel.one_line(e, 200)); return
        why = reel.one_line(str(e) if isinstance(e, RuntimeError) else type(e).__name__, 300)
        state['held'] = {'run_id': r['run_id'], 'why': why, 'at': now.isoformat(timespec='seconds')}; reel.persist(state)
        print('::error::On hold: ' + why); sys.exit(1)


if __name__ == '__main__':
    import turns   # the same module that reel.py imports, so that its Wait is this Wait
    turns.main()
