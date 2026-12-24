"""Writes output/source-check.md: which feeds, official figures and pages can be read today. For the "Check sources" workflow."""
import json
import os
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import money, news

channel = yaml.safe_load(Path('channel.yml').read_text(encoding='utf-8'))
log = []
pages, _, _ = money.pages(log=log.append)
lines = ['## Official figures and Money Flow', ''] + [f'- {x}' for x in log] + ['']
for p in pages: lines += [f'**{p["publisher"]}** ({p["at"]:%d %b %Y}): {p["text"][:900]}', '']
event = os.getenv('GITHUB_EVENT_PATH')
wanted = ((json.loads(Path(event).read_text()).get('inputs') or {}).get('pages') or '').split() if event else sys.argv[1:]
for url in wanted[:20]:
    pub = next((p for p in channel['publishers'] if news.on_domain(url, p['domain'])), None)
    if not pub: lines.append(f'- {url}: not a publisher in channel.yml'); continue
    try:
        page = news.open_page({'url': url, 'publisher': pub['name'], 'domain': pub['domain'], 'official': bool(pub.get('official')), 'title': '', 'at': None})
        lines += [f'### {pub["name"]}, {page["at"]:%d %b %Y}' if page['at'] else f'### {pub["name"]}, no date', url, '', page['text'][:3500], '']
    except news.Closed as e:
        lines.append(f'- {url}: {e}')
Path('output').mkdir(exist_ok=True)
Path('output/source-check.md').write_text(news.report(channel) + '\n' + '\n'.join(lines) + '\n')
print('Report written.')
