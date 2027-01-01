"""The checks that stand between a page and a Reel. Run: python -m unittest discover tests"""
import copy, datetime as dt, json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import money, music, news, reel, rules, sums, trends, turns

D = dt.date
POINTS = [(D(2026, 12, 14), 4.86), (D(2026, 12, 15), 4.84), (D(2026, 12, 16), 4.90), (D(2026, 12, 17), 4.99), (D(2026, 12, 18), 4.98), (D(2026, 12, 21), 5.02), (D(2026, 12, 22), 5.02), (D(2026, 12, 23), 5.03)]


def item(i, week, month, day='2026-12-23'):
    return {'id': i, 'freshness': 'current', 'flow_windows': {'status': 'ok', 'as_of': day, 'week': {'signal': week}, 'month': {'signal': month}}}


FEED = {'items': [item('us_treasury', 'outflow_fading', 'outflow'), item('india_etf', 'outflow', 'unclear'), item('nifty50', 'inflow', 'inflow'), item('gold_etf', 'unclear', 'unclear')]}
FACTS = [
    {'id': 1, 'claim': 'The US 10-year yield was 5.03% on 23 December 2026, up from 4.84% on 15 December 2026', 'quote': 'was 5.03% on 23 December 2026, up from 4.84% on 15 December 2026', 'publisher': 'US Treasury', 'date': '2026-12-23', 'url': 'u', 'fresh': True, 'series': 'us10y'},
    {'id': 2, 'claim': 'US prices in November were 3.8% higher than a year earlier', 'quote': 'the price index for November increased 3.8 percent', 'publisher': 'US Bureau of Economic Analysis', 'date': '2026-12-23', 'url': 'u', 'fresh': True, 'official': True},
    {'id': 3, 'claim': 'Money left long-term US government bonds over the last week and month', 'quote': 'Long-term US government bonds: money left', 'publisher': 'Money Flow', 'date': '2026-12-23', 'url': 'u', 'fresh': True, 'flow': ['Long-term US government bonds'], 'needs_second': False},
    {'id': 4, 'claim': 'Money left Indian shares over the last week', 'quote': 'Indian shares: money left over the last week', 'publisher': 'Money Flow', 'date': '2026-12-23', 'url': 'u', 'fresh': True, 'flow': ['Indian shares'], 'needs_second': True},
    {'id': 5, 'claim': 'US inflation figures are due on 13 January 2027', 'quote': 'US consumer price inflation (CPI) is due on 13 January 2027', 'publisher': 'Agency calendars', 'date': '2026-12-24', 'url': 'u', 'fresh': True, 'official': True}]
DATA = {'figures': {'us10y': [[d.isoformat(), v] for d, v in POINTS]}, 'flow': [{'name': n, 'week': 'out', 'month': 'out', 'date': '2026-12-23', 'confirmed': True} for n in ('Long-term US government bonds', 'Indian shares')]}


def good():
    say = 'The American government now pays more to borrow for ten years than it did a week ago, and that reaches India too in time.'
    v = [({'type': 'line', 'series': 'us10y', 'days': 8, 'mark': 5}, [1]), ({'type': 'number', 'value': '3.8%', 'label': 'US prices, one year to November'}, [2]), ({'type': 'flow', 'rows': ['Long-term US government bonds']}, [3, 1]),
         ({'type': 'chain', 'steps': ['US rates rise', 'The dollar pays more', 'Imports cost more rupees']}, [1]), ({'type': 'timeline', 'points': [{'date': '23 Dec 2026', 'label': 'US rate at 5.03%'}, {'date': '13 Jan 2027', 'label': 'US inflation'}]}, [1, 5])]
    scenes = [{'heading': 'America pays above 5% to borrow', 'body': 'The rate was 4.84% on 15 December', 'narration': say, 'facts': f, 'visual': x} for x, f in v]
    scenes[1].update(heading='US prices are up 3.8% in a year', body='Official figure for November', narration='Prices in America rose 3.8% in the year to November, so the central bank there still has work to do, and money there still pays more.'); scenes[2].update(heading='Money left long US bonds', body='Over the week and the month')
    scenes[4].update(heading='New US price figures come in January', body='From the US labour statistics office', narration='The next official price figures from America are due on 13 January 2027, so that is the date to know, and not before.')
    return {'story': 'US 10-year rate back above 5%', 'caption_hook': 'America now pays above 5% to borrow for ten years', 'caption': 'The US 10-year yield was 5.03% on 23 December.', 'scenes': scenes}


class Money(unittest.TestCase):
    def setUp(self): self.table = money.rows(FEED, {'us10y': POINTS})

    def test_a_row_is_confirmed_only_by_an_official_figure_that_agrees(self):
        self.assertTrue(self.table['us_treasury']['confirmed'])      # money left bonds and the yield rose
        self.assertFalse(self.table['india_etf']['confirmed'])       # nothing official to compare with
        falling = [(d, -v) for d, v in POINTS]
        self.assertFalse(money.rows(FEED, {'us10y': falling})['us_treasury']['confirmed'])
        self.assertFalse(money.rows(FEED, {'us10y': POINTS[:2]})['us_treasury']['confirmed'])   # too old to compare

    def test_a_week_old_dollar_figure_can_confirm_a_month_but_not_a_week(self):
        points = [(D(2026, 11, 18), 123.1), (D(2026, 12, 11), 125.2), (D(2026, 12, 18), 125.9)]
        def dollar(week): return money.rows({'items': [item('dollar_etf', week, 'inflow', '2026-12-24')]}, {'dollar': points})['dollar_etf']['confirmed']
        self.assertTrue(dollar('unclear')); self.assertFalse(dollar('inflow'))

    def test_only_known_rows_with_a_direction_are_used(self): self.assertEqual(set(self.table), {'us_treasury', 'india_etf'})

    def test_the_page_says_which_rows_need_a_second_source_and_never_gives_a_market_price(self):
        text = money.flow_page(self.table)['text']
        self.assertIn('Indian shares: money left over the last week and money showed no clear direction over the last month, to 23 December 2026. ' + money.UNCONFIRMED, text)
        self.assertNotIn(money.UNCONFIRMED, text.split('Indian shares')[0])

    def test_series_sentences_are_right(self):
        text = money.series_page('us10y', POINTS)['text']
        self.assertIn('was 5.03% on 23 December 2026, up from 4.90% on 16 December 2026', text)
        self.assertIn('up from 4.84% on 15 December 2026, the lowest day', text)

    def test_old_series_and_feeds_are_left_out(self):
        keep = money.treasury, money.fed_table
        money.treasury = lambda log: {'us10y': {D(2020, 1, 2): 2.0}}; money.fed_table = lambda u: {}
        try: self.assertEqual(money.official(lambda *_: None), {})
        finally: money.treasury, money.fed_table = keep


class Rules(unittest.TestCase):
    def test_advice_forecasts_names_and_levels_are_caught(self):
        for text in ('Investors should wait', 'It is a good time to enter', 'The rupee could fall further', 'Analysts expect gold, which may rise', 'Rates are likely to go up', 'Buy gold now', 'Reliance Industries fell',
                     'NIFTYBEES saw buying', 'The Nifty 50 closed at 26,140', 'It gave investors a 12% return', 'Smart money is leaving', 'A bullish week', 'Consider buying bonds', 'Hedge funds sold', 'Follow for more',
                     'Tata shares fell', 'If you had invested in 2020', 'More upside ahead', 'Oil is heading higher'):
            self.assertTrue(rules.broken(text, 'Intel Invest'), text)

    def test_plain_news_passes(self):
        for text in ('The Federal Reserve raised its rate on 9 December to a range of 4 to 4.25%', 'Foreign investors put ₹30,684 crore into Indian shares up to 18 December', 'The rupee closed lower for a sixth day', 'Intel Invest',
                     'US inflation figures are due on 13 January', 'Money left long-term US government bonds this week', 'Brent crude is above $90 a barrel', rules.SPOKEN, 'A stronger dollar makes imports cost more rupees', rules.FLOW_NOTE.replace('it is not a forecast', '')):
            self.assertEqual(rules.broken(text, 'Intel Invest'), [], text)


class Script(unittest.TestCase):
    def found(self, change, facts=FACTS):
        d = copy.deepcopy(good()); change(d); return ' '.join(reel.problems(d, facts, DATA))

    def test_a_sound_script_passes(self): self.assertEqual(reel.problems(good(), FACTS, DATA), [])

    def test_unsupported_numbers_are_caught_everywhere(self):
        self.assertIn('60', self.found(lambda d: d['scenes'][1].__setitem__('heading', 'Prices rose for 60 months')))
        self.assertIn('4.1', self.found(lambda d: d['scenes'][1]['visual'].__setitem__('value', '4.1%')))
        self.assertIn('2029', self.found(lambda d: d['scenes'][4]['visual']['points'][1].__setitem__('date', '13 Jan 2029')))
        self.assertIn('caption', self.found(lambda d: d.__setitem__('caption', 'It is now 7%.')))

    def test_a_level_must_have_been_passed_the_way_it_says(self):
        self.assertIn('6 ', self.found(lambda d: d['scenes'][0].__setitem__('heading', 'America pays above 6% to borrow')))
        self.assertEqual(reel.rounded('under 5%', {'5.03'}), set()); self.assertEqual(reel.rounded('above 5%', {'5.03'}), {'5'}); self.assertEqual(reel.rounded('under 93', {'92.83'}), {'93'})

    def test_a_money_flow_row_without_confirmation_needs_a_second_source(self):
        def use(d): d['scenes'][2].update(facts=[4], visual={'type': 'flow', 'rows': ['Indian shares']}, heading='Money left Indian shares')
        self.assertIn('second source', self.found(use))
        def with_second(d): use(d); d['scenes'][2]['facts'] = [4, 2]
        self.assertNotIn('second source', self.found(with_second))

    def test_charts_and_rows_need_their_own_facts(self):
        self.assertIn('own series', self.found(lambda d: d['scenes'][1].__setitem__('visual', {'type': 'line', 'series': 'us10y', 'days': 8})))
        self.assertIn('not available', self.found(lambda d: d['scenes'][0]['visual'].__setitem__('series', 'brent')))
        self.assertIn('not in a Money Flow fact', self.found(lambda d: d['scenes'][2]['visual'].__setitem__('rows', ['Indian shares'])))
        self.assertIn('not a Money Flow row', self.found(lambda d: d['scenes'][2]['visual'].__setitem__('rows', ['Gold'])))

    def test_labels_and_jargon(self):
        self.assertIn('only a label', self.found(lambda d: d['scenes'][3].__setitem__('heading', 'What it means for India')))
        self.assertIn('foreign investors', self.found(lambda d: d['scenes'][3].__setitem__('body', 'FPIs sold this week')))

    def test_the_news_itself_must_be_fresh(self): self.assertIn('fresh', self.found(lambda d: None, [{**f, 'fresh': False} for f in FACTS]))

    def test_the_caption_carries_the_disclaimer_the_sources_and_the_flow_note(self):
        c = reel.finish(good(), FACTS, DATA)['caption']
        for part in (rules.DISCLAIMER, rules.FLOW_NOTE, 'US Treasury (23 Dec 2026)'): self.assertIn(part, c)
        self.assertLess(len(c), 2200)


class Facts(unittest.TestCase):
    PAGE = {'publisher': 'Example', 'url': 'https://example.com', 'text': 'The Committee decided to raise the target range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4 percent.', 'at': dt.datetime(2026, 12, 9, tzinfo=news.IST)}

    def test_the_feds_fractions_are_read(self):
        f = {'source': 1, 'quote': 'decided to raise the target range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4 percent', 'claim': 'The Fed raised its rate to a range of 4 to 4.25 percent on 9 December 2026'}
        self.assertEqual(len(news.check_facts([f], [self.PAGE])[0]), 1)
        self.assertEqual(news.check_facts([{**f, 'claim': 'The Fed raised its rate to 4.5 percent'}], [self.PAGE])[0], [])
        self.assertEqual(news.check_facts([{**f, 'quote': f['quote'].replace('raise', 'lower')}], [self.PAGE])[0], [])

    def test_only_the_publishers_own_site_is_opened(self):
        for url in ('http://bea.gov/a', 'https://bea.gov.evil.example/a', 'https://evil.example/bea.gov', 'file:///etc/passwd'): self.assertFalse(news.on_domain(url, 'bea.gov'))
        self.assertTrue(news.on_domain('https://www.bea.gov/news', 'bea.gov'))

    def test_a_release_date_is_found_on_a_government_page(self):
        self.assertEqual(news.stated_date('<p>Next release: January 28, 2099.</p><p>EMBARGOED UNTIL RELEASE AT 8:30 a.m. EST, Wednesday, December 23, 2020</p><p>Next release: January 28, 2099</p>').date(), D(2020, 12, 23))


class Edits(unittest.TestCase):
    def setUp(self):
        self.keep = reel.verdict; self.old = reel.finish(good(), FACTS, DATA); self.old['made_on'] = '2026-12-20'

    def tearDown(self): reel.verdict = self.keep

    def test_exact_words_are_used_and_checked(self):
        reel.verdict = lambda *a: (True, [])
        d = reel.revise(copy.deepcopy(self.old), edits='4 heading: Imports cost more rupees || caption: The yield was 5.03%.')
        self.assertEqual((d['scenes'][3]['heading'], d['caption_text'], d['made_on'], d['second_check'], d['data']), ('Imports cost more rupees', 'The yield was 5.03%.', '2026-12-20', True, DATA))
        for bad in ('4 body: It costs 900 crore', '4 heading: Good time to buy gold'):
            with self.assertRaises(reel.NoNews): reel.revise(copy.deepcopy(self.old), edits=bad)

    def test_a_day_without_the_second_model_is_said_on_the_draft(self):
        def spent(*a): raise reel.LimitReached('x')
        reel.verdict = spent
        d = reel.revise(copy.deepcopy(self.old), edits='4 heading: Imports cost more rupees')
        self.assertFalse(d['second_check']); self.assertIn('checked by code only', reel.sources_page(d))


class Listening(unittest.TestCase):
    """The voice must reach the script's last word. The recogniser itself is replaced here."""
    SCRIPT = 'The rupee closed lower for a sixth day. Foreign investors sold Indian shares on Tuesday. ' + rules.SPOKEN

    def said(self, heard, abrupt=False, there=True):
        import listen, numpy as np
        x = np.random.default_rng(1).normal(0, .1, 16000 * 12).astype(np.float32)
        if not abrupt: x[-3200:] *= .001
        keep = listen.load, listen.recogniser
        listen.load, listen.recogniser = (lambda a: x), (lambda: (lambda piece: heard) if there else None)
        try: return listen.check('voice.wav', self.SCRIPT, [1])[0]
        finally: listen.load, listen.recogniser = keep

    def test_a_whole_reading_passes_even_if_the_file_ends_on_its_last_sound(self):
        self.assertEqual(self.said(self.SCRIPT), ''); self.assertEqual(self.said(self.SCRIPT, abrupt=True), '')

    def test_a_cut_or_shortened_reading_is_refused(self):
        self.assertTrue(self.said(self.SCRIPT.replace('advice.', 'advi'), abrupt=True)); self.assertTrue(self.said(self.SCRIPT.replace('not investment advice.', '')))
        self.assertTrue(self.said(self.SCRIPT.replace('Foreign investors sold Indian shares on Tuesday. ', ''))); self.assertTrue(self.said('', abrupt=True, there=False))

    def test_a_film_is_timed_from_the_voice_alone(self):
        import align, listen
        keep = listen.check, listen.last_sound, align.sphinx, reel.duration
        listen.check, align.sphinx = (lambda *a: ('', '')), (lambda *a: [])
        listen.last_sound = lambda a: 28.2 if a == 'voice.wav' else 29.1   # the film's own compression can leave a sound at 29.1
        try:
            reel.duration = lambda a: 30.46
            reel.check_film('reel.mp4', self.SCRIPT, 'voice.wav')
            reel.duration = lambda a: 29.0
            with self.assertRaises(RuntimeError): reel.check_film('reel.mp4', self.SCRIPT, 'voice.wav')
        finally: listen.check, listen.last_sound, align.sphinx, reel.duration = keep


class Aligning(unittest.TestCase):
    def test_dollars_come_after_the_billion(self):
        import align
        self.assertEqual(align.money_last([['over'], ['seven', 'hundred', 'dollars'], ['billion'], ['of', 'it']], ['over', '$700', 'billion?', 'of it']), [['over'], ['seven', 'hundred'], ['billion', 'dollars'], ['of', 'it']])
        self.assertEqual(align.money_last([['five', 'dollars'], ['each']], ['$5', 'each']), [['five', 'dollars'], ['each']])


class Drawing(unittest.TestCase):
    def test_long_figures_and_headings_fit_their_space(self):
        import draw
        for text, width, size, least, lines in (('₹30,684 crore', 820, 200, 60, 1), ('Foreign investors put in ₹1,56,489 crore', 940, 94, 56, 3), ('US prices, year to November', 700, 48, 24, 1)):
            f = draw.fit(text, width, size, least, lines); rows = draw.wrap(text, f, width)
            self.assertLessEqual(len(rows), lines); self.assertLessEqual(max(f.getlength(r) for r in rows), width)


class Publishing(unittest.TestCase):
    def test_only_the_approved_video_goes_out(self):
        import hashlib, json, os, tempfile
        keep, env = reel.OUT, dict(os.environ); reel.OUT = Path(tempfile.mkdtemp())
        d = reel.finish(good(), FACTS, DATA)
        (reel.OUT / 'script.json').write_text(json.dumps(d)); (reel.OUT / 'caption.txt').write_text(d['caption']); (reel.OUT / 'reel.mp4').write_bytes(b'approved')
        try:
            with self.assertRaises(RuntimeError): reel.reviewed()           # the switch is off
            os.environ['ENABLE_PUBLISH'] = 'true'; os.environ['APPROVED_SHA256'] = hashlib.sha256(b'approved').hexdigest()
            self.assertEqual(reel.reviewed()['story'], d['story'])
            (reel.OUT / 'reel.mp4').write_bytes(b'another')
            with self.assertRaises(RuntimeError): reel.reviewed()
        finally: reel.OUT = keep; os.environ.clear(); os.environ.update(env)


class Song(unittest.TestCase):
    """Instagram adds a calm song without singing, and a song never stops a post or doubles it."""
    A, B = ({'audio_id': str(n) * 9, 'title': name, 'display_artist': 'Somebody', 'duration_in_ms': 150000, 'download_url': None} for n, name in ((1, 'Steady (Instrumental)'), (2, 'Peaceful Piano')))

    def chosen(self, rows, published=(), hear=lambda u: None):
        return music.pick(lambda *a: {'data': rows}, 't', '1', list(published), hear=hear, log=lambda x: None)

    def test_which_songs_fit(self):
        t = lambda title, artist='Somebody', ms=150000: {'title': title, 'display_artist': artist, 'duration_in_ms': ms}
        for x in ('Steady (Instrumental)', 'Café Noir (Instrumental)', 'Soft Murmurs'): self.assertTrue(music.fits(t(x)), x)
        for x in ('Money Rain (Instrumental)', 'Raag Yaman', 'Tum (From "A Film")', 'दिल', 'Christmas Lofi', 'Glow (feat. Ann)', 'Bitcoin Beat'): self.assertFalse(music.fits(t(x)), x)
        self.assertFalse(music.fits(t('Loop', ms=12000))); self.assertFalse(music.instrumental(t('Feeling Good')))

    def test_the_pick(self):
        self.assertEqual(self.chosen([self.A, self.B])['audio_id'], '1' * 9)
        self.assertEqual(self.chosen([self.A, self.B], [{'music': {'audio_id': '1' * 9}}])['audio_id'], '2' * 9)       # no repeats
        self.assertIn('none', self.chosen([{**self.A, 'title': 'Feeling Good'}]))                                        # not heard, so it may be sung
        calm = {'start': -25., 'whole': -19., 'beat': .2}
        self.assertEqual(self.chosen([{**self.A, 'title': 'Soft Murmurs'}], hear=lambda u: calm)['title'], 'Soft Murmurs')
        for x in ({'beat': 1.3}, {'whole': -30.}, {'start': -50.}, {'start': -36.}):
            self.assertEqual(self.chosen([{**self.A, 'download_url': 'x'}, self.B], hear=lambda u: {**calm, **x} if u else calm)['audio_id'], '2' * 9, x)
        def refuse(*a): raise RuntimeError('HTTP 400 from graph.facebook.com')
        self.assertIn('refused', music.pick(refuse, 't', '1', [], log=lambda x: None)['none'])
        self.assertEqual(json.loads(music.configuration({'audio_id': '7'})), {'audio_id': '7', 'audio_volume': 30, 'video_volume': 100})

    def post(self, d, refuse=lambda p: False, broken=lambda p: False):
        """publish_instagram with a pretend Instagram: the container requests it got, how often it published, and what was recorded."""
        import os, tempfile
        folder = Path(tempfile.mkdtemp()); (folder / 'reel.mp4').write_bytes(b'v'); (folder / 'cover.jpg').write_bytes(b'c')
        asks, out, state, env = [], [], {'published': [], 'pending': None}, dict(os.environ)
        def graph(method, path, t, params=None):
            if path == 'ig_audio': return {'data': [self.A]}
            if path.endswith('/media_publish'): out.append(params); return {'id': '55'}
            if method == 'POST':
                asks.append(params)
                if refuse(params): raise RuntimeError('HTTP 400 from graph.facebook.com')
                return {'id': str(len(asks) - 1)}
            return {'status_code': 'ERROR' if broken(asks[int(path)]) else 'FINISHED'} if path.isdigit() and int(path) < len(asks) else {'username': 'x'}
        keep = reel.graph, reel.cloud, reel.persist, turns.plan
        reel.graph, reel.cloud, reel.persist, turns.plan = graph, (lambda *a, **k: {'secure_url': 'https://res.example/x'}), (lambda s: None), (lambda sha=None: None)
        os.environ.update(IG_ACCESS_TOKEN='t', IG_USER_ID='99')
        try: reel.publish_instagram(state, d, folder / 'reel.mp4')
        finally: reel.graph, reel.cloud, reel.persist, turns.plan = keep; os.environ.clear(); os.environ.update(env)
        self.assertEqual(len(out), 1); self.assertIsNone(state['pending'])
        return asks, state['published'][0]

    def test_posting_with_and_without_a_song(self):
        old = {'caption': 'c', 'story': 's', 'topic': 's', 'made_on': '2026-12-31'}; new = {**old, 'tune': False}
        has = lambda p: 'audio_configuration' in p
        asks, record = self.post(new); self.assertEqual([has(p) for p in asks], [True]); self.assertEqual(record['music']['title'], 'Steady (Instrumental)')
        asks, record = self.post(old); self.assertEqual([has(p) for p in asks], [False]); self.assertNotIn('music', record)   # it has a tune of its own
        asks, record = self.post(new, refuse=has); self.assertEqual([has(p) for p in asks], [True, False]); self.assertNotIn('music', record); self.assertIn('cover_url', asks[-1])
        asks, record = self.post(new, broken=has); self.assertEqual([has(p) for p in asks], [True, False]); self.assertNotIn('music', record)
        asks, record = self.post(new, refuse=lambda p: 'cover_url' in p); self.assertEqual(len(asks), 3); self.assertNotIn('cover_url', asks[-1])


class Checker(unittest.TestCase):
    """The independent check counts only if it went line by line and found every line at the right stage."""

    def test_verdict(self):
        line = {'line': 'x', 'supported': True, 'same_stage': True}; ask = reel.ask_json

        def verdict(reply):
            reel.ask_json = lambda *a: reply
            try: return reel.verdict(FACTS, good())[0]
            finally: reel.ask_json = ask
        self.assertTrue(verdict({'lines': [line] * 14, 'pass': True, 'issues': []}))
        self.assertFalse(verdict({'lines': [line] * 13 + [{**line, 'supported': False}], 'pass': True, 'issues': []}))
        self.assertFalse(verdict({'lines': [], 'pass': True, 'issues': []})); self.assertFalse(verdict('yes'))

    def test_a_spare_is_also_read_for_what_may_go_out_of_date(self):
        ask, asked = reel.ask_json, []
        reel.ask_json = lambda prompt, role: asked.append(prompt) or 'no'
        try: reel.verdict(FACTS, good()); reel.verdict(FACTS, good(), True)
        finally: reel.ask_json = ask
        self.assertNotIn('SPARE', asked[0]); self.assertIn('SPARE', asked[1])

    def test_only_a_spare_waits_for_the_second_model(self):
        ask = reel.ask_json
        def none_left(*a): raise reel.LimitReached('used up')
        reel.ask_json = none_left
        try: self.assertEqual(reel.second_model(FACTS, good()), ([], False)); self.assertTrue(reel.second_model(FACTS, good(), True)[0])
        finally: reel.ask_json = ask


class SecondAI(unittest.TestCase):
    """OpenRouter steps in when Gemini has no free requests left or stays busy, and only with a key."""

    def ask(self, trouble, key, role='writer'):
        import contextlib, io, os
        from unittest import mock
        def refuse(model, body): raise RuntimeError(trouble)
        class Reply:
            def json(self): return {'choices': [{'message': {'content': 'Here it is: {"a": 1}'}}]}
        asked = []
        with mock.patch.object(reel, 'gemini', refuse), mock.patch.object(reel, 'SPENT', set()), mock.patch.object(reel.time, 'sleep', lambda s: None), contextlib.redirect_stdout(io.StringIO()), \
             mock.patch.object(reel, 'safe_request', lambda method, url, **k: asked.append(k['json']['model']) or Reply()), mock.patch.dict(os.environ, {'OPENROUTER_API_KEY': key, 'OPENROUTER_MODELS': 'a/b:free,c/d:free'}):
            return reel.ask_json('x', role), asked

    def test_it_steps_in(self):
        spent, busy = 'HTTP 429 from x; code 429; limit GenerateRequestsPerDayPerProject', 'HTTP 503 from x; code 503'
        self.assertEqual(self.ask(spent, 'k'), ({'a': 1}, ['a/b:free'])); self.assertEqual(self.ask(busy, 'k', 'checker'), ({'a': 1}, ['c/d:free']))   # another model reads what the first one wrote
        with self.assertRaises(reel.LimitReached): self.ask(spent, '')
        with self.assertRaisesRegex(RuntimeError, 'stayed busy'): self.ask(busy, '')
        with self.assertRaises(reel.LimitReached): self.ask(spent, 'k', 'sorter')


class Keys(unittest.TestCase):
    """The weekly check fails when something needs a person, and only warns when a way round is left."""

    def run_part(self, part, replies, env):
        import os
        from unittest import mock
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
        import check_keys
        class Reply:
            def __init__(self, x): self.x = x
            def json(self): return self.x
        def ask(method, url, **k):
            self.assertEqual(method, 'GET'); reply = next(v for piece, v in replies.items() if piece in url)
            if isinstance(reply, Exception): raise reply
            return Reply(reply)
        with mock.patch.dict(os.environ, env), mock.patch.object(reel, 'safe_request', ask): return getattr(check_keys, part)()

    def test_a_retired_model(self):
        every = {m.strip() for names in reel.MODELS.values() for m in names.split(',')} | {'gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts'}
        told = lambda names: self.run_part('writers', {'models': {'models': [{'name': 'models/' + n} for n in names]}}, {'GEMINI_API_KEY': 'x'})
        self.assertEqual([x[0] for x in told(every)], ['notice']); self.assertEqual({x[0] for x in told(every - {'gemini-3.7-flash'})}, {'warning'})
        self.assertIn(('error', 'Gemini no longer lists for the voice: gemini-3.8-flash-tts, gemini-3.8-flash-lite-tts.'), told({x for x in every if 'tts' not in x}))

    def test_the_spare_ai(self):
        self.assertIn('No spare AI yet', self.run_part('spare_ai', {}, {'OPENROUTER_API_KEY': ''})[0][1])
        env = {'OPENROUTER_API_KEY': 'x', 'OPENROUTER_MODELS': 'a/b:free,c/d:free'}
        told = lambda *ids: self.run_part('spare_ai', {'v1/key': {}, 'v1/models': {'data': [{'id': i} for i in ids]}}, env)[0][0]
        self.assertEqual((told('a/b:free', 'c/d:free'), told('a/b:free'), told()), ('notice', 'warning', 'error'))
        with self.assertRaisesRegex(RuntimeError, '401'): self.run_part('spare_ai', {'v1/key': RuntimeError('HTTP 401 from openrouter.ai; code 401')}, env)

    def test_the_song_search_only_warns(self):
        env = {'IG_ACCESS_TOKEN': 'x', 'IG_USER_ID': '1'}
        self.assertEqual(self.run_part('songs', {'ig_audio': {'audio': [{'title': 'a'}]}}, env)[0][0], 'notice')
        self.assertEqual(self.run_part('songs', {'ig_audio': RuntimeError('HTTP 400')}, env)[0][0], 'warning')


FED_PAGE = ('2026 Date | Increase | Decrease | Level (%) | // December 10 | 25 | 0 | 4.00-4.25 | // September 17 | 25 | 0 | 3.75-4.00 | // Back to year navigation '
            '2025 Date | Increase | Decrease | Level (%) | // December 11 | 0 | 25 | 3.50-3.75 | // October 30 | 0 | 25 | 3.75-4.00 | // September 18 | 0 | 25 | 4.00-4.25 | // Back to year navigation '
            '2020 Date | Increase | Decrease | Level (%) | // March 16 | 0 | 100 | 0-0.25 | // March 4 * | 0 | 50 | 1.00-1.25 | // Back to year')


class Trends(unittest.TestCase):
    def test_fed_table(self):
        rows = trends.fed_changes(FED_PAGE)
        self.assertEqual(rows[-1], (dt.date(2026, 12, 10), 4.0, 4.25))
        self.assertEqual(rows[1], (dt.date(2020, 3, 16), 0.0, 0.25))
        self.assertEqual(trends.fed_medians('2026 | 2027 | 2028 | 2029 | Longer run | Federal funds rate | 4.1 | 4.6 | 4.1 | 3.6 | 3.4 | 4.1 |'), {2026: 4.1, 2027: 4.6, 2028: 4.1, 2029: 3.6})

    def test_month_ends_leave_out_the_running_month(self):
        this = trends.today().replace(day=1); last = this - dt.timedelta(days=1)
        self.assertEqual(trends.month_ends([(last - dt.timedelta(days=3), 1.0), (last, 2.0), (this, 3.0)], 4), [(last, 2.0)])

    def test_forecasts_only_as_someones_and_never_for_an_asset(self):
        self.assertEqual(rules.broken('Its own officials forecast 4.6% by the end of 2027.', forecast=True), [])
        self.assertEqual(rules.broken('Forecasters surveyed by the RBI expect 94 by the end of March.', forecast=True), [])
        for x in ('The forecast is 95 rupees.', 'Forecasters surveyed by the RBI see gold higher: that is their forecast.', 'Officials say shares will rise.'):
            self.assertTrue(rules.broken(x, forecast=True), x)
        self.assertTrue(rules.broken('Officials forecast 4.6% by the end of 2027.'))   # not in a news edition
        self.assertEqual(rules.broken('Nobody publishes a consensus forecast for this one.'), [])

    def test_kept_records_are_whole(self):
        for r in trends.KEPT['foreign_investors'] + trends.KEPT['background']:
            self.assertTrue(r['url'].startswith('https://') and r['domain'] in r['url'] and len(r['quote']) > 20, r)
        for r in trends.KEPT['foreign_investors']: self.assertEqual(r['crore'] > 0, r['shown'].startswith('+'))
        self.assertTrue(set(trends.KEPT['rupee_forecast']) >= {'whose', 'publisher', 'url', 'published', 'read_on', 'good_until', 'points'})


class Reasons(unittest.TestCase):
    CARD = {'type': 'reasons', 'title': 'When new bonds pay more', 'rows': [{'when': 'At first', 'what': 'Older bonds lose value, on paper', 'effect': 'down'}, {'when': 'Over time', 'what': 'Higher interest draws buyers back', 'effect': 'up'}]}

    def test_reasons_need_background_and_readable_rows(self):
        self.assertEqual(reel.visual_problems(self.CARD, [{'background': True}]), [])
        self.assertIn('background', ' '.join(reel.visual_problems(self.CARD, [{}])))
        self.assertIn('not readable', ' '.join(reel.visual_problems({**self.CARD, 'rows': [{'when': 'Soon', 'what': 'x', 'effect': 'sure'}] * 2}, [{'background': True}])))

    def test_its_words_are_checked_like_any_other(self):
        self.assertIn('Over time: Higher interest draws buyers back', reel.visual_strings(self.CARD))

    def test_background_sources_are_named_once_each(self):
        f = [{'publisher': 'St. Louis Fed', 'date': d, 'background': True} for d in ('2023-02-09', '2026-10-07')]
        self.assertEqual(reel.on_screen_source(f), 'Background: St. Louis Fed, 2023 and 2026')


class Question(unittest.TestCase):
    """A question Reel: three or four scenes, a question first, and sums done by code."""
    def setUp(self):
        self.facts = [{**f, 'id': n} for n, f in enumerate(sums.facts({'loan': 100000, 'rate': 10, 'years': 3}, D(2026, 12, 25)), 1)]
        self.data = {**DATA, 'edition': 'question'}
        self.d = {'story': 'Is a 10% flat loan really 10%?', 'caption_hook': "A 10% flat rate isn't 10%", 'caption': 'On this loan it is about 17.9% on the amount still owed.', 'scenes': [
            {'heading': 'Is a 10% bike loan really 10%?', 'body': 'The same payments, said in two ways', 'narration': 'Is a 10 percent bike loan really 10 percent? Not if that is a flat rate.', 'facts': [3],
             'visual': {'type': 'bars', 'unit': '%', 'bars': [{'label': 'Flat rate', 'value': 10}, {'label': 'On what you still owe', 'value': 17.9}]}},
            {'heading': 'A flat rate forgets what you repaid', 'body': 'Interest over 3 years, at 10%', 'narration': 'A flat rate charges interest on the whole loan to the end, even when half is paid back. A reducing rate charges only what you still owe.', 'facts': [1, 2],
             'visual': {'type': 'bars', 'unit': '₹', 'bars': [{'label': 'Flat rate', 'value': 30000}, {'label': 'Reducing rate', 'value': 16162}]}},
            {'heading': 'The question that settles it', 'body': 'Flat rate, or reducing balance?', 'narration': 'So one question tells you what a loan costs: is this rate flat or reducing?', 'facts': [3],
             'visual': {'type': 'number', 'value': '17.9%', 'label': 'What 10% flat means on this loan'}}]}

    def found(self): return ' '.join(reel.problems(self.d, self.facts, self.data))
    def test_a_good_one_passes_and_keeps_two_weeks(self):
        self.assertEqual(self.found(), ''); out = reel.finish(self.d, self.facts, self.data)
        self.assertEqual((out['edition'], out['good_days']), ('question', 14)); self.assertIn('our own sum', out['caption'])

    def test_one_that_rests_on_a_daily_figure_does_not_keep(self):
        self.d['scenes'][2]['facts'] = [3, 9]
        self.assertEqual(reel.finish(self.d, self.facts + [{**FACTS[0], 'id': 9}], self.data)['good_days'], reel.MAX_AGE_DAYS)

    def test_it_must_open_on_a_question_and_stay_short(self):
        self.d['scenes'][0]['heading'] = 'A loan at 10% flat'; self.assertIn('open on a question', self.found())
        self.d['scenes'][1]['narration'] += ' That is why the same words can hide two very different loans, and why the monthly payment is the same.'; self.assertIn('words in all', self.found())

    def test_a_figure_no_sum_gives_is_refused(self):
        self.d['scenes'][2]['visual']['value'] = '18.5%'; self.assertIn('18.5', self.found())

    def test_a_spare_keeps_for_weeks_and_holds_nothing_dated(self):
        self.data['spare'] = True; self.assertEqual(self.found(), '')
        out = reel.finish(self.d, self.facts, self.data); self.assertEqual((out['good_days'], out['spare']), (reel.SPARE_DAYS, True))
        ago = lambda n: (news.today() - dt.timedelta(days=n)).isoformat()
        reel.in_time({**out, 'made_on': ago(40)})
        for old in ({**out, 'made_on': ago(46)}, {**out, 'made_on': ago(20), 'spare': False}, {**out, 'made_on': ago(20), 'edition': None}):
            with self.assertRaisesRegex(RuntimeError, 'days old'): reel.in_time(old)
        self.d['caption'] += ' The rate this month is the same.'; self.assertIn('"this month" ties a spare', self.found())
        self.facts[2]['dated'] = True; self.assertIn("can't rest on a fact that goes out of date", self.found())

    def test_formats_take_turns(self):
        self.d['format'] = 'versus'; found = lambda before=None: ' '.join(reel.format_problems(self.d, before))
        self.assertEqual(found(), ''); self.assertEqual(found({'format': 'how', 'first': 'chain'}), ''); self.assertEqual(found({'format': None, 'first': None}), '')
        self.assertIn('same format ("versus")', found({'format': 'versus', 'first': 'number'})); self.assertIn('same first picture ("bars")', found({'format': 'number', 'first': 'bars'}))
        self.assertEqual(reel.shape_of(reel.finish(self.d, self.facts, self.data)), {'format': 'versus', 'first': 'bars'})
        self.d['format'] = 'how'; self.assertIn('must be "chain"', found()); self.d['format'] = 'poem'; self.assertIn('must be one of', found())

    def test_the_reel_before_is_the_last_one_waiting_or_posted(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as f:
            state, plan = Path(f) / 'state.json', Path(f) / 'approved.json'
            with mock.patch.object(reel, 'STATE', state), mock.patch.object(turns, 'PLAN', plan):
                self.assertIsNone(reel.shape_before())
                state.write_text(json.dumps({'published': [{'video_sha256': 'a', 'shape': {'format': 'how'}}]})); self.assertEqual(reel.shape_before(), {'format': 'how'})
                plan.write_text(json.dumps({'reels': [{'sha256': 'a'}, {'sha256': 'b', 'shape': {'format': 'myth'}}], 'spares': [{'sha256': 'c', 'shape': {'format': 'number'}}]})); self.assertEqual(reel.shape_before(), {'format': 'myth'})
                plan.write_text(json.dumps({'reels': [{'sha256': 'a'}]})); self.assertEqual(reel.shape_before(), {'format': 'how'})

    def test_words_that_tie_a_text_to_a_day(self):
        when = D(2027, 1, 4)
        for x in ('Rates are at 5% now', 'the latest figure', 'over the last three months', 'Currently banks charge', 'As of 2027', 'in 2026 it was 8%'): self.assertTrue(rules.tied(x, when), x)
        for x in ('In 2022 the bank raised it', 'A new bond pays more than an old one', 'within three months of a change', 'You know the rate', 'the last instalment'): self.assertEqual(rules.tied(x, when), [], x)

    def test_the_sums_are_right(self):
        x = sums.flat_or_reducing(100000, 10, 3)
        self.assertEqual((x['flat_interest'], x['flat_monthly'], x['reducing_monthly'], x['true_rate']), (30000, 3611, 3227, 17.9))
        owed, rate = 100000., sums.true_rate(100000, 130000 / 36, 36) / 1200   # paying it down month by month ends at nothing owed
        for _ in range(36): owed = owed * (1 + rate) - 130000 / 36
        self.assertAlmostEqual(owed, 0, places=2); self.assertEqual(sums.rupees(1234567), '12,34,567')



class WhoseToken(unittest.TestCase):
    def test_app_number(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
        import ask_meta
        # The published first letters of tokens of Meta's own apps, which open nothing, beside those apps' numbers.
        for start, app in (('EAACEdEose0cBA', 145634995501895), ('EAAAAAYsX7TsBA', 6628568379), ('EAAAAUaZA8jlABA', 350685531728), ('EAAGNO4a7r2wBA', 436761779744620), ('EAABsbCS1iHgBA', 119211728144504)):
            self.assertEqual(ask_meta.app_in(start), app)
        self.assertIsNone(ask_meta.app_in('IGQVJabcdefghij'))


if __name__ == '__main__':
    unittest.main()


class WrittenNotSpoken(unittest.TestCase):
    """The disclaimer is written on every scene, large at the end, and in the caption. The voice never says it."""
    def test_a_script_that_speaks_it_is_refused(self):
        d = good(); self.assertEqual(reel.problems(d, FACTS, DATA), [])
        for line in (rules.SPOKEN, 'And this is not investment advice at all.'):
            d = good(); d['scenes'][4]['narration'] += ' ' + line
            self.assertIn('must not speak a disclaimer', ' '.join(reel.problems(d, FACTS, DATA)))

    def test_an_older_script_loses_it(self):
        self.assertEqual(rules.unspoken('The truce runs to 10 July. ' + rules.SPOKEN), 'The truce runs to 10 July.')

    def test_it_is_drawn_large_once_the_voice_has_ended(self):
        import draw, numpy as np
        d = {**reel.sample(), 'brand': 'B', 'under': 'U', 'made_on': '2020-01-31'}; r = draw.Reel(d, [0, 2, 4, 6, 8, 10])
        words = [{'text': 'over.', 'scene': 4, 'start': 8.5, 'end': 9}]
        light = lambda ended: (np.asarray(r.frame(9.8, 4, words, [0], ended))[1400:1540].min(2) > 200).mean()
        self.assertGreater(light(True), light(False) * 1.5)


class Turns(unittest.TestCase):
    """The approved Reels go out once each, in turn, and nothing goes out when something could be wrong."""
    P = {'since': '2026-12-28T13:35:00+00:00', 'a_day': 2, 'hours_apart': 3, 'reels': [
        {'run_id': '1', 'sha256': 'a', 'not_before': '2026-12-28T19:55:00+05:30', 'last_day': '2026-12-31'},
        {'run_id': '2', 'sha256': 'b', 'not_before': '2026-12-29T13:00:00+05:30', 'last_day': '2027-01-08'}]}
    CAPTION = 'Why did Indian shares fall last week?\n\nIndia fell.'

    def at(self, day, hour, minute=0): return dt.datetime(2026, 12, day, hour, minute, tzinfo=news.IST)

    def test_whose_turn(self):
        state = {'published': [], 'pending': None}
        turn = lambda when, s=state: (turns.due(self.P, s, when) or {}).get('run_id')
        self.assertIsNone(turn(self.at(28, 19, 50))); self.assertEqual(turn(self.at(28, 20)), '1')
        self.assertIsNone(turn(self.at(28, 23, 5))); self.assertIsNone(turn(self.at(29, 2)))
        self.assertEqual(turn(self.at(31, 12)), '1'); self.assertEqual(turn(dt.datetime(2027, 1, 1, 12, tzinfo=news.IST)), '2')
        up = {'published': [{'video_sha256': 'a'}], 'pending': None}
        self.assertIsNone(turn(self.at(29, 12), up)); self.assertEqual(turn(self.at(29, 18), up), '2')
        self.assertIsNone(turn(self.at(28, 20), {**state, 'held': {'why': 'x'}})); self.assertIsNone(turn(self.at(28, 20), {**state, 'pending': {'container': '9'}}))

    def test_a_spare_only_when_asked_and_only_on_an_empty_day(self):
        p = {**self.P, 'spares': [{'run_id': '7', 'sha256': 's', 'last_day': '2027-02-10'}, {'run_id': '8', 'sha256': 't', 'last_day': '2027-02-12'}]}
        state = {'published': [{'video_sha256': 'a', 'date': '2026-12-28'}, {'video_sha256': 'b', 'date': '2026-12-29'}], 'pending': None}
        turn = lambda when, spare='', s=state, p=p: (turns.due(p, s, when, spare) or {}).get('run_id')
        self.assertIsNone(turn(self.at(30, 19))); self.assertEqual(turn(self.at(30, 19), 'next'), '7'); self.assertEqual(turn(self.at(30, 19), '8'), '8')
        self.assertIsNone(turn(self.at(30, 19), '9')); self.assertIsNone(turn(self.at(30, 23, 30), 'next')); self.assertIsNone(turn(self.at(29, 19), 'next'))   # one went up that day
        self.assertIsNone(turn(self.at(30, 19), 'next', {**state, 'held': {'why': 'x'}})); self.assertIsNone(turn(self.at(30, 19), 'next', {**state, 'pending': {'container': '9'}}))
        self.assertIsNone(turn(dt.datetime(2027, 2, 13, 19, tzinfo=news.IST), 'next'))
        one = {'published': state['published'][:1], 'pending': None}
        self.assertIsNone(turn(self.at(29, 10), 'next', one)); self.assertEqual(turn(self.at(29, 14), 'next', one), '2')   # the day's own Reel comes first
        self.assertEqual(turn(self.at(30, 19), 'next', {**state, 'set_aside': {'s': {'why': 'a source changed'}}}), '8')
        self.assertIsNone(turn(self.at(30, 19), 'next', p=self.P)); self.assertEqual([r['run_id'] for r in turns.every(p)], ['1', '2', '7', '8'])

    def run_post(self, d, page, sha='s'):
        """turns.py post for one approved spare, with a page that says this. Returns (state afterwards, what was posted)."""
        import contextlib, io, os, sys, tempfile
        from pathlib import Path
        from unittest import mock
        state, posted = {'published': [], 'pending': None}, []
        with tempfile.TemporaryDirectory() as f, contextlib.redirect_stdout(io.StringIO()):
            (Path(f) / 'state.json').write_text(json.dumps(state)); (Path(f) / 'approved.json').write_text(json.dumps({**self.P, 'reels': [], 'spares': [{'run_id': '7', 'sha256': sha, 'last_day': '2099-01-01'}]}))
            with mock.patch.object(turns, 'PLAN', Path(f) / 'approved.json'), mock.patch.object(reel, 'STATE', Path(f) / 'state.json'), mock.patch.object(reel, 'reviewed', lambda: d), \
                 mock.patch.object(reel, 'persist', lambda s: (Path(f) / 'state.json').write_text(json.dumps(s))), mock.patch.object(reel, 'publish_instagram', lambda s, d, v: posted.append(d['story'])), \
                 mock.patch.object(turns, 'sources_hold', lambda d, c, hold=turns.sources_hold: hold(d, {'publishers': [{'name': 'Example', 'domain': 'example.com'}]}, lambda i: {'text': page})), \
                 mock.patch.object(turns, 'due', lambda p, s, now, spare='': (turns.every(p)[0] if spare and not turns.gone(s) else None)), \
                 mock.patch.dict(os.environ, {'APPROVED_SHA256': sha, 'SPARE': 'next'}), mock.patch.object(sys, 'argv', ['turns.py', 'post']):
                try: turns.main()
                except SystemExit: pass
            return json.loads((Path(f) / 'state.json').read_text()), posted

    def test_a_changed_source_sets_only_that_reel_aside(self):
        d = {'story': 'A spare', 'facts': [{'publisher': 'Example', 'url': 'https://example.com/a', 'quote': 'prices rose by three percent in May'}]}
        state, posted = self.run_post(d, 'It said prices rose by three percent in May.')
        self.assertEqual(posted, ['A spare']); self.assertNotIn('set_aside', state)
        state, posted = self.run_post(d, 'Corrected: prices fell.')
        self.assertEqual(posted, []); self.assertIn('s', state['set_aside']); self.assertNotIn('held', state)

    def test_room_on_the_account(self):
        state, now = {'published': [{'media_id': '5'}]}, self.at(29, 13)
        old = {'id': '1', 'timestamp': '2026-12-26T13:17:44+0000', 'caption': 'Three money trends'}
        turns.room([old], self.CAPTION, state, self.P, now)
        turns.room([{'id': '5', 'timestamp': '2026-12-28T14:30:00+0000', 'caption': 'Another one'}, old], self.CAPTION, state, self.P, now)
        with self.assertRaisesRegex(RuntimeError, 'on the account already'): turns.room([{**old, 'caption': 'WHY did Indian shares fall last week'}], self.CAPTION, state, self.P, now)
        with self.assertRaisesRegex(RuntimeError, 'did not come from here'): turns.room([{'id': '8', 'timestamp': '2026-12-28T16:00:00+0000', 'caption': None}], self.CAPTION, state, self.P, now)
        with self.assertRaises(turns.Wait): turns.room([{'id': '5', 'timestamp': '2026-12-29T06:30:00+0000', 'caption': 'Another one'}], self.CAPTION, state, self.P, now)

    def test_sources_hold(self):
        channel = {'publishers': [{'name': 'Example', 'domain': 'example.com'}]}
        d = {'facts': [{'publisher': 'Money Flow', 'quote': 'x', 'url': 'u'}, {'publisher': 'Example', 'url': 'https://example.com/a', 'quote': 'prices rose by three percent in May'}]}
        turns.sources_hold(d, channel, lambda i: {'text': 'It said prices rose by three percent in May.'})
        with self.assertRaisesRegex(RuntimeError, 'not on its page'): turns.sources_hold(d, channel, lambda i: {'text': 'Corrected: prices fell.'})
        def shut(i): raise news.Closed('no answer')
        with self.assertRaises(turns.Wait): turns.sources_hold(d, channel, shut)

    def test_the_list_itself(self):
        p = turns.plan(); every = turns.every(p); self.assertEqual(len({r['sha256'] for r in every}), len(every)); self.assertLessEqual(p['a_day'], 2)
        for r in p.get('spares', []): self.assertRegex(r['sha256'], r'^[0-9a-f]{64}$'); self.assertRegex(r['run_id'], r'^\d+$'); dt.date.fromisoformat(r['last_day'])
        for r in p['reels']:
            self.assertRegex(r['sha256'], r'^[0-9a-f]{64}$'); self.assertRegex(r['run_id'], r'^\d+$')
            self.assertLessEqual(dt.datetime.fromisoformat(r['not_before']).date().isoformat(), r['last_day'])
