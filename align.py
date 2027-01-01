"""When each narrated word is spoken, for captions that light up word by word.

The narration's text is known, so PocketSphinx aligns it with the voice track (forced alignment). It is a small
offline recogniser installed from PyPI with its English model: no account, key or download at run time. If it is
missing or the alignment fails, the timings are estimated from the pauses in the voice instead, as before.
"""

import re
import subprocess
import tempfile
import wave
from pathlib import Path

LETTERS = {'a': 'EY', 'b': 'B IY', 'c': 'S IY', 'd': 'D IY', 'e': 'IY', 'f': 'EH F', 'g': 'JH IY', 'h': 'EY CH',
           'i': 'AY', 'j': 'JH EY', 'k': 'K EY', 'l': 'EH L', 'm': 'EH M', 'n': 'EH N', 'o': 'OW', 'p': 'P IY',
           'q': 'K Y UW', 'r': 'AA R', 's': 'EH S', 't': 'T IY', 'u': 'Y UW', 'v': 'V IY', 'w': 'D AH B AH L Y UW',
           'x': 'EH K S', 'y': 'W AY', 'z': 'Z IY'}
# Rough spelling-to-sound rules for names the dictionary lacks. Alignment only needs a plausible length and shape.
SOUNDS = [('tion', 'SH AH N'), ('sion', 'ZH AH N'), ('ight', 'AY T'), ('ch', 'CH'), ('sh', 'SH'), ('th', 'TH'),
          ('ph', 'F'), ('ng', 'NG'), ('ck', 'K'), ('qu', 'K W'), ('ee', 'IY'), ('ea', 'IY'), ('oo', 'UW'),
          ('ai', 'EY'), ('ay', 'EY'), ('ou', 'AW'), ('ow', 'OW'), ('oa', 'OW'), ('oi', 'OY'), ('au', 'AO'),
          ('er', 'ER'), ('ar', 'AA R'), ('or', 'AO R'), ('a', 'AE'), ('b', 'B'), ('c', 'K'), ('d', 'D'), ('e', 'EH'),
          ('f', 'F'), ('g', 'G'), ('h', 'HH'), ('i', 'IH'), ('j', 'JH'), ('k', 'K'), ('l', 'L'), ('m', 'M'),
          ('n', 'N'), ('o', 'AA'), ('p', 'P'), ('q', 'K'), ('r', 'R'), ('s', 'S'), ('t', 'T'), ('u', 'AH'),
          ('v', 'V'), ('w', 'W'), ('x', 'K S'), ('y', 'IY'), ('z', 'Z')]
ONES = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen '
        'seventeen eighteen nineteen').split()
TENS = '_ _ twenty thirty forty fifty sixty seventy eighty ninety'.split()


def say_number(n):
    if n < 20: return [ONES[n]]
    if n < 100: return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000: return [ONES[n // 100], 'hundred'] + (say_number(n % 100) if n % 100 else [])
    for size, name in ((10**9, 'billion'), (10**6, 'million'), (1000, 'thousand')):
        if n >= size:
            return say_number(n // size) + [name] + (say_number(n % size) if n % size else [])
    return [ONES[int(d)] for d in str(n)]


def say_digits(text):
    # 2026 is said "twenty twenty-six"; other whole numbers and decimals as usual.
    if re.fullmatch(r'(19|20)\d\d', text):
        n = int(text)
        if 2000 <= n <= 2009: return ['two', 'thousand'] + ([ONES[n % 10]] if n % 10 else [])
        hi, lo = divmod(n, 100)
        return say_number(hi) + (say_number(lo) if lo >= 10 else (['oh', ONES[lo]] if lo else ['hundred']))
    whole, _, part = text.replace(',', '').partition('.')
    words = say_number(int(whole)) if whole.isdigit() and len(whole) < 13 else [ONES[int(d)] for d in whole if d.isdigit()]
    if part: words += ['point'] + [ONES[int(d)] for d in part if d.isdigit()]
    return words


def weight(word):
    # About how long a word takes to say: its syllables, a letter each for an acronym, more for a number.
    text = re.sub(r"[^A-Za-z0-9]", '', word)
    if not text: return .2
    if re.fullmatch(r'\d[\d.,]*', text): return 1.2 * len(say_digits(text))
    if re.fullmatch(r'[A-Z]{2,6}s?', text): return 1.1 * len(text.rstrip('s'))
    return .35 + max(1, len(re.findall(r'[aeiouy]+', text.lower()))) - .3 * text.lower().endswith('e')


def g2p(word):
    out, w = [], word.lower()
    if len(w) > 3 and w.endswith('e') and not w.endswith('ee'): w = w[:-1]
    while w:
        for letters, phones in SOUNDS:
            if w.startswith(letters):
                out.append(phones); w = w[len(letters):]; break
        else:
            w = w[1:]
    return ' '.join(out) or 'AH'


class Speller:
    """Turns each written word into dictionary words (adding rough entries for unknown names)."""

    def __init__(self, decoder):
        self.d, self.added = decoder, {}

    def known(self, w):
        return self.d.lookup_word(w) is not None

    def add(self, phones):
        name = self.added.setdefault(phones, f'zzword{len(self.added)}')
        if not self.known(name): self.d.add_word(name, phones, True)
        return name

    def letters(self, text):
        return [self.add(' '.join(LETTERS[c] for c in text.lower() if c in LETTERS))] if text else []

    def part(self, text):
        low = text.lower()
        if not text: return []
        if re.fullmatch(r'\d[\d.,]*', text): return [w for w in say_digits(text) if self.known(w)]
        if self.known(low): return [low]
        if low.endswith("'s") and self.known(low[:-2]): return [low[:-2]]
        if re.fullmatch(r"[A-Z]{2,6}s?", text): return self.letters(text.rstrip('s'))
        # ChatGPT -> chat + GPT; GPT5 -> GPT + 5
        pieces = re.findall(r'[A-Z]{2,}(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|[A-Z]+|\d+', text)
        if len(pieces) > 1: return [w for p in pieces for w in self.part(p)]
        return [self.add(g2p(low))]

    def words(self, word):
        text = word.replace('’', "'").replace('‘', "'")
        out = []
        for chunk in re.split(r"[-–—/]+", text):
            chunk = re.sub(r"^[^\w$%]+|[^\w%']+$", '', chunk)
            if not chunk: continue
            money = chunk.startswith('$')
            percent = chunk.endswith('%')
            chunk = chunk.strip('$%')
            out += self.part(chunk.strip("'"))
            if percent and self.known('percent'): out.append('percent')
            if money and self.known('dollars'): out.append('dollars')
        return out


PAD = .5


def mono16k(audio):
    tmp = Path(tempfile.mkdtemp()) / 'voice16k.wav'
    # Half a second of room tone either side and faint noise throughout: dead silence or a clipped last word stops the alignment.
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(audio), '-f', 'lavfi', '-i', 'anoisesrc=a=0.0012:c=pink:r=16000',
                    '-filter_complex', f'[0:a]aresample=16000,aformat=channel_layouts=mono,adelay={int(PAD * 1000)},apad=pad_dur={PAD}[v];'
                    '[v][1:a]amix=inputs=2:duration=first:normalize=0[a]', '-map', '[a]', '-ac', '1', '-ar', '16000',
                    '-c:a', 'pcm_s16le', str(tmp)], check=True)
    return tmp


def money_last(spoken, words):
    """"$700 billion" is read "seven hundred billion dollars": the word "dollars" moves behind the billion."""
    for i, w in enumerate(words[:-1]):
        if '$' in w and spoken[i][-1:] == ['dollars'] and re.match(r'(?:thousand|lakh|crore|million|billion|trillion)\b', words[i + 1].lower()): spoken[i + 1] = spoken[i + 1] + [spoken[i].pop()]
    return spoken


def sphinx(audio, words):
    """Forced alignment of the narration with the voice. Returns [(start, end)] per word, or None."""
    try:
        from pocketsphinx import Decoder
    except ImportError:
        return None
    try:
        decoder = Decoder(samprate=16000, bestpath=False, loglevel='FATAL')
        speller = Speller(decoder)
        spoken = money_last([speller.words(w) for w in words], words)
        flat = [w for ws in spoken for w in ws]
        if len(flat) < max(3, len(words) // 2): return None
        decoder.set_align_text(' '.join(flat))
        path = mono16k(audio)
        with wave.open(str(path)) as f: pcm = f.readframes(f.getnframes())
        path.unlink(missing_ok=True)
        decoder.start_utt(); decoder.process_raw(pcm, full_utt=True); decoder.end_utt()
        segs = [(re.sub(r'\(\d+\)$', '', s.word), max(0., s.start_frame / 100 - PAD), max(0., (s.end_frame + 1) / 100 - PAD))
                for s in (decoder.seg() if decoder.hyp() is not None else [])]
    except Exception as e:
        print('Word alignment failed:', type(e).__name__)
        return None
    segs = [s for s in segs if not s[0].startswith(('<', '[', '+'))]
    if [s[0] for s in segs] != flat:
        same = next((i for i, (x, y) in enumerate(zip([s[0] for s in segs], flat)) if x != y), min(len(segs), len(flat)))
        print(f'Word alignment did not fit the voice ({same} of {len(flat)} words matched); estimating instead.')
        return None
    times, k, last = [], 0, 0.0
    for ws in spoken:
        if ws:
            start, end = segs[k][1], segs[k + len(ws) - 1][2]
            k += len(ws)
        else:
            start = end = last
        times.append((start, end)); last = end
    return times


def silences(audio, noise='-38dB', least=.12):
    out = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(audio), '-af',
                          f'silencedetect=noise={noise}:d={least}', '-f', 'null', '-'],
                         capture_output=True, text=True, check=True).stderr
    starts = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', out)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', out)]
    return [(max(0., s), e) for s, e in zip(starts, ends + [float('inf')] * (len(starts) - len(ends)))]


def estimate(audio, words, seconds):
    """Spread the words over the stretches of speech between pauses, placing pauses at punctuation where it fits."""
    quiet = silences(audio) if audio else []
    speech, t = [], 0.
    for s, e in quiet:
        if s - t > .1: speech.append((t, s))
        t = max(t, min(e, seconds))
    if seconds - t > .1: speech.append((t, seconds))
    speech = speech or [(0., seconds)]
    w = [weight(x) for x in words]
    n, m = len(words), len(speech)
    if m > n:  # More stretches than words: merge the shortest gaps.
        while len(speech) > n:
            k = min(range(len(speech) - 1), key=lambda j: speech[j + 1][0] - speech[j][1])
            speech[k:k + 2] = [(speech[k][0], speech[k + 1][1])]
        m = len(speech)
    total_w, total_d = sum(w), sum(e - s for s, e in speech)
    prefix = [0.]
    for x in w: prefix.append(prefix[-1] + x)
    stop = [bool(re.search(r'[.,;:!?…—–]$', x)) for x in words]
    inf = float('inf')
    best = [[inf] * (n + 1) for _ in range(m + 1)]; back = [[0] * (n + 1) for _ in range(m + 1)]
    best[0][0] = 0.
    for k in range(1, m + 1):
        d = speech[k - 1][1] - speech[k - 1][0]
        for j in range(k, n - (m - k) + 1):
            edge = 0. if k == m else (-.15 if stop[j - 1] else .12)
            for i in range(k - 1, j):
                if best[k - 1][i] == inf: continue
                want = (prefix[j] - prefix[i]) / total_w * total_d
                cost = best[k - 1][i] + (want - d) ** 2 / (d + .3) + edge
                if cost < best[k][j]: best[k][j], back[k][j] = cost, i
    bounds, j = [], n
    for k in range(m, 0, -1):
        i = back[k][j]; bounds.append((i, j)); j = i
    times = [None] * n
    for (i, j), (s, e) in zip(reversed(bounds), speech):
        span = prefix[j] - prefix[i] or 1
        for x in range(i, j):
            times[x] = (s + (e - s) * (prefix[x] - prefix[i]) / span, s + (e - s) * (prefix[x + 1] - prefix[i]) / span)
    return times


def word_times(audio, scenes, seconds):
    """Every narrated word with its scene and timing: [{'text', 'scene', 'start', 'end'}], plus how it was timed."""
    words, scene_of = [], []
    for i, scene in enumerate(scenes):
        for w in scene['narration'].split():
            words.append(w); scene_of.append(i)
    if not words: return [], 'none'
    times, how = (sphinx(audio, words), 'aligned') if audio else (None, 'even')
    if times is None and audio:
        try:
            times, how = estimate(audio, words, seconds), 'estimated'
        except Exception as e:
            print('Word timing estimate failed:', type(e).__name__)
    if times is None:
        step = seconds / len(words)
        times, how = [(k * step, (k + 1) * step) for k in range(len(words))], 'even'
    out = []
    for w, i, (s, e) in zip(words, scene_of, times):
        s = min(max(0., s), seconds); e = min(max(s, e), seconds)
        out.append({'text': w, 'scene': i, 'start': s, 'end': e})
    for a, b in zip(out, out[1:]):  # Never overlapping, never backwards.
        if b['start'] < a['start']: b['start'] = a['start']
        if a['end'] > b['start']: a['end'] = b['start']
    return out, how


def scene_cuts(words, scenes, seconds):
    """Cut between scenes in the pause between one scene's last word and the next scene's first."""
    cuts = [0.]
    for i in range(1, len(scenes)):
        last = [w for w in words if w['scene'] == i - 1]
        first = [w for w in words if w['scene'] == i]
        if not last or not first: return None
        gap_start, gap_end = last[-1]['end'], first[0]['start']
        cut = gap_start + .6 * max(0., gap_end - gap_start)
        cut = min(max(cut, cuts[-1] + .5), seconds - .4)
        cuts.append(cut)
    return cuts + [seconds]

