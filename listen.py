"""Listens to the finished voice and checks it against the script, to the last word.

A small offline speech recogniser (Whisper tiny.en through sherpa-onnx; no account or key) writes down what it hears,
and that is compared with the narration. It mishears names, so the comparison is loose about spelling but not about
missing words: a voice that stops early, skips a line or runs on after the script is refused.
"""

import difflib
import os
import re
import subprocess
from pathlib import Path

import numpy as np

import align

MODEL = Path(os.getenv('LISTEN_MODEL', '/tmp/listen/sherpa-onnx-whisper-tiny.en'))
RATE = 16000


def load(audio):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', str(audio), '-vn', '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def levels(x):
    """Loudness of each 20 ms, in decibels."""
    n = RATE // 50
    return 20 * np.log10(np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)) + 1e-6)


def pieces(x):
    """The recogniser takes under 30 s at a time, so cut at the quietest moment."""
    out, at = [], 0
    while len(x) - at > 26 * RATE:
        db = levels(x[at + 12 * RATE:at + 26 * RATE])
        cut = at + 12 * RATE + int((np.convolve(db, np.ones(15) / 15, 'valid').argmin() + 7) * RATE / 50)
        out.append(x[at:cut]); at = cut
    return out + [x[at:]]


def recogniser():
    try:
        import sherpa_onnx
        base = str(MODEL / 'tiny.en')
        if not Path(base + '-tokens.txt').exists(): return None
        r = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=base + '-encoder.int8.onnx', decoder=base + '-decoder.int8.onnx',
                                                       tokens=base + '-tokens.txt', num_threads=2)
    except Exception as e:
        print('The recogniser did not start:', type(e).__name__)
        return None

    def hear(x):
        s = r.create_stream(); s.accept_waveform(RATE, x); r.decode_stream(s)
        return s.result.text.strip()
    return hear


def letters(text):
    """Only the sounds: numbers as said, no spaces or marks, so 'tracks there' and 'trackstay' can be compared."""
    text = re.sub(r'\d[\d,]*(?:\.\d+)?', lambda m: ' ' + ' '.join(align.say_digits(m.group().rstrip(','))) + ' ', text.lower())
    return re.sub(r'[^a-z]', '', re.sub(r'\brs\b\.?|₹', ' rupees ', text.replace('%', ' percent ')))


def skipped(want, got):
    """The longest run of the script that has no counterpart in what was heard, in letters."""
    worst, a, b = '', 0, 0
    for m in difflib.SequenceMatcher(None, want, got, autojunk=False).get_matching_blocks():
        if m.size < 4 and m.size: continue
        if (m.a - a) - (m.b - b) > len(worst): worst = want[a:a + (m.a - a) - (m.b - b)]
        a, b = m.a + m.size, m.b + m.size
    return worst


def near(want, got):
    """How alike the end of one run of letters is to another."""
    return max((difflib.SequenceMatcher(None, want, got[-max(1, len(want) + k):], autojunk=False).ratio() for k in (-6, -3, -1, 0, 1, 3, 6)), default=0)


def ends_alike(script, heard):
    """Is the end of the script the end of what was heard? Names are misheard, so near is enough."""
    return near(letters(script)[-24:], letters(heard)) >= .7


def last_word_heard(script, heard):
    want = letters(script.split()[-1])
    return near(want, letters(heard)) >= .6


def ends_exactly(script, heard):
    """Was the very last word heard whole? "Advi" for "advice" is not enough."""
    return letters(heard).endswith(letters(script.split()[-1]))


def stops_dead(x):
    """A finished reading dies away; one that was cut off is still loud in its last moment."""
    db = levels(x)
    return db[-2:].mean() > np.percentile(db, 75) - 22


def last_sound(audio):
    """When the voice falls silent for good, in seconds. Drafts made before 31 December 2026 have a quiet tune, which stays well below this level."""
    db = levels(load(audio))
    return (np.nonzero(db > np.percentile(db, 75) - 22)[0][-1] + 1) / 50


def check(audio, script, words=None):
    """(problem or '', how it was checked). audio is a voice or a finished video; words are the aligned word times, if any."""
    x = load(audio); hear = recogniser()
    abrupt = stops_dead(x)   # a voice file may stop right on its last sound, as "advice" does, so listening decides
    if hear is None and abrupt: return 'the sound is cut off while the voice is still speaking', 'by its loudness at the end'
    if hear is None:
        return ('', 'by lining the script up with the sound') if words else ('it could not be checked', 'not checked')
    heard = ' '.join(hear(p) for p in pieces(x))
    for seconds in (9, 6):   # the recogniser sometimes stumbles on a long piece, so it listens to the end again alone
        if ends_alike(script, heard) and last_word_heard(script, heard): break
        again = hear(x[-seconds * RATE:])
        if ends_alike(script, again): heard += ' ... ' + again
    if abrupt and not ends_exactly(script, heard) and not ends_exactly(script, hear(x[-4 * RATE:])):
        return f'the sound stops abruptly and its last word was heard as "{heard[-20:]}"', 'by listening'
    if not ends_alike(script, heard): return f'it ends "{heard[-60:]}"', 'by listening'
    want, got = letters(script), letters(heard.split(' ... ')[0])
    whole = difflib.SequenceMatcher(None, want, got, autojunk=False).ratio() if got else 0
    if whole < .85: return f'only {whole:.0%} of the script was heard', 'by listening'
    if len(skipped(want, got)) > 14: return f'words are missing near "{skipped(want, got)[:40]}"', 'by listening'
    if len(more := skipped(got, want)) > 22: return f'it says something twice, or not in the script, near "{more[:40]}"', 'by listening'   # a voice model once read the last line twice
    if not words and not last_word_heard(script, heard): return f'its last word, "{script.split()[-1]}", was not heard', 'by listening'
    return '', f'by listening, {whole:.0%} alike, ending "... {heard[-80:]}"'


if __name__ == '__main__':   # python listen.py video.mp4: what a finished or posted video says at its end
    import sys
    x, hear = load(sys.argv[1]), recogniser()
    print(f'::notice::Length {len(x) / RATE:.1f} s; the voice falls silent at {last_sound(sys.argv[1]):.1f} s.')
    if hear: print(f'::notice::First words: {hear(x[:4 * RATE])[:80]} ... Last words: {hear(x[-9 * RATE:])[-160:]}')
