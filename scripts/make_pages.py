"""Fill the website templates for one channel and write them to docs/.

Usage: python scripts/make_pages.py --brand "Perpetual Happiness" --org scb-media --repo perpetual-happiness \
         --tagline "Indian practices, explained with research" [--amazon-tag yourtag-21]
"""
import argparse, datetime, html, pathlib, re, shutil

root = pathlib.Path(__file__).resolve().parent.parent
p = argparse.ArgumentParser()
p.add_argument('--brand', required=True)
p.add_argument('--org', required=True)
p.add_argument('--repo', required=True)
p.add_argument('--tagline', default='')
p.add_argument('--amazon-tag', default='')
a = p.parse_args()
for name, value in (('org', a.org), ('repo', a.repo)):
    if not re.fullmatch(r'[A-Za-z0-9._-]+', value):
        raise SystemExit(f'--{name} may hold only letters, digits, dot, dash and underscore')
if a.amazon_tag and not re.fullmatch(r'[A-Za-z0-9-]+', a.amazon_tag):
    raise SystemExit('--amazon-tag looks wrong; it should look like yourtag-21')
values = {
    'BRAND': html.escape(a.brand), 'TAGLINE': html.escape(a.tagline), 'ORG': a.org, 'REPO': a.repo,
    'AMAZON_TAG': a.amazon_tag, 'DATE': datetime.date.today().strftime('%d %B %Y'),
}
out = root / 'docs'
out.mkdir(exist_ok=True)
names = ['index.html', 'privacy.html'] + (['links.html'] if a.amazon_tag else [])
for name in names:
    text = (root / 'templates' / name).read_text()
    for key, value in values.items():
        text = text.replace('{{' + key + '}}', value)
    (out / name).write_text(text)
    print('wrote docs/' + name)
if not (out / 'style.css').exists():
    shutil.copy(root / 'templates' / 'style.css', out / 'style.css')
