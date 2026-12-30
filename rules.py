"""Hard rules for every heading, line, caption and picture. Code applies them; no model can overrule them.

Why these: the channel is news and education by people who are not registered with SEBI. SEBI treats it as advice when someone
names or shows a security, uses price data from the last 30 days, and signals where it goes next (circular of 8 May 2026), and
it bars claims about returns or performance (circular of 29 January 2025). Comment on general market trends, broad indices and
economic conditions is not a research report (Research Analysts Regulations, 2014, regulation 2(1)(w)). So: the wider economy
and broad markets only, what has already happened only, and never a named security, a forecast, a level or a call.

Two things are allowed in the trend edition, because they are comment on the economy and name no security: a published forecast of
an interest rate or the rupee, said as the forecast of whoever made it (the Federal Reserve's officials, the forecasters the RBI
surveys), and what usually happens to a broad kind of asset, worded as what usually happens. Never a forecast for shares, gold,
bonds or an index, whoever made it.
"""
import re

ON_SCREEN = 'News and analysis, not investment advice'
SPOKEN = 'This is news, not investment advice.'   # said in the voice until 28 December 2026; the owner wants it written only, so it is never spoken now
FLOW_NOTE = 'Money Flow reads direction from price and trading volume. It is not a measure of actual fund flows, and it is not a forecast.'
DISCLAIMER = ('For information and education only. This is not investment advice, or a recommendation to buy, sell or hold any security. '
              'This channel is not registered with SEBI as an investment adviser or research analyst. Figures can be revised. '
              'Please speak to a SEBI-registered adviser before you make an investment decision. Script and voice are AI-assisted.')

# Words that move up or down, after a word about the future: a forecast, whoever is said to have made it.
MOVES = r'(?:rise|fall|rally|crash|surge|drop|climb|jump|soar|plunge|recover|rebound|bounce|outperform|underperform|go up|go down|weaken|strengthen|gain|lose|slide|double|ease|cool|spike|hit|reach|cross|touch|top)'
BANNED = [
    (r'\b(?:you|investors|traders|we) (?:should|must|need to|ought to|may want to|might want to|can now)\b', 'tells people what to do'),
    (r'\b(?:buy|sell|invest|enter|exit|book|accumulate|avoid|switch|move)\s+(?:now|today|early|before|here|soon|gold|stocks?|shares|bonds?|dollars?|into|out of)\b', 'reads as buying or selling advice'),
    (r'\b(?:good|right|best|great|ideal|perfect|bad|wrong) time\b', 'reads as timing advice'),
    (r'\b(?:consider|think about|worth) (?:buying|selling|adding|reducing|trimming|holding|booking|switching)\b', 'reads as advice'),
    (r'\b(?:add|reduce|trim|increase|cut|raise) (?:your |the )?(?:exposure|allocation|positions?|stake|holdings?)\b', 'reads as advice'),
    (r'\b(?:will|could|may|might|set to|likely to|expected to|going to|bound to|poised to|about to|should)\b(?: \w+){0,3} ' + MOVES + r'\b', 'forecasts a move'),
    (r'\b(?:heading|headed|on track) (?:higher|lower|for|to)\b|\b(?:more|further) (?:upside|downside|gains|losses)\b', 'forecasts a move'),
    (r'\b(?:forecast\w*|predict\w*|outlook|projected? (?:to|at)|price targets?|upside|downside|bullish|bearish|undervalued|overvalued|breakouts?|breakdowns?|support level|resistance|stop[- ]?loss|entry point|exit point|target of)\b', 'uses forecast or trading words'),
    (r'\b(?:buy the dip|dips?|bargain\w*|cheap|multi-?baggers?|jackpot|windfall|sure[- ]shot|get rich|goldmine|act now|hurry|don.?t miss|must[- ]watch|shocking|bloodbath|carnage)\b', 'uses tip or hype words'),
    (r'\b(?:guarantee\w*|assured|CAGR|portfolio|top picks?|stocks? to (?:watch|buy|avoid)|watchlist|recommend\w*|tips?)\b', 'uses tip or return words'),
    (r'%\s*(?:returns?|profits?)\b|\breturns? of\b|\bprofits? of\b|\b(?:gave|given|earned|made) (?:investors|buyers)\b|\bif you had (?:invested|bought|put)\b', 'makes a return claim'),
    (r'\bsmart money\b|\bhedge funds?\b|\bbig (?:banks?|players|money)\b|\bwhales?\b|\binsiders?\b|\bsecret\w*\b|\bhidden\b', 'claims to know who moved the money'),
    (r'\b(?:Nifty|Sensex|S&P 500|Nasdaq|Dow|FTSE|Nikkei|Hang Seng)\b[^.]{0,50}?\b\d{1,3}(?:,\d{2,3})+(?:\.\d+)?\b', 'gives an index level'),
    (r'\b(?:like|follow|subscribe|share this|save this|comment below|link in bio|dm us)\b(?=[^a-z]*(?:us|for|and|this|below|$))', 'asks for likes or follows'),
    (r'\bbecause of (?:Money Flow|this signal)\b|\b(?:signal|arrow)s? (?:says?|shows?|means?) (?:it|they|prices?|markets?) (?:will|could|may|might)\b', 'uses Money Flow as a forecast'),
]
# Listed companies, funds and brokers most likely to turn up in market news. The second model looks for any others.
NAMES = ['reliance industries', 'reliance', 'tata', 'infosys', 'tcs', 'wipro', 'hcltech', 'hdfc', 'icici', 'kotak', 'axis bank', 'sbi', 'state bank of india', 'adani', 'bajaj',
         'mahindra', 'maruti', 'larsen', 'l&t', 'itc', 'hindustan unilever', 'bharti airtel', 'airtel', 'jio', 'sun pharma', 'eternal', 'zomato', 'swiggy', 'paytm', 'nykaa', 'ola electric',
         'ongc', 'ntpc', 'coal india', 'vedanta', 'indusind', 'yes bank', 'lic', 'hal', 'irctc', 'suzlon', 'nvidia', 'apple', 'microsoft', 'amazon', 'alphabet', 'google', 'meta', 'tesla', 'netflix',
         'broadcom', 'amd', 'intel', 'micron', 'oracle', 'openai', 'anthropic', 'spacex', 'tsmc', 'samsung', 'berkshire', 'ishares', 'spdr', 'vanguard', 'invesco', 'nippon india', 'zerodha', 'groww', 'upstox',
         'angel one', 'indmoney']
# "Intel" alone is a company; the channel's own name is taken out before the check.
TICKER = re.compile(r'\b[A-Z0-9]{2,}BEES\b|\.(?:NS|BO)\b|\b(?:NSE|BSE|NYSE|NASDAQ):\s*\w|\$[A-Z]{1,5}\b|\b(?:SPY|QQQ|TLT|GLD|UUP|INDA|EEM|USO|HYG|IWM)\b')


FORECAST_NOTE = 'The forecasts are those of the Federal Reserve\'s officials and of the forecasters the RBI surveys, on the dates given. Forecasts often turn out wrong.'
USUAL_NOTE = 'The asset table shows what has usually happened in the past. It does not say what will happen.'
FORECASTER = re.compile(r"\bofficials\b|\bforecasters\b|\bRBI(?:'s)? survey\b|\bsurveyed\b", re.I)
ASSET = re.compile(r'\b(?:shares|stocks?|equit\w+|gold|silver|bonds?|bitcoin|index|markets?|property)\b', re.I)


TIED = re.compile(r'\b(?:now|nowadays|today|tonight|yesterday|tomorrow|current(?:ly)?|latest|recent(?:ly)?|at present|at the moment|these days|so far|as of|upcoming|'
                  r'(?:this|last|past|next|coming|previous) (?:few |two |three )?(?:days?|weeks?|months?|quarters?|years?|season))\b', re.I)


def tied(text, today):
    """The words that tie a text to the day it was made: "today", "this month", or a year that is not at least two years old. A spare
    Reel may wait for weeks, so it can't hold any."""
    return [hit.group(0) for hit in TIED.finditer(str(text))] + [y for y in re.findall(r'\b20\d\d\b', str(text)) if int(y) >= today.year - 1]


def sentences(text):
    return [x for x in re.split(r'(?<=[.!?;])\s+', str(text)) if x.strip()]


def unspoken(text):
    """A narration without the old spoken disclaimer, for scripts written before it went."""
    return ' '.join(str(text).replace(SPOKEN, ' ').split())


def broken(text, brand='', forecast=False):
    """Every rule a piece of text breaks, in plain words. Empty means it passes. "forecast" is true where a published forecast of
    a rate or the rupee is among the facts: a sentence that says whose it is, and speaks of no asset, may then call it one."""
    text = str(text).replace(SPOKEN, ' ').replace('’', "'")
    text = re.sub(r'\b(?:not|no|nobody publishes|no one publishes)(?: \w+){0,3} forecasts?\b', ' ', text, flags=re.I)
    if forecast:
        text = ' '.join(re.sub(r'\bforecast(?:s|ers)?\b', ' ', x, flags=re.I) if FORECASTER.search(x) and not ASSET.search(x) else x for x in sentences(text))
    if brand: text = re.sub(re.escape(brand), ' ', text, flags=re.I)
    out = [f'{why} ("{hit.group(0)[:40]}")' for pattern, why in BANNED if (hit := re.search(pattern, text, re.I))]
    low = text.lower()
    out += [f'names a company, fund or broker ("{n}")' for n in NAMES if re.search(r'(?<![a-z&])' + re.escape(n) + r'(?![a-z])', low)]
    if hit := TICKER.search(text): out.append(f'shows a ticker ("{hit.group(0)}")')
    return out
