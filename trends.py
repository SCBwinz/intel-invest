"""The trend charts: a handful of actual points for one official figure, and a published forecast beside them where one exists.

  fed      the last five changes of the Federal Reserve's main rate, and its own officials' middle estimate for a later year
  rupee    rupees per dollar at the last four month ends and now, and the RBI survey's middle forecast
  foreign  foreign investors' net buying or selling of Indian shares, by month, as newspapers reported it. No consensus is published for it

The Fed's and the rupee's figures come from the Federal Reserve. The monthly totals, a newspaper's latest rupee close and the RBI
survey's forecast are kept in trends.yml with the words they rest on; news pages are opened again on every run. Each chart comes with its facts, written here in code, so that a script can only
say what the points say. A forecast is always a fact of its own, marked as one, with whose it is and when it was made.
"""
import datetime as dt
import re
from pathlib import Path

import yaml

import money, news
from news import clean, today

FED_CHANGES = 'https://www.federalreserve.gov/monetarypolicy/openmarket.htm'
FED_MEETINGS = 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'
FED_FORECAST = 'https://www.federalreserve.gov/monetarypolicy/fomcprojtabl{day}.htm'
KEPT = yaml.safe_load(Path(__file__).with_name('trends.yml').read_text(encoding='utf-8'))
MONTHS = 'January February March April May June July August September October November December'.split()
long_day = money.long_day


def short(d, year=True):
    return f'{d:%b}' + (f' {d:%Y}' if year else '')


def table(url, domain):
    """A page's text with its cells and rows kept apart: 'December 10 | 25 | 0 | 4.00-4.25 | //'."""
    if not news.allowed(url, domain): raise news.Closed('robots.txt closes this page')
    _, body, charset = news.get(url, domain, 'text/html')
    return clean(re.sub(r'(?i)</t[dh]>', ' | ', re.sub(r'(?i)</tr>', ' // ', body.decode('utf-8', 'replace'))))


def pct(x):
    return f'{x:.2f}'.rstrip('0').rstrip('.')


# ---------- Reading ----------

def fed_changes(text):
    """[(date, low, high)], oldest first, from the Fed's table of rate changes."""
    out = []
    for year, block in re.findall(r'\b(20\d\d) Date \| Increase \| Decrease \| Level \(%\) \|(.*?)(?=Back to year|$)', text):
        for month, d, low, high in re.findall(r'\b([A-Z][a-z]+) (\d{1,2})\s*\*? \| [\d.]+ \| [\d.]+ \| (\d+(?:\.\d+)?)-(\d+\.\d+)', block):
            if month in MONTHS: out.append((dt.date(int(year), MONTHS.index(month) + 1, int(d)), float(low), float(high)))
    return sorted(out)


def fed_medians(text):
    """{year: the officials' middle estimate for its end} from the first table of their projections."""
    head = re.search(r'((?:20\d\d \| ){3,5})Longer run', text)
    row = re.search(r'Federal funds rate \| ((?:\d+\.\d \| ){4,6})', text)
    if not head or not row: return {}
    return dict(zip(map(int, re.findall(r'20\d\d', head[1])), map(float, re.findall(r'\d+\.\d', row[1]))))


# ---------- The three trends: a chart, a page to quote, and facts ----------

def fact(ref, trend, claim, quote, publisher, url, date, **more):
    return {'ref': ref, 'claim': claim, 'quote': quote, 'publisher': publisher, 'url': url, 'date': date.isoformat(), 'official': True, 'around': '',
            'fresh': (today() - date).days <= 5, 'trend': trend, **more}


def fed(log):
    rows = fed_changes(table(FED_CHANGES, 'federalreserve.gov'))[-5:]
    if len(rows) < 5: raise ValueError('the table of changes was not read')
    d0, low, high = rows[-1]
    said = lambda lo, hi: f'{pct(lo)}% to {pct(hi)}%'
    ups = 0
    for a, b in zip(reversed(rows[:-1]), reversed(rows[1:])):
        if b[2] <= a[2]: break
        ups += 1
    first = rows[len(rows) - 1 - ups] if ups else None
    facts = [fact('fed', 'fed', f"The Federal Reserve's main interest rate has been {said(low, high)} since {long_day(d0)}",
                  '; '.join(f'{long_day(d)}: {lo:.2f}-{hi:.2f}' for d, lo, hi in rows), 'US Federal Reserve', FED_CHANGES, d0)]
    if ups:
        facts.append(fact('fed_run', 'fed', f'The Federal Reserve has raised its main rate {["", "once", "twice", "three times", "four times"][ups]} in a row, from {said(*first[1:])} to {said(low, high)}, on '
                          + ' and '.join(long_day(d) for d, _, _ in rows[-ups:]), facts[0]['quote'], 'US Federal Reserve', FED_CHANGES, d0))
    chart = {'title': "The Federal Reserve's main rate", 'note': 'Each time it changed', 'steps': True,
             'points': [{'label': short(d), 'value': (lo + hi) / 2, 'shown': f'{pct(lo)}-{pct(hi)}%'} for d, lo, hi in rows]}
    try:
        _, body, _ = news.get(FED_MEETINGS, 'federalreserve.gov', 'text/html')
        made = max(x for x in re.findall(r'fomcprojtabl(20\d{6})\.htm', body.decode('utf-8', 'replace')) if x <= f'{today():%Y%m%d}')
        url = FED_FORECAST.format(day=made); made = dt.datetime.strptime(made, '%Y%m%d').date()
        mid = fed_medians(table(url, 'federalreserve.gov')); year = made.year + 1
        if (today() - made).days > 120 or year not in mid: raise ValueError('no current forecast')
        chart['whose'] = 'Fed officials'
        chart['forecast'] = [{'label': f'End {year}', 'value': mid[year], 'shown': f'{mid[year]:g}%'}]
        facts.append(fact('fed_forecast', 'fed', f"Federal Reserve officials' own middle forecast, made on {long_day(made)}, puts the rate at {mid[year]:g}% at the end of {year}",
                          'Federal funds rate, median: ' + ', '.join(f'end of {y}: {v:g}%' for y, v in mid.items() if y <= made.year + 3), 'US Federal Reserve', url, made, forecast=True))
    except Exception as e: log(f'Federal Reserve forecast left out ({type(e).__name__}: {str(e)[:60]})')
    return chart, facts


def month_ends(points, n):
    """The last published day of each complete month, newest last."""
    ends = {}
    for d, v in points: ends[(d.year, d.month)] = (d, v)
    ends.pop((today().year, today().month), None)
    return [ends[k] for k in sorted(ends)][-n:]


def rupee(points, log):
    ends, newest = month_ends(points, 4), points[-1]
    if len(ends) < 4: raise ValueError('too few months')
    page, name = money.PAGES['rupee'], 'US Federal Reserve'
    line = lambda pairs: '; '.join(f'{long_day(d)}: {v:.2f} rupees per US dollar' for d, v in pairs)
    facts = [fact('rupee', 'rupee', f'One US dollar cost {ends[0][1]:.2f} rupees on {long_day(ends[0][0])} and {ends[-1][1]:.2f} rupees on {long_day(ends[-1][0])}', line(ends + [newest]), name, page, newest[0])]
    close = next((c for c in sorted(KEPT.get('rupee_close') or [], key=lambda c: c['date'], reverse=True) if newest[0] < c['date'] <= today() and (today() - c['date']).days <= 4), None)
    last = newest
    if close:
        last = (close['date'], close['value'])
        facts.append(fact('rupee_close', 'rupee', f'One US dollar cost {close["value"]:.2f} rupees at the close on {long_day(close["date"])}, a provisional figure', close['quote'], close['publisher'], close['url'], close['date'], official=False, page=True))
    chart = {'title': 'Rupees for one US dollar', 'note': ('Month end, newest provisional. ' if close else 'Month end. ') + 'A higher line is a weaker rupee',
             'points': [{'label': short(d, False), 'value': v, 'shown': f'{v:.2f}'} for d, v in ends] + [{'label': f'{last[0].day} {short(last[0], False)}', 'value': last[1], 'shown': f'{last[1]:.2f}'}]}
    f = KEPT.get('rupee_forecast')
    if f and f['published'] <= today() <= f['good_until']:
        ahead = [(d, v) for d, v in f['points'].items() if (d - today()).days > 30][:2]
        chart['whose'] = 'RBI survey, middle view'
        chart['forecast'] = [{'label': short(d), 'value': v, 'shown': f'{v:g}'} for d, v in ahead]
        facts.append(fact('rupee_forecast', 'rupee', f"{f['whose']} put the dollar at {' and '.join(f'{v:g} rupees at the end of {MONTHS[d.month - 1]} {d.year}' for d, v in ahead)}: their middle forecast, published on {long_day(f['published'])}",
                          '; '.join(f'{long_day(d)}: {v:g} rupees per US dollar' for d, v in f['points'].items()) + f' ({f["title"]})', f['publisher'], f['url'], f['published'], forecast=True, by_hand=f['read_on'].isoformat()))
    else: log('RBI forecast for the rupee left out: the one kept in trends.yml is out of date')
    return chart, facts


def foreign(log):
    """Five months as newspapers reported them. NSDL's own site bars copying its figures, so nothing is read from there."""
    rows, facts, opened = [], [], {}
    kept = sorted(KEPT.get('foreign_investors') or [], key=lambda r: r['month'])[-5:]
    for r in kept:
        y, m = map(int, r['month'].split('-'))
        if r['url'] not in opened:
            opened[r['url']] = news.open_page({'url': r['url'], 'publisher': r['publisher'], 'domain': r['domain'], 'title': '', 'at': None})['text']
        if not news.quoted(r['quote'], opened[r['url']]): raise ValueError(f'{r["month"]}: the words are not on the page')
        so_far = r.get('so_far')
        rows.append({'label': MONTHS[m - 1][:3] + (' so far' if so_far else ''), 'value': r['crore'], 'shown': r['shown']})
        facts.append(fact('foreign_' + r['month'], 'foreign', f"Foreign investors {'bought' if r['crore'] > 0 else 'sold'} a net {r['shown'].lstrip('+-')} crore rupees of Indian shares in {MONTHS[m - 1]} {y}"
                          + (f", as reported on {long_day(r['published'])}" if so_far else ''), r['quote'], r['publisher'], r['url'], r['published'], official=False, page=True))
    if len(rows) < 4 or (today().year - y) * 12 + today().month - m > 1: raise ValueError('trends.yml needs a newer month')
    return {'title': "Foreign investors' money in Indian shares", 'note': 'Net buying or selling each month, crore rupees', 'points': rows}, facts


def background(log):
    """The research and regulators' lines the summary may lean on, each looked for on its page again."""
    out, seen = [], {}
    for b in KEPT.get('background') or []:
        try:
            if b['url'] not in seen:
                seen[b['url']] = news.open_page({'url': b['url'], 'publisher': b['publisher'], 'domain': b['domain'], 'official': True, 'title': '', 'at': None})['text']
            if not news.quoted(b['quote'], seen[b['url']]): raise ValueError('words not on the page')
            out.append({**fact(b['key'], None, b['claim'], b['quote'], b['publisher'], b['url'], b['published']), 'background': True})
        except Exception as e: log(f'Background left out: {b["key"]} ({type(e).__name__}: {str(e)[:60]})')
    return out


def beside(figures, table, calendar):
    """The facts that go with the trends: the US 10-year rate, Money Flow's confirmed rows and the next two dates."""
    out = []
    if points := figures.get('us10y'):
        page, last = money.series_page('us10y', points), points[-1]
        for ref, old in (('us10y_month', money.before(points, 30)), ('us10y_low', min(points[-22:], key=lambda p: (p[1], -p[0].toordinal())))):
            if old and old[0] != last[0]:
                line = money.move('us10y', old, last); line = line[0].upper() + line[1:]
                out.append(fact(ref, None, line, line, page['publisher'], page['url'], last[0], series='us10y'))
    for key, r in table.items():
        if not r['confirmed']: continue
        line = next(x for x in money.flow_page({key: r})['text'].split('forecast. ', 1)[1].split('. ') if x.startswith(r['name']))
        out.append(fact('flow_' + key, None, 'Money Flow, which reads prices and trading volume, shows this: ' + line, line, 'Money Flow', 'https://github.com/sumitburad/money-flow-tracker', r['date'], flow=[r['name']], official=False))
    for ref, words in (('next_inflation', r'inflation \(CPI\)|\bCPI\b'), ('next_fed', r'FOMC')):
        line = next((x for x in (calendar['text'].split('. ') if calendar else []) if re.search(words, x)), None)
        if line: out.append(fact(ref, None, line.split(', on the ')[0], line.strip('.'), 'Agency calendars', calendar['url'], today()))
    return out


def gather(figures, table, calendar, log=print):
    """({trend: chart}, [facts]), every fact with a number, and a name ("ref") that stays the same from day to day."""
    charts, facts = {}, []
    for key, load in (('fed', lambda: fed(log)), ('rupee', lambda: rupee(figures['rupee'], log)), ('foreign', lambda: foreign(log))):
        try: charts[key], more = load()
        except Exception as e: log(f'Trend left out: {key} ({type(e).__name__}: {str(e)[:80]})'); continue
        facts += more
        log(f'Trend: {key}: ' + ', '.join(f'{p["label"]} {p["shown"]}' for p in charts[key]['points'])
            + ('; forecast ' + ', '.join(f'{p["label"]} {p["shown"]}' for p in charts[key]['forecast']) if charts[key].get('forecast') else '; no forecast'))
    facts = beside(figures, table, calendar) + facts + background(log)
    return charts, [{k: v for k, v in {**f, 'id': n}.items() if v is not None} for n, f in enumerate(facts, 1)]
