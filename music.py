"""A soft international instrumental from Instagram's own library, under the voice (from AI Lingo's music.py, with calmer songs).

Instagram adds the song itself when the Reel is posted, at the volume asked for, and names it on the Reel. The song is never in the
video file, so the draft, its checks and its approval stay the same, and a draft is heard without it. A song never stops a post: if
none is found, or Instagram refuses it, the Reel goes up without one.
https://developers.facebook.com/docs/instagram-platform/content-publishing/audio-api/
"""
import datetime as dt, json, os, re, shutil, subprocess, tempfile, unicodedata

RECENT = 20      # the songs of this many last Reels are not used again
VOLUME = 30      # of 100; the voice stays at 100, as the owner chose for AI Lingo
SEARCHES = 6     # per Reel, so that the pick stays quick
# Calm styles that suit a market news voice. Songs come from searches, not from the trending list: for an Indian account that list is
# mostly regional music, and only songs without singing are used, because words under the voice make it hard to follow.
STYLES = ['lofi instrumental', 'ambient instrumental', 'soft piano instrumental', 'chill electronic instrumental', 'downtempo instrumental',
          'corporate background instrumental', 'chillhop instrumental', 'calm acoustic instrumental', 'cinematic ambient instrumental',
          'soft synth instrumental', 'minimal deep house instrumental', 'jazz lounge instrumental']

REGIONAL = re.compile(r'\b(hindi|punjabi|bollywood|bhojpuri|haryanvi|tamil|telugu|kannada|malayalam|marathi|bengali|gujarati|rajasthani|'
                      r'desi|garba|bhangra|sitar|tabla|raga?|from\s+["“])', re.I)
# The song's name shows on the Reel. A title about money or trading would read like a message from this channel, and holiday, prayer and
# explicit titles don't belong on market news.
UNFIT = re.compile(r'\b(buy|sell|rich|cash|money|dollars?|gold|stocks?|trad(?:e|er|ing)|invest\w*|profits?|crash|bitcoin|crypto|casino|bets?|gambl\w*|'
                   r'christmas|xmas|santa|jingle|noel|halloween|easter|worship|prayer|gospel|hymns?|bhajan|quran|psalms?|'
                   r'explicit|sexy?|fuck\w*|shit\w*|bitch\w*|weed|drugs?|kill\w*|dead|death|suicid\w*|gun|war)\b', re.I)
SINGING = re.compile(r'\b(vocals? (?:mix|version)|feat\.?|ft\.?|karaoke|acapella|a cappella|lyrics?)\b', re.I)


def volume():
    try: return max(0, min(100, int(os.getenv('MUSIC_VOLUME') or VOLUME)))
    except ValueError: return VOLUME


def clean(value, limit):
    text = ''.join(ch for ch in ' '.join(str(value or '').split()) if ch.isprintable())
    return re.sub(r'[`<>\[\]|*#@]', '', text.replace('_', ' ').replace('::', ':'))[:limit]


def fits(track):
    """An international song without singing, by what Instagram says of it."""
    said = f"{track.get('title') or ''} {track.get('display_artist') or ''}"
    said = ''.join(ch for ch in unicodedata.normalize('NFKD', said) if not unicodedata.combining(ch))
    latin = all(not ch.isalpha() or unicodedata.name(ch, '').startswith('LATIN') for ch in said)   # regional songs often have Indian letters
    length = track.get('duration_in_ms')
    return latin and not (REGIONAL.search(said) or UNFIT.search(said) or SINGING.search(said)) and not (isinstance(length, (int, float)) and length < 40000)


def instrumental(track): return bool(re.search(r'instrumental|no vocals?\b|\bbeats?\b|lo-?fi|ambient|piano|background', str(track.get('title') or ''), re.I))


def loudness(url):
    """(the first 1.5 seconds, the first 30) in dB, or None when the preview can't be heard."""
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg or not re.fullmatch(r'https://[\w.-]+/\S+', str(url or '')): return None
    try:
        import requests
        with tempfile.TemporaryDirectory() as folder, requests.get(url, stream=True, timeout=20) as r:
            if r.status_code != 200: return None
            path, size = os.path.join(folder, 'preview'), 0
            with open(path, 'wb') as f:
                for part in r.iter_content(65536):
                    f.write(part); size += len(part)
                    if size > 8_000_000: break
            out = []
            for length in ('1.5', '30'):
                said = subprocess.run([ffmpeg, '-hide_banner', '-nostats', '-t', length, '-i', path, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True, timeout=60).stderr
                m = re.search(r'mean_volume:\s*(-?[\d.]+|-inf) dB', said)
                if not m: return None
                out.append(-120. if m[1] == '-inf' else float(m[1]))
            return tuple(out)
    except Exception: return None


def late(levels): return levels is not None and (levels[0] < -45 or levels[0] < levels[1] - 14)   # calm songs start softly; only a nearly silent start is skipped


def searches():
    """The styles in a different order for each half day, or the owner's own search (MUSIC_QUERY)."""
    own = clean(os.getenv('MUSIC_QUERY'), 60)
    if own: return [own]
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    turn = (now.toordinal() * 5 + (now.hour >= 16)) % len(STYLES)
    return (STYLES[turn:] + STYLES[:turn])[:SEARCHES]


def pick(graph, token, account, published, hear=loudness, log=print):
    """{'audio_id', 'title', 'artist'} for a song not used lately, or {'none': why}. graph is reel.graph."""
    if os.getenv('IG_MUSIC', 'on').strip().lower() in ('off', 'false', 'no', '0'): return {'none': 'music is switched off (IG_MUSIC)'}
    used = {str((p.get('music') or {}).get('audio_id')) for p in published[-RECENT:]}
    found, seen, refused, unfit, quiet = [], set(), [], 0, 0
    asked = searches()
    for search in asked:
        try: data = graph('GET', 'ig_audio', token, {'audio_type': 'music', 'user_id': account, 'search_query': search})
        except (RuntimeError, ValueError) as e: refused.append(clean(e, 90)); continue
        rows = (data.get('audio') or data.get('data') or []) if isinstance(data, dict) else []
        rows = [t for t in rows if isinstance(t, dict)] if isinstance(rows, list) else []
        log(f'Songs for {search}: {len(rows)}, such as ' + '; '.join(clean(t.get('title'), 40) + ' by ' + clean(t.get('display_artist'), 25) for t in rows[:3]))
        for t in rows:
            song = str(t.get('audio_id') or t.get('id') or '')
            if not re.fullmatch(r'\d{5,30}', song) or song in used or song in seen: continue
            seen.add(song)
            if not fits(t): unfit += 1; continue
            found.append((song, t))
    if not found: return {'none': f'the song search was refused ({refused[0]})' if len(refused) == len(asked) else f'no song fits ({unfit} left out)'}
    found.sort(key=lambda x: not instrumental(x[1]))   # songs that say they have no singing come first
    for song, t in found[:10]:
        if late(hear(t.get('download_url'))): quiet += 1; continue
        log(f'Songs left out: {unfit} that don\'t fit, {quiet} with a silent start')
        return {'audio_id': song, 'title': clean(t.get('title'), 80) or 'Untitled', 'artist': clean(t.get('display_artist'), 60)}
    return {'none': f'every song that fits starts in silence ({quiet})'}


def configuration(song): return json.dumps({'audio_id': song['audio_id'], 'audio_volume': volume(), 'video_volume': 100})


def describe(song): return f"“{song['title']}”" + (f" by {song['artist']}" if song.get('artist') else '')
