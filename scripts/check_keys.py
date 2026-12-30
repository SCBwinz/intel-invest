"""The parts of the weekly key check that need the Reel maker's own settings: are the AI models it asks still offered, does the spare
AI's key work, when does Instagram's key end, and does the song search answer? It makes nothing, posts nothing, uses none of the
free daily requests, and prints only statuses, public model names and dates. For the "Check service connections" workflow."""
import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import music, reel

SOON = 21   # days before Instagram's key ends at which the check fails, so that three weekly checks in a row say so


def models_missing(wanted, offered):
    return [m for m in dict.fromkeys(wanted) if m not in offered]


def writers():
    """Every Gemini model that writes, checks, sorts or speaks. One retired spare is a warning; a whole role gone is an error."""
    key = {'x-goog-api-key': reel.require('GEMINI_API_KEY')}
    offered, page = set(), ''
    for _ in range(10):
        got = reel.safe_request('GET', 'https://generativelanguage.googleapis.com/v1beta/models', headers=key, params={'pageSize': 1000, **({'pageToken': page} if page else {})}).json()
        offered |= {str(m.get('name', '')).removeprefix('models/') for m in got.get('models', [])}
        page = got.get('nextPageToken')
        if not page: break
    roles = {role: [m.strip() for m in names.split(',') if m.strip()] for role, names in reel.MODELS.items()}
    roles['voice'] = [os.getenv('TTS_MODEL') or 'gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts']
    out = []
    for role, wanted in roles.items():
        gone = models_missing(wanted, offered)
        if gone: out.append(('error' if len(gone) == len(set(wanted)) else 'warning', f'Gemini no longer lists for the {role}: {", ".join(gone)}.'))
    return out or [('notice', f'Gemini still offers all {len({m for w in roles.values() for m in w})} models in use.')]


def spare_ai():
    if not os.getenv('OPENROUTER_API_KEY'): return [('notice', 'No spare AI yet: OPENROUTER_API_KEY is not set, so a day without free Gemini requests makes no draft.')]
    reel.safe_request('GET', 'https://openrouter.ai/api/v1/key', headers={'Authorization': 'Bearer ' + os.environ['OPENROUTER_API_KEY']})
    offered = {m.get('id') for m in reel.safe_request('GET', 'https://openrouter.ai/api/v1/models').json().get('data', [])}
    wanted = reel.spare_models(); gone = models_missing(wanted, offered)
    if gone: return [('error' if len(gone) == len(wanted) else 'warning', f'The spare AI\'s key works, but OpenRouter no longer lists: {", ".join(gone)}.')]
    return [('notice', 'The spare AI\'s key works, and its models are still offered.')]


def key_end(info, now):
    """What Meta says about the key itself: (level, line)."""
    if info.get('is_valid') is not True: return 'error', 'Meta says that the Instagram key is not valid.'
    ends = min((int(info[k]) for k in ('expires_at', 'data_access_expires_at') if str(info.get(k) or 0).isdigit() and int(info.get(k) or 0) > 0), default=0)
    if not ends: return 'notice', 'The Instagram key has no end date.'
    end = dt.datetime.fromtimestamp(ends, dt.timezone.utc); left = (end - now).days
    return ('error' if left < SOON else 'notice'), f'The Instagram key ends on {end:%-d %B %Y}, in {left} days.' + (' Make a new one before then.' if left < SOON else '')


def instagram():
    if not os.getenv('IG_ACCESS_TOKEN'): return [('notice', 'Instagram is not set up yet; skipped.')]
    token, account, out = reel.require('IG_ACCESS_TOKEN'), reel.require('IG_USER_ID'), []
    try: out.append(key_end(reel.graph('GET', 'debug_token', token, {'input_token': token}).get('data', {}), dt.datetime.now(dt.timezone.utc)))
    except RuntimeError as e: out.append(('warning', f'Meta did not say when the Instagram key ends ({reel.one_line(e, 80)}).'))
    try:
        found = music.search(reel.graph, token, account, 'calm piano')
        out.append(('notice', f'The song search answers ({len(found)} songs).') if found else ('warning', 'The song search found nothing.'))
    except RuntimeError as e: out.append(('warning', f'The song search was refused ({reel.one_line(e, 80)}). Reels still go up, without a song.'))
    return out


if __name__ == '__main__':
    bad = False
    for name, part in {'Gemini': writers, 'The spare AI': spare_ai, 'Instagram': instagram}.items():
        try: told = part()
        except RuntimeError as e: told = [('error', f'{name}: {reel.one_line(e, 120)}')]
        for level, line in told: print(f'::{level}::{line}'); bad = bad or level == 'error'
    sys.exit(bad)
