"""The two kinds of figure this channel may show, each turned into a short dated "page" that facts can quote word for word.

1. Official figures, read today from the office that makes them: US Treasury yields, the Federal Reserve's rupee and dollar
   rates, and the US energy agency's Brent price. These are public-domain US government data. Nothing comes from FRED, Yahoo
   or an exchange, because their terms don't allow republishing.
2. Money Flow's direction words (money coming in or leaving, over a week and a month). They are read from price and trading
   volume, not from measured fund flows, and never carry a price. A row counts as confirmed only when an official figure moved
   the matching way over the same days. An unconfirmed row can be used only beside a second source that says the same.
"""
import csv
import datetime as dt
import io
import json
import re

import requests

from news import IST, clean, today

AGENT = {'User-Agent': 'market-news-reader/1.0'}
FEED = 'https://raw.githubusercontent.com/sumitburad/money-flow-tracker/main/docs/feed/v1/latest.json'
TREASURY = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv'
MONTHS = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()

# key: name in a sentence, short name on a chart, publisher, unit, decimals, how to load it
SERIES = {
    'us10y': ('the US 10-year government bond yield', 'US 10-year yield', 'US Treasury', '%', 2),
    'us2y': ('the US 2-year government bond yield', 'US 2-year yield', 'US Treasury', '%', 2),
    'us30y': ('the US 30-year government bond yield', 'US 30-year yield', 'US Treasury', '%', 2),
    'rupee': ('the rupee rate for one US dollar', 'Rupees per dollar', 'US Federal Reserve', '', 2),
    'dollar': ('the broad US dollar index', 'Broad dollar index', 'US Federal Reserve', '', 1),
    'brent': ('the price of a barrel of Brent crude oil in US dollars', 'Brent crude, $ a barrel', 'US Energy Information Administration', '', 2),
}
MAX_AGE = {'us10y': 6, 'us2y': 6, 'us30y': 6, 'rupee': 12, 'dollar': 12, 'brent': 12}   # days: older than this is left out

# Money Flow rows a video may name: plain name, the official series that can confirm it, and whether they move together (+1) or opposite (-1)
ROWS = {
    'us_treasury': ('Long-term US government bonds', 'us10y', -1), 'dollar_etf': ('US dollar', 'dollar', 1), 'brent': ('Crude oil', 'brent', 1),
    'sp500': ('Large US companies', None, 0), 'nasdaq100': ('Large US technology companies', None, 0), 'us_highyield': ('Riskier US company bonds', None, 0),
    'europe': ('Euro area shares', None, 0), 'em': ('Emerging-market shares', None, 0), 'china': ('Chinese shares', None, 0),
    'india_etf': ('Indian shares', None, 0), 'korea': ('South Korean shares', None, 0), 'taiwan': ('Taiwanese shares', None, 0), 'brazil': ('Brazilian shares', None, 0),
    'gold_etf': ('Gold', None, 0), 'copper': ('Copper', None, 0), 'bitcoin': ('Bitcoin', None, 0)}
DIRECTION = {'inflow': 'in', 'inflow_fading': 'in', 'outflow': 'out', 'outflow_fading': 'out', 'unclear': 'unclear'}
SAID = {'in': 'came in', 'out': 'left', 'unclear': 'showed no clear direction'}


def get(url):
    r = requests.get(url, headers=AGENT, timeout=40)
    r.raise_for_status()
    if len(r.content) > 9_000_000: raise ValueError('too large')
    return r


def long_day(d):
    return f'{d.day} {d:%B %Y}'


# ---------- Official series ----------

def treasury(log):
    """The Treasury's own daily table for this year, and last year's too in the first two months."""
    out = {'us10y': {}, 'us2y': {}, 'us30y': {}}
    for y in ([today().year - 1] if today().month < 3 else []) + [today().year]:
        try:
            for row in csv.DictReader(io.StringIO(get(TREASURY.format(y=y)).content.decode('utf-8-sig'))):
                d = dt.datetime.strptime(row['Date'].strip(), '%m/%d/%Y').date()
                for key, column in (('us10y', '10 Yr'), ('us2y', '2 Yr'), ('us30y', '30 Yr')):
                    if row.get(column): out[key][d] = float(row[column])
        except Exception as e:
            log(f'US Treasury {y} skipped ({type(e).__name__})')
    return out


def fed_table(url):
    """One currency on the Fed's H.10 page: rows like 18-DEC-26 | 92.3100."""
    text = clean(get(url).text.replace('</td>', ' ').replace('</th>', ' '))
    out = {}
    for d, m, y, v in re.findall(r'\b(\d{1,2})-([A-Z]{3})-(\d{2})\s+([\d.]+|ND)\b', text):
        if v != 'ND' and m in MONTHS and int(y) < 60: out[dt.date(2000 + int(y), MONTHS.index(m) + 1, int(d))] = float(v)
    return out


def eia_brent():
    """Weeks of daily prices: "2026 Dec-14 to Dec-18" followed by five cells, Monday to Friday."""
    html = get('https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=D').text
    out = {}
    for row in re.findall(r'(?is)<tr.*?</tr>', html):
        cells = [clean(c).replace('\xa0', ' ').strip() for c in re.findall(r'(?is)<td.*?</td>', row)]
        week = re.match(r'(\d{4}) ([A-Z][a-z]{2})-\s*(\d{1,2}) to', cells[0]) if cells else None
        if not week: continue
        start = dt.datetime.strptime(' '.join(week.groups()), '%Y %b %d').date()
        for i, c in enumerate(cells[1:6]):
            if re.fullmatch(r'\d+\.\d+', c): out[start + dt.timedelta(days=i)] = float(c)
    return out


def official(log=print):
    """{key: [(date, value)]} for the last 13 months, only for series that are current."""
    found = treasury(log)
    for key, load in (('rupee', lambda: fed_table('https://www.federalreserve.gov/releases/h10/hist/dat00_in.htm')),
                      ('dollar', lambda: fed_table('https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm')), ('brent', eia_brent)):
        try: found[key] = load()
        except Exception as e: log(f'{SERIES[key][1]} skipped ({type(e).__name__})')
    out = {}
    for key, rows in found.items():
        points = sorted((d, v) for d, v in rows.items() if d <= today() and d > today() - dt.timedelta(days=400))
        if not points or (today() - points[-1][0]).days > MAX_AGE[key]:
            log(f'{SERIES[key][1]}: {"nothing found" if not points else "newest is " + str(points[-1][0])}, left out'); continue
        out[key] = points
        log(f'{SERIES[key][1]}: {points[-1][1]} on {points[-1][0]}, {len(points)} days')
    return out


def before(points, days):
    """The last value at least that many days before the newest one."""
    want = points[-1][0] - dt.timedelta(days=days)
    return next((p for p in reversed(points) if p[0] <= want), None)


def number(key, value):
    return f'{value:.{SERIES[key][4]}f}{SERIES[key][3]}'


def move(key, a, b):
    d = round(b[1] - a[1], SERIES[key][4])
    way = 'unchanged from' if d == 0 else 'up from' if d > 0 else 'down from'
    return f'{SERIES[key][0]} was {number(key, b[1])} on {long_day(b[0])}, {way} {number(key, a[1])} on {long_day(a[0])}'


def series_page(key, points):
    """The figures in plain sentences, so that a fact can quote one."""
    last, recent = points[-1], points[-22:]
    low, high = min(recent, key=lambda p: (p[1], -p[0].toordinal())), max(recent, key=lambda p: (p[1], p[0].toordinal()))
    lines = [f'{SERIES[key][0]} was {number(key, last[1])} on {long_day(last[0])}, the newest day published']
    for days in (7, 30, 91, 365):
        old = before(points, days)
        if old: lines.append(move(key, old, last))
    if low[0] != last[0]: lines.append(move(key, low, last) + ', the lowest day of the last 22 published')
    lines.append(f'the highest of the last 22 published days was {number(key, high[1])} on {long_day(high[0])}')
    text = '. '.join(x[0].upper() + x[1:] for x in lines) + '. Every published day: ' + '; '.join(f'{long_day(d)}: {number(key, v)}' for d, v in recent) + '.'
    return {'publisher': SERIES[key][2], 'domain': '', 'url': PAGES[key], 'text': text, 'official': True, 'series': key,
            'at': dt.datetime(last[0].year, last[0].month, last[0].day, 18, tzinfo=IST), 'fresh': (today() - last[0]).days <= 5}


PAGES = {**dict.fromkeys(('us10y', 'us2y', 'us30y'), 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve'),
         'rupee': 'https://www.federalreserve.gov/releases/h10/hist/dat00_in.htm', 'dollar': 'https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm',
         'brent': 'https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=D'}


# ---------- Money Flow ----------

def feed(log=print, source=FEED):
    """The public feed, or None if it can't be read or is over a day and a half old."""
    try:
        f = get(source).json()
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(f['generated_at_utc'])).total_seconds() / 3600
    except Exception as e:
        log(f'Money Flow skipped ({type(e).__name__})'); return None
    if not -1 <= age <= 36: log(f'Money Flow is {age:.0f} hours old, left out'); return None
    return f


def rows(f, figures):
    """{id: {name, week, month, date, confirmed, why}} for the rows with a volume-based reading."""
    out = {}
    for x in f.get('items') or []:
        if x.get('id') not in ROWS or x.get('freshness') != 'current': continue
        w = x.get('flow_windows') or {}
        week, month = (DIRECTION.get((w.get(k) or {}).get('signal')) for k in ('week', 'month'))
        if w.get('status') != 'ok' or not week or not month or {week, month} == {'unclear'}: continue
        name, key, sign = ROWS[x['id']]
        day, confirmed, why = dt.date.fromisoformat(w['as_of'][:10]), False, ''
        points = [p for p in figures.get(key, []) if p[0] <= day] if key else []
        if points and (day - points[-1][0]).days <= 4:
            agree = []
            for way, days in ((week, 7), (month, 30)):
                old = before(points, days)
                if way == 'unclear' or not old: continue
                agree.append((points[-1][1] - old[1]) * sign * (1 if way == 'in' else -1) > 0)
            confirmed = bool(agree) and all(agree)
            why = move(key, before(points, 7) or points[0], points[-1])
        out[x['id']] = {'name': name, 'week': week, 'month': month, 'date': day, 'confirmed': confirmed, 'why': why}
    return out


UNCONFIRMED = 'This row needs a second source'


def flow_page(table):
    """Money Flow's rows in plain sentences. What is not confirmed says so in the sentence itself."""
    lines = []
    for r in table.values():
        said = [f'money {SAID[r["week"]]} over the last week', f'{"it " if r["month"] != "unclear" else "money "}{SAID[r["month"]]} over the last month']
        lines.append(f'{r["name"]}: {" and ".join(said)}, to {long_day(r["date"])}' + (f'. The official figure agrees: {r["why"]}' if r['confirmed'] else f'. {UNCONFIRMED}'))
    if not lines: return None
    newest = max(r['date'] for r in table.values())
    return {'publisher': 'Money Flow', 'domain': '', 'url': 'https://github.com/sumitburad/money-flow-tracker', 'official': False, 'flow': True,
            'text': 'Money Flow reads direction from price and trading volume. These are not measured fund flows and not a forecast. ' + '. '.join(lines) + '.',
            'at': dt.datetime(newest.year, newest.month, newest.day, 18, tzinfo=IST), 'fresh': (today() - newest).days <= 5}


OFFICES = {'bls.gov': 'US Bureau of Labor Statistics', 'federalreserve.gov': 'US Federal Reserve', 'bea.gov': 'US Bureau of Economic Analysis', 'census.gov': 'US Census Bureau'}


def calendar_page(f):
    """Dates only, from the agencies' own calendars, never an expected result."""
    lines = []
    for e in (f.get('calendar') or {}).get('events') or []:
        host = next((n for d, n in OFFICES.items() if d in str(e.get('source_url'))), None)
        if host and isinstance(e.get('name'), str): lines.append(f'{e["name"]} is due on {long_day(dt.date.fromisoformat(e["date"]))}, on the {host} calendar')
    if not lines: return None
    return {'publisher': 'Agency calendars', 'domain': '', 'url': 'https://www.bls.gov/schedule/', 'text': '. '.join(lines) + '.', 'official': True, 'at': dt.datetime.now(IST), 'fresh': True}


def pages(log=print):
    """Every official and Money Flow page for today, with the raw points and rows that the charts are drawn from."""
    figures = official(log); f = feed(log)
    table = rows(f, figures) if f else {}
    out = [series_page(k, v) for k, v in figures.items()] + [p for p in ((flow_page(table), calendar_page(f)) if f else ()) if p]
    log(f'Money Flow rows: {len(table)}, confirmed: {", ".join(r["name"] for r in table.values() if r["confirmed"]) or "none"}')
    return out, figures, table


if __name__ == '__main__':
    for p in pages()[0]: print('\n##', p['publisher'], f'({p["at"]:%d %b %Y})\n', p['text'][:1500])
