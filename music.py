"""A soft international instrumental from Instagram's own library, under the voice (from AI Lingo's music.py, with calmer songs).

Instagram adds the song itself when the Reel is posted, at the volume asked for, and names it on the Reel. The song is never in the
video file, so the draft, its checks and its approval stay the same, and a draft is heard without it. A song never stops a post: if
none is found, or Instagram refuses it, the Reel goes up without one.
https://developers.facebook.com/docs/instagram-platform/content-publishing/audio-api/
"""
import datetime as dt, json, os, re, shutil, subprocess, tempfile, unicodedata

RECENT = 10      # the songs of this many last Reels are not used again
VOLUME = 30      # of 100; the voice stays at 100, as the owner chose for AI Lingo
# Calm styles that suit a market news voice, the calmest first. Songs come from searches, not from the trending list, because for an
# Indian account that list is mostly regional music.
CALM = ['soft piano instrumental', 'ambient instrumental', 'calm acoustic instrumental', 'cinematic ambient instrumental',
        'lofi instrumental', 'corporate background instrumental']
MORE = ['chill electronic instrumental', 'soft synth instrumental', 'jazz lounge instrumental', 'chillhop instrumental']

REGIONAL = re.compile(r'\b(hindi|punjabi|bollywood|bhojpuri|haryanvi|tamil|telugu|kannada|malayalam|marathi|bengali|gujarati|rajasthani|'
                      r'desi|garba|bhangra|sitar|tabla|raa?ga?|from\s+["“])', re.I)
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


def instrumental(track):
    """Only a title that says so is known to have no singing. Words under the voice would make it hard to follow."""
    return bool(re.search(r'\binstrumental\b|\bno vocals?\b|\bpiano\b', str(track.get('title') or ''), re.I))


def listen(url):
    """What the song's own preview sounds like, or None when it can't be heard: how loud its first 1.5 seconds and its first 40 are, in
    dB, and how hard its beats hit (the strongest jumps in its spectrum; singing and drums both raise it)."""
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg or not re.fullmatch(r'https://[\w.-]+/\S+', str(url or '')): return None
    try:
        import numpy as np, requests
        with tempfile.TemporaryDirectory() as folder, requests.get(url, stream=True, timeout=20) as r:
            if r.status_code != 200: return None
            path, size = os.path.join(folder, 'preview'), 0
            with open(path, 'wb') as f:
                for part in r.iter_content(65536):
                    f.write(part); size += len(part)
                    if size > 12_000_000: break
            raw = subprocess.run([ffmpeg, '-v', 'error', '-t', '40', '-i', path, '-ac', '1', '-ar', '22050', '-f', 's16le', '-'], capture_output=True, timeout=60).stdout
        x = np.frombuffer(raw, np.int16) / 32768
        if len(x) < 22050 * 10: return None
        db = lambda y: float(20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-6))
        spectrum = np.log1p(100 * np.array([np.abs(np.fft.rfft(x[i:i + 1024] * np.hanning(1024))) for i in range(0, len(x) - 1024, 512)]))
        jumps = np.maximum(0, np.diff(spectrum, axis=0)).mean(1)
        return {'start': db(x[:33075]), 'whole': db(x), 'beat': float(np.percentile(jumps, 95))}
    except Exception: return None


def soft(track, heard):
    """Calm enough for a news voice and still heard at 30 of 100. The limits come from listening to 60 songs this account was offered on
    30 December 2026. A song that can't be heard first is used only when its title says it has no singing."""
    if heard is None: return instrumental(track)
    return heard['beat'] <= .45 and heard['whole'] >= -26 and heard['start'] >= max(-45, heard['whole'] - 14)


def searches():
    """The calm styles, starting from another one each half day, then the livelier ones; or the owner's own search (MUSIC_QUERY)."""
    own = clean(os.getenv('MUSIC_QUERY'), 60)
    if own: return [own]
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    turn = (now.toordinal() + 3 * (now.hour >= 16)) % len(CALM)
    return CALM[turn:] + CALM[:turn] + MORE


def search(graph, token, account, words):
    """The songs Instagram offers this account for these words. It adds nothing to anything."""
    data = graph('GET', 'ig_audio', token, {'audio_type': 'music', 'user_id': account, 'search_query': words})
    rows = (data.get('audio') or data.get('data') or []) if isinstance(data, dict) else []
    return [t for t in rows if isinstance(t, dict)] if isinstance(rows, list) else []


def pick(graph, token, account, published, hear=listen, log=print):
    """{'audio_id', 'title', 'artist'} for a song not used lately, or {'none': why}. graph is reel.graph."""
    if os.getenv('IG_MUSIC', 'on').strip().lower() in ('off', 'false', 'no', '0'): return {'none': 'music is switched off (IG_MUSIC)'}
    used = {str((p.get('music') or {}).get('audio_id')) for p in published[-RECENT:]}
    seen, refused, unfit, loud, heard = set(), [], 0, 0, 0
    asked = searches()
    for words in asked:
        try: rows = search(graph, token, account, words)
        except (RuntimeError, ValueError) as e: refused.append(clean(e, 90)); continue
        log(f'Songs for {words}: {len(rows)}, such as ' + '; '.join(clean(t.get('title'), 40) + ' by ' + clean(t.get('display_artist'), 25) for t in rows[:3]))
        for t in rows:
            song = str(t.get('audio_id') or t.get('id') or '')
            if not re.fullmatch(r'\d{5,30}', song) or song in used or song in seen: continue
            seen.add(song)
            if not fits(t): unfit += 1; continue
            if heard >= 40: continue
            heard += 1
            if not soft(t, hear(t.get('download_url'))): loud += 1; continue
            log(f"Songs left out: {unfit} that don't fit, {loud} too lively, too quiet or perhaps sung")
            return {'audio_id': song, 'title': clean(t.get('title'), 80) or 'Untitled', 'artist': clean(t.get('display_artist'), 60)}
    if len(refused) == len(asked): return {'none': f'the song search was refused ({refused[0]})'}
    return {'none': f'no song fits ({unfit} by name, {loud} by sound)'}


def configuration(song): return json.dumps({'audio_id': song['audio_id'], 'audio_volume': volume(), 'video_volume': 100})


def describe(song): return f"“{song['title']}”" + (f" by {song['artist']}" if song.get('artist') else '')
