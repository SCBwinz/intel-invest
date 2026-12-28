"""Draws an Intel Invest Reel at 1080x1920: a deep green ledger page, a headline, one cream card per scene (a chart of an official
figure, Money Flow's money in and out, one figure, bars, dates, a chain of steps or a short list), the source and date of what is
shown, and captions that follow the voice.

Everything is drawn here from the script and from the official points kept with it: no photos, logos or stock. Pillow, numpy and
ffmpeg only.
"""
import datetime as dt
import math
import re
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import rules
from align import scene_cuts, word_times
from money import SERIES
from sums import rupees

W, H, FPS = 1080, 1920, 30
FONT = Path(__file__).with_name('assets') / 'fonts' / 'AnekLatin.ttf'
PAGE, INK, CREAM, SAGE, GOLD = (12, 45, 40), (16, 42, 38), (249, 245, 234), (158, 188, 176), (244, 178, 62)
IN, OUT, GREY = (17, 130, 92), (203, 72, 44), (112, 124, 117)
CARD = (70, 690, 940, 580)   # x, y, width, height
S = 2                        # cards are drawn at twice their size, then reduced, for smooth edges


@lru_cache(maxsize=None)
def font(size, weight=750, width=96):
    f = ImageFont.truetype(str(FONT), int(size))
    f.set_variation_by_axes([weight, width] if f.get_variation_axes()[0]['maximum'] > 200 else [width, weight])
    return f


def ease(x):
    x = min(1., max(0., x))
    return 1 - (1 - x) ** 3


def mix(a, b, k):
    return tuple(int(round(x + (y - x) * k)) for x, y in zip(a, b))


def wrap(text, f, width):
    # A number stays on one line with what it counts: "30,684 crore", "27 January".
    text = re.sub(r'(?<=\d) (?=(?:crore|lakh|billion|trillion|percent|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*)\b)', '\u2007', ' '.join(str(text).split()))
    lines, line = [], ''
    for word in text.split(' '):
        trial = (line + ' ' + word).strip()
        if f.getlength(trial.replace('\u2007', ' ')) <= width or not line: line = trial
        else: lines.append(line); line = word
    return [x.replace('\u2007', ' ') for x in (lines + [line] if line else lines)]


def fit(text, width, size, least, lines, weight=750, axis=96):
    """The largest font at which the text fits in that many lines."""
    while size > least:
        f = font(size, weight, axis); rows = wrap(text, f, width)
        if len(rows) <= lines and max((f.getlength(r) for r in rows), default=0) <= width: break
        size -= 2
    return font(size, weight, axis)


# ---------- The page: ruled like a ledger. No made-up chart line, because on this channel a line means data ----------

def ledger():
    w, h = W + 160, H + 160
    y = np.linspace(0, 1, h)[:, None]
    base = np.array(PAGE, float)[None, :] * (1 - .28 * y) + np.array((8, 26, 26), float)[None, :] * .28 * y
    img = Image.fromarray(np.repeat(base[:, None, :], w, 1).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for yy in range(40, h, 64): d.line([(0, yy), (w, yy)], fill=mix(PAGE, SAGE, .11), width=2)
    return img


# ---------- Cards ----------

class Card:
    """A cream card drawn in its own coordinates (940 by 580), at twice the size."""

    def __init__(self, visual, data, seconds):
        self.v, self.data, self.seconds = visual, data or {}, max(1.5, seconds)
        self.w, self.h = CARD[2], CARD[3]
        self.draw_kind = getattr(self, 'draw_' + visual['type'])

    def image(self, t):
        self.img = Image.new('RGB', (self.w * S, self.h * S), CREAM)
        self.d = ImageDraw.Draw(self.img)
        self.draw_kind(t)
        return self.img.resize((self.w, self.h), Image.LANCZOS)

    # helpers in card coordinates
    def text(self, x, y, text, size, weight=600, fill=INK, anchor='la', axis=96):
        self.d.text((x * S, y * S), str(text), font=font(size * S, weight, axis), fill=fill, anchor=anchor)

    def width(self, text, size, weight=600, axis=96):
        return font(size * S, weight, axis).getlength(str(text)) / S

    def dot(self, x, y, r, fill, outline=None, width=0):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill, outline=outline, width=int(width * S))

    def line(self, points, fill, width):
        if len(points) < 2: return
        self.d.line([(x * S, y * S) for x, y in points], fill=fill, width=int(width * S), joint='curve')
        for x, y in (points[0], points[-1]): self.dot(x, y, width / 2, fill)

    def box(self, x0, y0, x1, y1, r, fill, outline=None, width=0):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill, outline=outline, width=int(width * S))

    def sign(self, cx, cy, size, way, fill):
        """A plus for money in, a minus for money out, a dot for no clear direction."""
        if way not in ('in', 'out'): self.dot(cx, cy, size * .13, fill); return
        self.box(cx - size / 2, cy - size * .11, cx + size / 2, cy + size * .11, 2, fill)
        if way == 'in': self.box(cx - size * .11, cy - size / 2, cx + size * .11, cy + size / 2, 2, fill)

    def arrow(self, cx, cy, size, fill):
        pts = [(-.16, -.5), (.16, -.5), (.16, .02), (.42, .02), (0, .5), (-.42, .02), (-.16, .02)]
        self.d.polygon([((cx + x * size) * S, (cy + y * size) * S) for x, y in pts], fill=fill)

    def due(self, i, n):
        """When the i-th of n parts appears: spread over the first part of the scene."""
        return .25 + i * min(1.2, max(.25, (self.seconds - 1.8) / max(1, n)))

    def draw_line(self, t):
        key = self.v['series']; _, name, _, unit, places = SERIES[key]
        pts = [(dt.date.fromisoformat(d), v) for d, v in self.data['figures'][key]][-self.v['days']:]
        mark = self.v.get('mark')
        lo, hi = min(v for _, v in pts), max(v for _, v in pts)
        if mark is not None: lo, hi = min(lo, mark), max(hi, mark)
        pad = (hi - lo or 1) * .16; lo, hi = lo - pad, hi + pad
        left, right, top, bottom = 56, self.w - 196, 140, self.h - 96
        span = (pts[-1][0] - pts[0][0]).days or 1

        def at(d, v): return left + (right - left) * (d - pts[0][0]).days / span, bottom - (bottom - top) * (v - lo) / (hi - lo)
        self.text(56, 46, name, 38, 750, INK, 'la')
        self.text(56, 92, 'Official daily figure', 26, 500, GREY, 'la')
        for k in range(4):
            y = top + (bottom - top) * k / 3; self.d.line([(left * S, y * S), (right * S, y * S)], fill=mix(CREAM, INK, .09), width=S)
        if mark is not None:
            y = at(pts[0][0], mark)[1]
            for x in range(int(left), int(right), 22): self.d.line([(x * S, y * S), ((x + 12) * S, y * S)], fill=OUT, width=3 * S)
            self.text(right, y + 30, f'{mark:g}{unit}', 28, 700, OUT, 'rs')
        line, k = [at(*p) for p in pts], ease((t - .15) / min(2.4, self.seconds * .55))
        lengths = [math.dist(a, b) for a, b in zip(line, line[1:])]; grown, shown = sum(lengths) * k, [line[0]]
        for a, b, n in zip(line, line[1:], lengths):
            if grown <= 0: break
            q = min(1, grown / n) if n else 1
            shown.append((a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q)); grown -= n
        if len(shown) > 1:
            self.line(shown, IN, 10)   # no fill under it: the axis doesn't start at zero, and a filled area would exaggerate the move
        x, y = shown[-1]; pulse = (t * .6) % 1
        if k >= 1: self.dot(x, y, 14 + 20 * pulse, None, mix(IN, CREAM, .3 + .7 * pulse), 3)
        self.dot(x, y, 13, IN); self.dot(x, y, 6, CREAM)
        if k > .55:   # the newest value, whole: a counting number would put wrong figures on screen on the way
            c = mix(CREAM, IN, ease((k - .55) / .45))
            self.text(right + 26, max(y, top + 30) + 6, f'{pts[-1][1]:.{places}f}{unit}', 56 if places else 60, 800, c, 'ls', 88)
            self.text(right + 26, max(y, top + 30) + 42, f'{pts[-1][0].day} {pts[-1][0]:%b}', 28, 600, GREY, 'ls')
        first = line[0][1] + (44 if len(line) > 2 and line[1][1] < line[0][1] else -20)   # the first value too, so that the scale is plain
        self.text(left - 4, first, f'{pts[0][1]:.{places}f}{unit}', 28, 650, GREY, 'ls')
        self.text(left, bottom + 40, f'{pts[0][0].day} {pts[0][0]:%b}', 26, 600, GREY, 'ls')
        self.text(right, bottom + 40, f'{pts[-1][0].day} {pts[-1][0]:%b %Y}', 26, 600, GREY, 'rs')

    def draw_flow(self, t):
        found = {r['name']: r for r in self.data['flow']}; rows = [found[n] for n in self.v['rows']]; n = len(rows)
        if n == 1: return self.one_flow(rows[0], t)
        col = (self.w - 300, self.w - 118)
        self.text(56, 44, 'Money coming in or going out', 38, 750, INK, 'la'); self.text(56, 92, 'Read from price and trading volume', 26, 500, GREY, 'la')
        for x, w in zip(col, ('Week', 'Month')): self.text(x, 92, w, 28, 650, GREY, 'ma')
        top = 144; gap = min(150, (self.h - top - 30) / n); top += (self.h - top - 30 - gap * n) / 2
        for i, r in enumerate(rows):
            k, y = ease((t - self.due(i, n)) / .4), top + gap * (i + .5)
            self.d.line([(56 * S, (y - gap / 2) * S), ((self.w - 56) * S, (y - gap / 2) * S)], fill=mix(CREAM, INK, .13), width=2 * S)
            f = fit(r['name'], 500 * S, 44 * S, 30 * S, 2, 700); lines = wrap(r['name'], f, 500 * S)
            for j, row in enumerate(lines): self.d.text((56 * S, y * S + (j - (len(lines) - 1) / 2) * f.size * 1.08), row, font=f, fill=mix(CREAM, INK, .25 + .75 * k), anchor='lm')
            for j, (x, way) in enumerate(zip(col, (r['week'], r['month']))):
                q = ease((t - self.due(i, n) - .15 - .2 * j) / .4)
                if q <= 0: continue
                c = {'in': IN, 'out': OUT}.get(way, GREY)
                self.box(x - 74, y - 48, x + 74, y + 48, 18, mix(CREAM, c, .14 * q))
                self.sign(x - 40, y, 30, way, mix(CREAM, c, q))
                self.text(x + 20, y + 2, {'in': 'In', 'out': 'Out'}.get(way, 'Mixed'), 36 if way in ('in', 'out') else 30, 800, mix(CREAM, c, q), 'mm')

    def one_flow(self, r, t):
        """A single Money Flow row, large enough to fill the card: its week and its month side by side."""
        f = fit(r['name'], (self.w - 112) * S, 64 * S, 40 * S, 1, 800)
        self.d.text((56 * S, 78 * S), r['name'], font=f, fill=INK, anchor='lm'); self.text(56, 128, 'Money in or out, read from price and trading volume', 28, 500, GREY, 'la')
        wide, top, foot = (self.w - 112 - 32) / 2, 200, self.h - 48
        for j, (head, way) in enumerate((('Week', r['week']), ('Month', r['month']))):
            q, x = ease((t - .1 - .2 * j) / .4), 56 + j * (wide + 32)
            c = {'in': IN, 'out': OUT}.get(way, GREY)
            self.box(x, top, x + wide, foot, 24, mix(CREAM, c, .14 * q)); mid = (top + foot) / 2 + 26
            self.text(x + 32, top + 26, head, 36, 700, mix(CREAM, INK, .25 + .75 * q), 'la')
            if q <= 0: continue
            self.sign(x + 72, mid, 62, way, mix(CREAM, c, q)); self.text(x + 128, mid + 2, {'in': 'In', 'out': 'Out'}.get(way, 'Mixed'), 92 if way in ('in', 'out') else 60, 800, mix(CREAM, c, q), 'lm')

    def draw_number(self, t):
        # The figure is shown whole from the start: a counting number would put wrong figures on screen on the way.
        value, k = self.v['value'], ease((t - .1) / .5)
        f = fit(value, 820 * S, 200 * S, 80 * S, 1, 800, 88)
        self.d.text((60 * S, (292 + 40 * (1 - k)) * S), value, font=f, fill=mix(CREAM, IN, k), anchor='ls')
        self.box(62, 336, 62 + 816 * max(.02, ease((t - .3) / 1.6)), 347, 5, GOLD)
        lab = fit(self.v['label'], 820 * S, 50 * S, 34 * S, 2, 600)
        for i, row in enumerate(wrap(self.v['label'], lab, 820 * S)): self.d.text((60 * S, 384 * S + i * lab.size * 1.14), row, font=lab, fill=INK, anchor='la')

    def draw_bars(self, t):
        bars, n = self.v['bars'], len(self.v['bars'])
        top, unit = max(b['value'] for b in bars) or 1, self.v.get('unit', '')
        gap = min(190, (self.h - 80) / n); y0 = self.h / 2 - gap * n / 2; thick = min(72, gap - 74)
        for i, b in enumerate(bars):
            k = ease((t - .2 - i * .35) / 1.1); y = y0 + gap * i + (gap - 58 - thick) / 2
            best = b['label'] == self.v['highlight'] if self.v.get('highlight') else b['value'] == top
            self.text(60, y + 38, b['label'], 38, 650, INK, 'ls')
            self.box(60, y + 56, 690, y + 56 + thick, 12, mix(CREAM, INK, .07))
            self.box(60, y + 56, 60 + max(24, 630 * b['value'] / top * k), y + 56 + thick, 12, OUT if best else mix(IN, CREAM, .25))
            num = f'{b["value"]:.{0 if float(b["value"]).is_integer() else len(str(b["value"]).split(".")[1])}f}'
            if unit == '₹': num, tail = '₹' + rupees(b['value']), ''
            elif unit == '$': num, tail = '$' + num, ''
            else: tail = ('' if unit.startswith('%') or not unit else ' ') + unit
            self.text(716, y + 58 + thick / 2, num + tail, 58 if len(num + tail) < 7 else 46 if unit in ('₹', '$') else 36, 800, INK, 'lm')

    def draw_timeline(self, t):
        pts = self.v['points']; n = len(pts); big = {2: 1.35, 3: 1.15}.get(n, 1.)
        gap = min(230 if n == 2 else 170, (self.h - 150) / max(1, n - 1)); y0 = self.h / 2 - gap * (n - 1) / 2; x = 96
        reach = y0 + gap * (n - 1) * ease((t - .2) / (self.due(n - 1, n) + .2)) if n > 1 else y0
        self.line([(x, y0), (x, y0 + gap * (n - 1))], mix(CREAM, INK, .13), 8); self.line([(x, y0), (x, reach)], IN, 8)
        for i, p in enumerate(pts):
            k = ease((t - self.due(i, n)) / .4); y = y0 + gap * i
            if k <= 0: self.dot(x, y, 13, CREAM, mix(CREAM, INK, .2), 5); continue
            now = i == n - 1 or t < self.due(i + 1, n)
            self.dot(x, y, (16 + 8 * k * now) * big, GOLD if now else CREAM, IN, 6)
            self.text(x + 58 - 14 * (1 - k), y - 1, p['date'], 52 * big, 800, mix(CREAM, IN if now else INK, k), 'ls')
            f = fit(p['label'], (self.w - x - 100) * S, 36 * big * S, 24 * S, 1, 550)
            self.d.text(((x + 58 - 14 * (1 - k)) * S, (y + 42 * big) * S), p['label'], font=f, fill=mix(CREAM, GREY, k), anchor='ls')

    def draw_chain(self, t):
        steps, n = self.v['steps'], len(self.v['steps'])
        gap = min(176, (self.h - 60) / n); y0 = self.h / 2 - gap * n / 2; high = gap - 52
        for i, x in enumerate(steps):
            k = ease((t - self.due(i, n)) / .4); y = y0 + gap * (i + .5)
            if k <= 0: continue
            now = i == n - 1 or t < self.due(i + 1, n)
            self.box(60, y - high / 2, self.w - 60, y + high / 2, 20, mix(CREAM, GOLD if now else IN, (.38 if now else .15) * k))
            f = fit(x, 740 * S, 48 * S, 32 * S, 1, 700); self.d.text((96 * S, (y + 2) * S), x, font=f, fill=mix(CREAM, INK, k), anchor='lm')
            if i < n - 1: self.arrow(self.w / 2, y + gap / 2, 34, mix(CREAM, IN, ease((t - self.due(i, n) - .35) / .4)))

    def draw_points(self, t):
        items, n = self.v['items'], len(self.v['items'])
        gap = min(168, (self.h - 60) / n); y0 = self.h / 2 - gap * n / 2
        for i, x in enumerate(items):
            k = ease((t - self.due(i, n)) / .4); y = y0 + gap * (i + .5)
            self.box(50, y - gap / 2 + 12, self.w - 50, y + gap / 2 - 12, 22, mix(CREAM, IN, .1 * k))
            if k <= 0: continue
            self.box(82, y - 27, 136, y + 27, 14, mix(CREAM, IN, k)); self.text(109, y + 2, i + 1, 36, 800, CREAM, 'mm')
            f = fit(x, 680 * S, 46 * S, 30 * S, 2, 700); rows = wrap(x, f, 680 * S); step = f.size * 1.1
            for j, row in enumerate(rows):
                self.d.text(((172 - 16 * (1 - k)) * S, y * S + (j - (len(rows) - 1) / 2) * step), row, font=f, fill=mix(CREAM, INK, k), anchor='lm')

    def draw_trend(self, t):
        """Actual points joined by a solid line, then a published forecast as a dashed line and hollow dots in its own shaded part."""
        v = self.data['trends'][self.v['trend']]
        real, ahead = v['points'], v.get('forecast') or []
        cols = real + ahead; n = len(cols); left, right, top, bottom = 34, self.w - 34, 214 if ahead else 180, self.h - 92
        step = (right - left) / n
        lo, hi = min(p['value'] for p in cols), max(p['value'] for p in cols); pad = (hi - lo or 1) * .24; lo, hi = lo - pad, hi + pad * (1.75 if ahead else 1)
        at = [(left + step * (i + .5), bottom - (bottom - top) * (p['value'] - lo) / (hi - lo)) for i, p in enumerate(cols)]
        self.text(48, 40, v['title'], 40, 750, INK, 'la'); self.text(48, 90, v['note'], 27, 550, GREY, 'la')
        grow = ease((t - .15) / min(2.2, self.seconds * .4)); late = ease((t - min(2.6, self.seconds * .45)) / .7)
        if ahead and late > 0:
            x = left + step * len(real)
            self.box(x, 140, right + 10, self.h - 22, 18, mix(CREAM, GOLD, .24 * late))
            self.text((x + right + 10) / 2, 150, 'Forecast', 28, 780, mix(CREAM, INK, late), 'ma')
            self.text((x + right + 10) / 2, 181, v.get('whose', ''), 21, 600, mix(CREAM, GREY, late), 'ma', 88)
        for k in range(3):
            y = top + (bottom - top) * k / 2; self.d.line([(left * S, y * S), (right * S, y * S)], fill=mix(CREAM, INK, .08), width=S)
        path = [at[0]]
        for a, b in zip(at[:len(real)], at[1:len(real)]): path += [(b[0], a[1]), b] if v.get('steps') else [b]
        lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]; left_over, shown = sum(lengths) * grow, [path[0]]
        for a, b, m in zip(path, path[1:], lengths):
            if left_over <= 0: break
            q = min(1, left_over / m) if m else 1
            shown.append((a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q)); left_over -= m
        if ahead and late > 0:
            run = [at[len(real) - 1]] + at[len(real):]
            for a, b in zip(run, run[1:]):
                many = max(2, int(math.dist(a, b) / 20))
                for j in range(int(many * late)):
                    q, r = j / many, (j + .55) / many
                    self.d.line([((a[0] + (b[0] - a[0]) * z) * S, (a[1] + (b[1] - a[1]) * z) * S) for z in (q, r)], fill=OUT, width=6 * S)
        self.line(shown, IN, 10)
        for i, ((x, y), p) in enumerate(zip(at, cols)):
            forecast = i >= len(real); k = late if forecast else ease((shown[-1][0] - x + 8) / 16)
            self.text(x, bottom + 34, p['label'], 27, 600, mix(CREAM, GREY, max(k, .35)), 'ma')
            if k <= 0: continue
            newest = i == len(real) - 1; c = OUT if forecast else IN
            if forecast: self.dot(x, y, 13, CREAM, mix(CREAM, c, k), 5)
            else: self.dot(x, y, 14 if newest else 11, mix(CREAM, c, k))
            f = fit(p['shown'], (step - 8) * S, (42 if newest or forecast else 34) * S, 22 * S, 1, 800, 82)
            after = cols[i + 1]['value'] if i + 1 < n else p['value']
            # The label sits on the side the line doesn't use: under a point the line falls to, over one it climbs to.
            falling = i and cols[i - 1]['value'] > p['value'] > after and not v.get('steps')   # on the way down: over the point, to its right
            under = i and cols[i - 1]['value'] > p['value'] and not falling or (newest and after > p['value'] and not v.get('steps'))
            aside = newest and v.get('steps') and after > p['value']
            self.d.text(((x + 18 if aside else x - 12 if falling else x) * S, (y + 22 if under else y - 24) * S), p['shown'], font=f,
                        fill=mix(CREAM, c if newest or forecast else INK, k), anchor=('r' if aside else 'l' if falling else 'm') + ('a' if under else 's'))

    def draw_months(self, t):
        """Money in above the line, money out below it, one column a month."""
        v = self.data['trends'][self.v['trend']]; pts = v['points']; n = len(pts)
        left, right, top, bottom = 34, self.w - 34, 190, self.h - 84; step = (right - left) / n
        hi, lo = max(0, *(p['value'] for p in pts)), min(0, *(p['value'] for p in pts)); room = (bottom - top - 84) / ((hi - lo) or 1)
        zero = top + 44 + hi * room
        self.text(48, 40, v['title'], 40, 750, INK, 'la'); self.text(48, 90, v['note'], 27, 550, GREY, 'la')
        self.d.line([(left * S, zero * S), (right * S, zero * S)], fill=mix(CREAM, INK, .45), width=3 * S)
        for i, p in enumerate(pts):
            k = ease((t - .25 - i * min(.55, self.seconds * .08)) / .7); x = left + step * (i + .5); y = zero - p['value'] * room * k; c = IN if p['value'] >= 0 else OUT
            self.text(x, bottom + 26, p['label'], 28, 650, mix(CREAM, INK, .4 + .5 * k), 'ma')
            if k <= 0: continue
            a, b = sorted((zero, y)); half = min(58, step * .36)
            if b - a > 2: self.box(x - half, a, x + half, b, 8, mix(CREAM, c, 1 if i == n - 1 or abs(p['value']) == max(abs(q['value']) for q in pts) else .75))
            f = fit(p['shown'], (step - 6) * S, 36 * S, 22 * S, 1, 800, 82)
            self.d.text((x * S, (y - 12 if p['value'] >= 0 else y + 12) * S), p['shown'], font=f, fill=mix(CREAM, c, k), anchor='ms' if p['value'] >= 0 else 'ma')

    def draw_reasons(self, t):
        """Why an asset reacts: at first, over time and in worried times. The words under the title are fixed here, as in the asset table."""
        rows = self.v['rows']; n = len(rows)
        self.text(48, 34, self.v['title'], 44, 780, INK, 'la'); self.text(48, 88, 'What usually happens, not a forecast', 27, 600, OUT, 'la')
        top = 138; gap = (self.h - top - 22) / n
        for i, r in enumerate(rows):
            k = ease((t - self.seconds * (.12, .5, .68)[i]) / .45); y = top + gap * (i + .5); c = {'up': IN, 'down': OUT}.get(r['effect'], GREY)   # each row comes about when the voice reaches it
            self.box(40, y - gap / 2 + 7, self.w - 40, y + gap / 2 - 7, 20, mix(CREAM, c, .11 * k))
            if k <= 0: continue
            s, z, cx, w = mix(CREAM, c, k), 23, 92, -1 if r['effect'] == 'up' else 1
            if r['effect'] == 'either': self.box(cx - z, y - 5, cx + z, y + 5, 3, s)
            else: self.d.polygon([((cx - z) * S, (y - w * z * .75) * S), ((cx + z) * S, (y - w * z * .75) * S), (cx * S, (y + w * z * .85) * S)], fill=s)
            self.text(142, y - 12, r['when'], 31, 780, s, 'ls')
            f = fit(r['what'], (self.w - 142 - 62) * S, 42 * S, 30 * S, 1, 700); self.d.text((142 * S, (y + 36) * S), r['what'], font=f, fill=mix(CREAM, INK, k), anchor='ls')

    def draw_impact(self, t):
        """What a trend usually does to each kind of asset. The words under the title are fixed here, so no script can drop them."""
        rows = self.v['rows']; n = len(rows)
        self.text(48, 34, self.v['title'], 42, 780, INK, 'la'); self.text(48, 86, 'What usually happens, not a forecast', 27, 600, OUT, 'la')
        top = 132; gap = (self.h - top - 18) / n
        for i, r in enumerate(rows):
            k = ease((t - self.due(i, n)) / .4); y = top + gap * (i + .5)
            self.d.line([(48 * S, (y - gap / 2) * S), ((self.w - 48) * S, (y - gap / 2) * S)], fill=mix(CREAM, INK, .13), width=2 * S)
            if k <= 0: continue
            word, c = {'helped': ('Usually helped', IN), 'pressured': ('Under pressure', OUT), 'either': ('Either way', GREY)}[r['effect']]
            self.d.text((48 * S, (y - 4) * S), r['asset'], font=fit(r['asset'], 520 * S, 37 * S, 26 * S, 1, 750), fill=mix(CREAM, INK, k), anchor='ls')
            self.d.text((48 * S, (y + 30) * S), r['why'], font=fit(r['why'], 550 * S, 27 * S, 21 * S, 1, 520), fill=mix(CREAM, GREY, k), anchor='ls')
            x0 = self.w - 48 - 284; self.box(x0, y - 29, self.w - 48, y + 29, 16, mix(CREAM, c, .15 * k))
            cx, cy, z, s = x0 + 32, y, 13, mix(CREAM, c, k)
            if r['effect'] == 'either': self.box(cx - z, cy - 3, cx + z, cy + 3, 2, s)
            else:
                w = -1 if r['effect'] == 'helped' else 1
                self.d.polygon([((cx - z) * S, (cy - w * z * .75) * S), ((cx + z) * S, (cy - w * z * .75) * S), (cx * S, (cy + w * z * .85) * S)], fill=s)
            self.text(x0 + 58, y + 2, word, 31, 750, s, 'lm')


# ---------- Frames ----------

def caption_groups(words):
    """Words shown together: four at most, and never across a sentence or a scene."""
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        last = i == len(words) - 1 or words[i + 1]['scene'] != w['scene']
        if last or w['text'].endswith(('.', '?', '!', ';', ':')) or len(cur) == 4 or (len(cur) > 1 and w['text'].endswith(',')):
            groups.append(cur); cur = []
    return groups


class Reel:
    def __init__(self, d, cuts):
        self.d, self.cuts = d, cuts
        self.back = ledger()
        self.pages = [self.page(s) for s in d['scenes']]
        self.last_page = self.page(d['scenes'][-1], small_line=False)   # once the voice has ended the same line stands large instead
        self.cards = [Card(s['visual'], d.get('data'), cuts[i + 1] - cuts[i]) for i, s in enumerate(d['scenes'])]
        x, y, w, h = CARD
        img = Image.new('L', (W, H), 0)
        ImageDraw.Draw(img).rounded_rectangle([x + 4, y + 16, x + w - 4, y + h + 14], 34, fill=120)
        self.shade = img.filter(ImageFilter.GaussianBlur(18))

    def page(self, s, cover=False, small_line=True):
        """The still parts of a scene: a layer that stays put, and the layer that slides in."""
        still, moving = Image.new('RGBA', (W, H), (*PAGE, 0)), Image.new('RGBA', (W, H), (*PAGE, 0))
        a = ImageDraw.Draw(still)
        a.text((70, 126), self.d['brand'], font=font(50, 800), fill=CREAM, anchor='la')
        a.text((70, 184), self.d['under'], font=font(33, 600), fill=GOLD, anchor='la')
        made = dt.date.fromisoformat(self.d['made_on'])
        a.text((1010, 138), f'{made.day} {made:%b %Y}', font=font(32, 600), fill=SAGE, anchor='ra')
        if small_line: a.text((70, 1588), rules.ON_SCREEN, font=font(31, 600), fill=SAGE, anchor='la')
        b = ImageDraw.Draw(moving)
        head = self.d.get('caption_hook') if cover else s['heading']
        size, g = 98 if cover else 94, fit(s['body'], 920, 46, 38, 2, 500)
        while True:
            f = fit(head, 940, size, 56, 4 if cover else 3)
            tall = len(wrap(head, f, 940)) * f.size * 1.02 + (0 if cover else 22 + len(wrap(s['body'], g, 920)) * g.size * 1.18)
            if tall <= 390 or size <= 58: break
            size -= 2
        y = max(250, 462 - tall / 2)   # centred between the name and the card
        for row in wrap(head, f, 940): b.text((70, y), row, font=f, fill=CREAM, anchor='la'); y += f.size * 1.02
        if not cover:
            y += 22
            for row in wrap(s['body'], g, 920): b.text((70, y), row, font=g, fill=SAGE, anchor='la'); y += g.size * 1.18
        g = fit(s.get('source', ''), 940, 29, 21, 2, 550)
        for j, row in enumerate(wrap(s.get('source', ''), g, 940)[:2]): b.text((70, 1294 + j * g.size * 1.2), row, font=g, fill=SAGE, anchor='la')
        return still, moving

    def bars_on_top(self, img, t):
        """Segments across the top: how far through the Reel this is."""
        d = ImageDraw.Draw(img); n = len(self.cards); w = (940 - 12 * (n - 1)) / n
        for i in range(n):
            x = 70 + i * (w + 12)
            d.rounded_rectangle([x, 90, x + w, 98], 4, fill=mix(PAGE, SAGE, .35))
            k = min(1, max(0, (t - self.cuts[i]) / (self.cuts[i + 1] - self.cuts[i])))
            if k > .02: d.rounded_rectangle([x, 90, x + w * k, 98], 4, fill=GOLD)

    def compose(self, t, scene, page, card, since):
        still, moving = page
        dx = 80 + 50 * math.sin(t / 9); dy = 80 + 60 * math.cos(t / 11)
        img = self.back.crop((int(dx), int(dy), int(dx) + W, int(dy) + H))
        img.paste(still, (0, 0), still)
        k = ease(since / .38) if scene else 1.
        slide = int(46 * (1 - k))
        layer = moving if k >= 1 else Image.composite(moving, Image.new('RGBA', moving.size, (0, 0, 0, 0)), moving.getchannel('A').point(lambda v: int(v * k)))
        img.paste(layer, (0, slide), layer)
        x, y, w, h = CARD
        if k > .5: img.paste((3, 14, 13), (0, slide), self.shade)
        mask = Image.new('L', (w, h), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], 26, fill=int(255 * k))
        img.paste(card, (x, y + slide), mask)
        return img

    def caption(self, img, words, group, t):
        d = ImageDraw.Draw(img); f = font(64, 750)
        text = ' '.join(words[i]['text'] for i in group)
        rows, k = wrap(text, f, 840), 0
        now = max((i for i in group if words[i]['start'] <= t), default=group[0])
        wide = max(f.getlength(r) for r in rows); high = len(rows) * 74
        y = 1466 - high / 2
        d.rounded_rectangle([(W - wide) / 2 - 32, y - 14, (W + wide) / 2 + 32, y + high + 10], 22, fill=CREAM)
        for row in rows:
            x = (W - f.getlength(row)) / 2
            for word in row.split():
                d.text((x, y), word, font=f, fill=OUT if group[k] == now else INK, anchor='la')
                x += f.getlength(word + ' '); k += 1
            y += 74

    def closing(self, img):
        """The written disclaimer, large and in the caption's place once the voice has ended: it is shown, not spoken."""
        d = ImageDraw.Draw(img); f = font(56, 750); rows = rules.ON_SCREEN.replace(', ', ',\n').split('\n')
        wide = max(f.getlength(r) for r in rows); high = len(rows) * 66; y = 1466 - high / 2
        d.rounded_rectangle([(W - wide) / 2 - 36, y - 18, (W + wide) / 2 + 36, y + high + 14], 22, fill=CREAM)
        for row in rows: d.text((W / 2, y), row, font=f, fill=INK, anchor='ma'); y += 66

    def frame(self, t, scene, words, group, ended=False):
        since = t - self.cuts[scene]
        shown = since + 9 if not scene and self.d.get('edition') == 'question' else since   # a question Reel opens on its finished picture
        img = self.compose(t, scene, self.last_page if ended else self.pages[scene], self.cards[scene].image(shown), since)
        self.bars_on_top(img, t)
        if ended: self.closing(img)
        elif group: self.caption(img, words, group, t)
        return img

    def cover(self, path):
        s = self.d['scenes'][0]
        card = Card(s['visual'], self.d.get('data'), 5).image(9.)
        self.compose(1., 0, self.page(s, cover=True), card, 9.).save(path, quality=93)


# ---------- Sound and film ----------

def bed(seconds, cuts, path):
    """A quiet plucked pattern under the voice and a soft tick at each new scene, made here from sine waves."""
    rate = 48000; n = int(seconds * rate); out = np.zeros(n + rate * 2)
    chords = [(196., 246.94, 293.66, 369.99), (164.81, 196., 246.94, 293.66), (220., 261.63, 329.63, 392.), (146.83, 220., 261.63, 369.99)]

    def pluck(at, freq, gain, decay):
        t = np.arange(int(rate * 1.4)) / rate
        note = (np.sin(2 * np.pi * freq * t) + .35 * np.sin(4 * np.pi * freq * t) + .12 * np.sin(6 * np.pi * freq * t)) * np.exp(-t * decay) * np.minimum(1, t * 220)
        i = int(at * rate)
        if i < n: out[i:i + len(note)] += gain * note[:len(out) - i]
    k, at = 0, .2
    while at < seconds - .6:
        chord = chords[int(at // 4.8) % 4]
        pluck(at, chord[(0, 2, 1, 3, 2, 1, 3, 2)[k % 8]], .5 if k % 8 else .8, 4.5)
        if k % 8 == 0: pluck(at, chord[0] / 2, .8, 1.8)
        k += 1; at += .6
    for c in cuts[1:-1]: pluck(c, 1318.5, .5, 14)
    out = out[:n] * np.minimum(1, np.minimum(np.arange(n) / rate / .8, (n - np.arange(n)) / rate / 1.5)) * .035
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(rate); f.writeframes((np.clip(out, -1, 1) * 32767).astype('<i2').tobytes())


def animate(d, audio, out, seconds):
    """Render the Reel to out (an .mp4) with the narration in audio. Returns the Reel, for its cover."""
    words, how = word_times(audio, d['scenes'], seconds)
    print('Caption timing:', how)
    n = len(d['scenes'])
    cuts = scene_cuts(words, d['scenes'], seconds) or [seconds * i / n for i in range(n + 1)]
    reel, groups = Reel(d, cuts), caption_groups(words)
    silent, music = Path(out).with_name('silent.mp4'), Path(out).with_name('bed.wav')
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', str(silent)], stdin=subprocess.PIPE)
    g = 0
    for k in range(int(math.ceil(seconds * FPS))):
        t = k / FPS
        scene = min(n - 1, max([i for i in range(n) if cuts[i] <= t + 1e-6], default=0))
        while g < len(groups) - 1 and t >= words[groups[g + 1][0]]['start'] - .04: g += 1
        group = groups[g] if groups and t >= words[groups[g][0]]['start'] - .04 and words[groups[g][0]]['scene'] == scene else []
        enc.stdin.write(reel.frame(t, scene, words, group, bool(words) and t >= words[-1]['end'] + .3).tobytes())
    enc.stdin.close()
    if enc.wait() != 0: raise RuntimeError('Video encoding failed')
    bed(seconds, cuts, music)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(silent), '-i', str(audio), '-i', str(music), '-filter_complex',
                    '[1:a][2:a]amix=inputs=2:duration=first:normalize=0[a]', '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac',
                    '-b:a', '160k', '-ar', '48000', '-shortest', '-movflags', '+faststart', str(out)], check=True)
    silent.unlink(); music.unlink()
    return reel
