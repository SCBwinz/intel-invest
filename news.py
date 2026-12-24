"""Finds macro news and holds every fact to a page that was opened today.

1. gather()        reads the feeds listed in channel.yml (official agencies first, then newspapers) and keeps recent macro items.
2. open_page()     opens an item's page on that publisher's own site and takes its text. A page that robots.txt closes,
                   that asks for a captcha or a sign-in, or that shows too little text is skipped, never worked around.
3. check_facts()   keeps a fact only if its quote is on the page, word for word, and its numbers are in that quote.

Page text is used to check facts and is never saved: only short quotes go into output/script.json.
"""
import datetime as dt
import email.utils
import json
import re
import time
import xml.etree.ElementTree as ET
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

import requests

IST = ZoneInfo('Asia/Kolkata')
AGENT = 'market-news-reader'
HEADERS = {'User-Agent': AGENT + '/1.0', 'Accept-Language': 'en-IN,en;q=0.8'}
WALL = re.compile(r'captcha|verify (?:that )?you are (?:a )?human|are you a robot|access denied|request unsuccessful|'
                  r'enable javascript and cookies', re.I)
MAX_BYTES = 4_000_000


def today():
    return dt.datetime.now(IST).date()


def clean(text):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', str(text or ''))).split())


def on_domain(url, domain):
    parts = urlsplit(url)
    host = (parts.hostname or '').lower()
    return parts.scheme == 'https' and (host == domain or host.endswith('.' + domain))


# ---------- Opening pages politely ----------

_robots, _last = {}, {}


class Closed(RuntimeError):
    """The page can't be used: closed to robots, walled, missing or off the publisher's site."""


def get(url, domain, accept='*/*'):
    """GET a page on the publisher's own site, one request a second per site. Raises Closed with a short reason."""
    for _ in range(5):
        if not on_domain(url, domain): raise Closed('left the publisher\'s site')
        host = urlsplit(url).hostname
        time.sleep(max(0, _last.get(host, 0) + 1 - time.time()))
        try:
            with requests.get(url, headers={**HEADERS, 'Accept': accept}, timeout=(10, 25), stream=True, allow_redirects=False) as r:
                _last[host] = time.time()
                if r.is_redirect:
                    url = urljoin(url, r.headers.get('Location', '')).replace('http://', 'https://', 1); continue
                body = b''
                for chunk in r.iter_content(65536):
                    body += chunk
                    if len(body) > MAX_BYTES: raise Closed('page too large')
                kind = r.headers.get('Content-Type', '')
                charset = (re.search(r'charset=["\']?([\w-]+)', kind) or [None, 'utf-8'])[1]
                if r.status_code != 200: raise Closed(f'HTTP {r.status_code}')
                return url, body, charset
        except requests.RequestException as e:
            raise Closed(type(e).__name__) from None
    raise Closed('too many redirects')


def allowed(url, domain):
    host = urlsplit(url).hostname
    if host not in _robots:
        rules = RobotFileParser()
        try:
            rules.parse(get(f'https://{host}/robots.txt', domain)[1].decode('utf-8', 'replace').splitlines())
        except Closed as e:
            # No robots.txt (4xx) means open; a site that errors or doesn't answer is left alone.
            rules.parse(['User-agent: *', 'Allow: /' if re.fullmatch(r'HTTP 4(0[04]|10)', str(e)) else 'Disallow: /'])
        _robots[host] = rules
    return _robots[host].can_fetch(AGENT, url)


# ---------- Feeds ----------

def when(text):
    text = clean(text)
    if not text: return None
    try:
        d = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            d = dt.datetime.fromisoformat(text.replace('Z', '+00:00'))
        except ValueError:
            return None
    return (d if d.tzinfo else d.replace(tzinfo=IST)).astimezone(IST)


def read_feed(url, publisher):
    if not allowed(url, publisher['domain']): raise Closed('robots.txt closes this feed')
    _, body, _ = get(url, publisher['domain'], 'application/rss+xml, application/xml, text/xml')
    if b'<!ENTITY' in body[:4000]: raise Closed('feed uses entities')
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise Closed('not a feed') from None
    out = []
    for node in root.iter():
        if node.tag.split('}')[-1] not in ('item', 'entry'): continue
        got = {}
        for child in node:
            name = child.tag.split('}')[-1]
            value = child.get('href') if name == 'link' and child.get('href') else child.text
            if value and name not in got: got[name] = value
        link = clean(got.get('link') or got.get('guid') or got.get('id'))
        link = link.replace('http://', 'https://', 1)
        title = clean(got.get('title'))
        if title and on_domain(link, publisher['domain']):
            out.append({'title': title[:240], 'url': link, 'summary': clean(got.get('description') or got.get('summary'))[:600],
                        'at': when(got.get('pubDate') or got.get('published') or got.get('updated') or got.get('date') or ''),
                        'publisher': publisher['name'], 'domain': publisher['domain'], 'official': bool(publisher.get('official'))})
    return out


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found, self.href, self.text = [], None, ''

    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.href, self.text = dict(attrs).get('href'), ''

    def handle_endtag(self, tag):
        if tag == 'a' and self.href: self.found.append((self.href, ' '.join(self.text.split()))); self.href = None

    def handle_data(self, data):
        if self.href: self.text += data


def read_section(section, publisher):
    """Headlines linked from a publisher's own section page. Their dates are only known once the page is opened."""
    if not allowed(section['page'], publisher['domain']): raise Closed('robots.txt closes this page')
    url, body, _ = get(section['page'], publisher['domain'], 'text/html')
    links = Links(); links.feed(body.decode('utf-8', 'replace')); links.close()
    best = {}
    for href, title in links.found:
        link = urljoin(url, href).split('?')[0].split('#')[0]
        if on_domain(link, publisher['domain']) and urlsplit(link).path.startswith(section['path']) and len(title) > 30:
            best[link] = max(best.get(link, ''), clean(title)[:240], key=len)
    return [{'title': title, 'url': link, 'summary': '', 'at': None, 'publisher': publisher['name'],
             'domain': publisher['domain'], 'official': bool(publisher.get('official'))} for link, title in best.items()]


def words(names):
    return re.compile(r'(?<![A-Za-z])(' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r')(?![A-Za-z])', re.I)


def gather(channel, days, log=print):
    """Recent feed items about the wider economy and money between countries, newest first, one per page."""
    topic, skip = words(channel['topics']), words(channel['skip_topics'])
    oldest = dt.datetime.now(IST) - dt.timedelta(days=days)
    seen, out = set(), []
    for publisher in channel['publishers']:
        for url in publisher.get('feeds', []) + publisher.get('sections', []):
            try:
                items = read_feed(url, publisher) if isinstance(url, str) else read_section(url, publisher)
            except Closed as e:
                log(f'Feed skipped: {publisher["name"]} ({e})'); continue
            kept = 0
            for x in items:
                if x['url'] in seen or skip.search(x['title']): continue
                if isinstance(url, str) and (not x['at'] or x['at'] < oldest): continue
                if not topic.search(x['title'] + ' ' + x['summary']): continue
                seen.add(x['url']); out.append(x); kept += 1
            log(f'Feed read: {publisher["name"]}, {len(items)} items, {kept} on topic')
    return sorted(out, key=lambda x: x['at'] or oldest, reverse=True)


# ---------- Pages ----------

class Page(HTMLParser):
    SKIP = {'script', 'style', 'nav', 'footer', 'aside', 'form', 'button', 'noscript', 'figcaption', 'header', 'svg'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip, self.p, self.paras, self.ld, self.in_ld, self.meta = 0, None, [], [], False, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'script' and 'ld+json' in (a.get('type') or ''): self.in_ld = True; self.ld.append('')
        if tag == 'meta': self.meta[(a.get('property') or a.get('name') or '').lower()] = a.get('content') or ''
        if tag in self.SKIP: self.skip += 1
        if tag in ('p', 'h1', 'h2', 'li') and not self.skip: self.p = ''

    def handle_endtag(self, tag):
        if tag == 'script': self.in_ld = False
        if tag in self.SKIP and self.skip: self.skip -= 1
        if tag in ('p', 'h1', 'h2', 'li') and self.p is not None:
            text = ' '.join(self.p.split())
            # A short list line counts only if it states a figure or starts an instruction, not a menu link.
            if len(text) > (80 if tag == 'li' else 40) or (tag == 'li' and len(text) > 15 and (re.search(r'\d', text) or text.count(' ') >= 5)):
                self.paras.append(text)
            self.p = None

    def handle_data(self, data):
        if self.in_ld: self.ld[-1] += data
        elif self.p is not None and not self.skip: self.p += data


def ld_nodes(blocks):
    for block in blocks:
        try:
            queue = [json.loads(block, strict=False)]
        except ValueError:
            continue
        while queue:
            x = queue.pop()
            if isinstance(x, list): queue += x
            elif isinstance(x, dict):
                yield x
                queue += [v for v in x.values() if isinstance(v, (list, dict))]


MONTH_DAY = r'((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, 20\d\d)'


def stated_date(html):
    """The release date a government page prints, such as "Embargoed until release at 8:30 a.m. EST, Wednesday, December 23,
    2026", when it has no article data. A future date (the next release) is never taken for this one."""
    text = clean(re.sub(r'(?is)<(script|style|nav)\b.*?</\1>', ' ', html))
    for pattern in (r'(?i:for (?:immediate )?release|embargoed|released?|published|issued).{0,90}?\b' + MONTH_DAY, r'\b' + MONTH_DAY):
        for found in re.findall(pattern, text[:20000]):
            d = dt.datetime.strptime(found, '%B %d, %Y').replace(hour=12, tzinfo=IST)
            if d.date() <= today(): return d
    return None


def page_text(html):
    page = Page(); page.feed(html); page.close()
    body, published = '', None
    for node in ld_nodes(page.ld):
        text = node.get('articleBody')
        if isinstance(text, str) and len(clean(text)) > len(body): body = clean(text)
        if not published and isinstance(node.get('datePublished'), str): published = when(node['datePublished'])
    published = published or when(page.meta.get('article:published_time', '')) or stated_date(html)
    paras = ' '.join(dict.fromkeys(page.paras))
    # The page's own paragraphs, unless its article data holds more.
    return (body if len(body) > .6 * len(paras) and len(body) > 500 else paras), published


def open_page(item):
    """The page's text and date, or Closed with the reason."""
    if not allowed(item['url'], item['domain']): raise Closed('robots.txt closes this page')
    url, body, charset = get(item['url'], item['domain'], 'text/html')
    try:
        html = body.decode(charset, 'replace')
    except LookupError:
        html = body.decode('utf-8', 'replace')
    text, published = page_text(html)
    if len(text) < 500:
        raise Closed('asks for a captcha or sign-in' if WALL.search(html[:20000]) else f'too little text ({len(text)} characters)')
    return {**item, 'url': url.split('?')[0].split('#')[0], 'text': text[:14000 if item.get('official') else 9000], 'at': published or item.get('at')}


# ---------- Numbers, dates and quotes ----------

SMALL = {w: str(i) for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen '
                                         'fifteen sixteen seventeen eighteen nineteen'.split())}
SMALL.update({w: str(i * 10) for i, w in enumerate('_ _ twenty thirty forty fifty sixty seventy eighty ninety'.split()) if i > 1})
MONTHS = 'january february march april may june july august september october november december'.split()
MONTH = {m: m for m in MONTHS} | {m[:3]: m for m in MONTHS} | {'sept': 'september'}


def flat(text):
    return re.sub(r'[^a-z0-9.%₹]+', ' ', str(text).lower().replace(',', '').replace('’', "'")).strip()


def figures(text):
    """The numbers and months a text states, in one spelling: '1,554' and '1554', 'three' and '3', 'Sept' and 'September'."""
    low = str(text).lower().replace('’', "'")
    low = re.sub(r'(?<=\d),(?=\d)', '', low)
    low = re.sub(r'\b(\d+)-([1-7])/([248])\b', lambda m: f'{int(m[1]) + int(m[2]) / int(m[3]):g}', low)   # the Fed writes 4-1/4 for 4.25
    low = re.sub(r'\b(20\d\d)-(\d\d)-(\d\d)\b', lambda m: f'{m[3]} {MONTHS[int(m[2]) - 1] if 0 < int(m[2]) < 13 else m[2]} {m[1]}', low)
    out = {n.rstrip('0').rstrip('.') if '.' in n else str(int(n)) for n in re.findall(r'(?<![a-z\d.])\d+(?:\.\d+)?', low)}
    for w in re.findall(r'[a-z]+', low):
        # "one" and "may" are too common as ordinary words to count here.
        if w in SMALL and w not in ('one', 'zero'): out.add(SMALL[w])
        if w in MONTH and w != 'may': out.add(MONTH[w])
    return out | {m for m in re.findall(r'\bmay(?= \d{1,4}\b)|(?<=\d )may\b', low)}


def quoted(quote, text):
    q = flat(quote).strip(' .')
    return len(q) >= 20 and q in flat(text)


def around(quote, text):
    """The page's words just before the quote, so a reader can tell who "he" or "the corporation" is."""
    start = ' '.join(quote.split())[:40]
    i = ' '.join(text.split()).find(start)
    return ' '.join(text.split())[max(0, i - 350):i].strip() if i > 0 else ''


def check_facts(facts, sources):
    """Keep the facts whose quote is on the page they name and whose every number is in that quote (or is that page's date)."""
    kept, dropped = [], []
    for f in facts if isinstance(facts, list) else []:
        try:
            src = sources[int(f['source']) - 1]
            claim, quote = clean(f['claim'])[:300], clean(f['quote'])[:400]
            if int(f['source']) < 1: raise IndexError
        except (KeyError, IndexError, TypeError, ValueError):
            dropped.append('a fact with no usable source'); continue
        if not claim or not quoted(quote, src['text']):
            dropped.append(f'quote not on the page: {claim[:90]}'); continue
        extra = figures(claim) - figures(quote)
        if src.get('at'): extra -= figures(src['at'].strftime('%d %B %Y'))
        if extra:
            dropped.append(f'{", ".join(sorted(extra))} not in the quote: {claim[:90]}'); continue
        kept.append({'id': len(kept) + 1, 'source': int(f['source']), 'claim': claim, 'quote': quote, 'around': around(quote, src['text']), 'publisher': src['publisher'], 'url': src['url'],
                     'date': src['at'].date().isoformat() if src.get('at') else '', 'official': src.get('official', False)})
    return kept, dropped


# ---------- A report on the sources, for the "Check sources" workflow ----------

def report(channel, days=5):
    lines = ['# Sources', '', f'Checked {dt.datetime.now(IST):%d %B %Y, %H:%M} India time.', '',
             '| Publisher | Feed | Result | Newest | On topic | First page opened |', '| --- | --- | --- | --- | --- | --- |']
    for publisher in channel['publishers']:
        for url in publisher.get('feeds', []) + publisher.get('sections', []):
            feed = isinstance(url, str)
            row = [publisher['name'], url if feed else url['page'], '', '', '', '']
            try:
                items = read_feed(url, publisher) if feed else read_section(url, publisher)
                dated = [x['at'] for x in items if x['at']]
                row[2], row[3] = f'{len(items)} items', f'{max(dated):%d %b %H:%M}' if dated else 'no dates'
                found = gather({**channel, 'publishers': [{**publisher, 'feeds': [url] if feed else [], 'sections': [] if feed else [url]}]}, days, log=lambda *_: None)
                row[4] = str(len(found))
                try:
                    page = open_page((found or items)[0]) if items else None
                    row[5] = f'{len(page["text"])} characters, dated {page["at"]:%d %b %Y}' if page and page['at'] else ''
                except Closed as e:
                    row[5] = f'skipped: {e}'
            except Closed as e:
                row[2] = f'skipped: {e}'
            lines.append('| ' + ' | '.join(c.replace('|', '/') for c in row) + ' |')
    lines += ['', '## Recent items on topic', '']
    for x in gather(channel, days, log=lambda *_: None)[:120]:
        lines.append(f'- {x["at"].strftime("%d %b") if x["at"] else "date on page"}, {x["publisher"]}: {x["title"]}  <{x["url"]}>')
    return '\n'.join(lines) + '\n'
