# Intel Invest

Macro news as a 40 to 55 second Reel, seen from India, with Money Flow's reading beside the official figures. Owned by Mr Subhash Burad (SCBwinz). News and education only: no investment advice, no forecasts, no company, fund or share is ever named.

## How a Reel is made

1. **Figures.** `money.py` reads US Treasury yields, the Federal Reserve's rupee rate and dollar index from the offices that publish them, and Money Flow's direction words from its public feed. A Money Flow row counts as confirmed only when an official figure moved the matching way over the same days. Any other row can be used only beside a second source that says the same. Money Flow's prices are never shown.
2. **News.** `news.py` reads the feeds in `channel.yml`, official agencies first, and opens the pages it needs. It obeys each site's robots.txt and skips any page that asks for a captcha or a sign-in.
3. **Facts.** Every fact needs a quote that is on its page, word for word, and every number in the fact must be in that quote.
4. **Script.** Gemini writes five scenes from those facts only. `rules.py` rejects advice, forecasts, company names, tickers, index levels, return claims and hype. Code checks every number on screen, spoken and in the caption. A different Gemini model then reads it line by line against the quotes.
5. **Voice and video.** Gemini reads it aloud. A small offline recogniser checks that the voice reaches the last word, in the voice and again in the finished video, which holds quietly after it. `draw.py` draws everything: a chart of the official figures, money in and out, bars, dates and steps, with the source and date under each scene.
6. **No sound news, no Reel.** The saved log then says why.

## Everyday use

- **Make Reel** (Actions tab) makes a draft. It never posts.
- **While this repository is public**, a draft is locked before it is saved, so nobody can see it before it is approved. Make a key pair with `openssl req -x509 -newkey rsa:3072 -nodes -days 7 -subj /CN=reviewer -keyout key.pem -out seal.pem`, paste `base64 -w0 seal.pem` in the **seal** box, and open the result with `openssl cms -decrypt -inform DER -in draft.sealed -inkey key.pem -out draft.tgz`. Keep `key.pem` out of this repository. In a private repository none of this is needed: drafts are saved open in the `previews` branch.
- To change a draft, give its `script.json` in **draft** (or, in a private repository, its run ID in **revise_run**) and either plain-words **changes** or exact **edits**, such as `3 voice: ... || 4 heading: ... || caption: ...`.
- A whole script can be brought in **script** as JSON: `sources` (a publisher from `channel.yml` with its `url`, or a publisher from `money.py` with its `series`), `facts` (source number, quote, claim), then `story`, `caption_hook`, `caption` and five `scenes` that list their facts by number.
- To post an approved draft, put its `reel.mp4`, `cover.jpg`, `caption.txt` and `script.json` in `approved/<run ID>/` on the `approved` branch, then run **Publish approved Reel** with that run ID and the video's SHA-256. It works only when `ENABLE_PUBLISH` is `true`. It refuses any other video, a draft over 4 days old (14 for a question Reel that rests on no daily figure), a second post on the same day and a video that is already posted.
- **Check sources** shows which feeds and figures can be read, and whether every quote kept in `trends.yml` is still on its page. **Check service connections** tests the keys, the AI models and the song search. It also runs by itself on Monday mornings, and a red run means that something needs a person. **Show latest Instagram post** only reads.

## The trends edition

Pick **trends** under **edition** in Make Reel. It draws the Federal Reserve's rate, the rupee and foreign investors' money in Indian shares as charts of five actual points each. The Fed's and the rupee's charts carry a published forecast in a shaded part: the Fed officials' own, and the RBI survey's. No consensus is published for foreign money, so its chart has none. One scene then shows why assets react, with bonds as the example: a loss on paper at first, buyers drawn back over time, and safety in worried times. An AI summary then says what such trends usually mean for each kind of asset, leaning on the research and regulators' lines in `trends.yml`, and always as what usually happens.

`trends.yml` needs a hand on two occasions: when a month ends (the new monthly total for foreign investors, with a news report to quote) and when the RBI publishes its survey, every two months. Out-of-date entries are left out of the video, not shown as new.

When Gemini's free requests are used up, or it stays busy, the secret `OPENROUTER_API_KEY` (optional) lets OpenRouter's free models write and check instead. The voice is still Gemini's.

## Question Reels

A question Reel answers one everyday money question in 20 to 30 seconds, and its first frame already shows the finished picture. Its script is written ahead and brought in **script**, with `"edition": "question"`: three or four `scenes`, 56 to 70 spoken words in all, the first heading and first spoken sentence each a question. Besides `sources` and `facts`, it can carry:

- `"sum": {"loan": 100000, "rate": 10, "years": 3}`, a loan worked out by `sums.py` at a flat and at a reducing rate. It gives the facts `sum_flat`, `sum_reducing`, `sum_true` and `sum_extra`.
- `"charts": true`, for the trend charts and their facts (`fed`, `rupee`, `rupee_close` and so on). A scene then shows `{"type": "trend", "trend": "rupee"}`.

Its `format` says how it runs, and one of its first two pictures is the format's own:

| format | what it shows | picture |
| --- | --- | --- |
| how | how something works, one step after another | chain |
| myth | what many people believe, then what the source says | points |
| versus | two things side by side, or before and after | bars |
| number | one figure, and what it means at home | number |

Formats take turns: a script is refused when the Reel before it (the last one waiting in `approved.json`, or else the last one posted) has the same format or the same first picture. So give each entry in `approved.json` its `"shape": {"format": "how", "first": "chain"}`. Spares don't take part.

Give each fact a `ref`, a short name, and list facts in a scene by that name. Add `"dated": true` to a fact that goes out of date in days. A page that shows no date of its own is marked with the day it was read.

## Spare Reels

A spare is a question Reel kept for a day that has no other Reel, such as when Gemini or a source is down. It explains how something works, so it keeps for 45 days in place of 14. Put `"spare": true` in its script. The checks then refuse every fact that goes out of date and words such as "now", "this month" or a recent year, the second model reads it for anything that could stop being true, and the video shows no date at the top. A spare is not made on a day when the second model can't read it.

A spare needs the owner's yes like any other Reel. After that yes, put its four files on the `approved` branch and add it to `approved.json`:

`"spares": [{"run_id": "...", "sha256": "...", "last_day": "2027-02-10"}]`

It never goes up by itself. Start **Post approved Reels in turn** with `next`, or a run ID, in the **spare** box. It posts one only if no Reel went up that day and none is still to come, and only after every quote is found on its page again. The **check** box says how many spares are ready and how long the first one keeps.

A Reel whose quote is no longer on its page is set aside (`set_aside` in `state.json`) and the others still go up.

## The song under the voice

A draft holds the voice alone. When it is posted, Instagram adds a soft international instrumental under it at 30 of 100, with the voice at 100, and names the song on the Reel (`music.py`, from AI Lingo). So a draft is heard without its song, and YouTube never gets one. Each song's own preview is listened to first, and only calm ones without a strong beat are used; never a regional one, never one of the last ten, and none whose title is about money, trading, a holiday or prayer. If no song is found or Instagram refuses it, the Reel goes up once without one. A video that still has the quiet tune of older drafts (its `script.json` lacks `"tune": false`) gets no song, so that two never play together.

Repository variables, all optional: `MUSIC_VOLUME` (0 to 100), `MUSIC_QUERY` (your own search in place of the listed styles) and `IG_MUSIC` (`off` posts without songs).

## Settings

- Name on the videos, hashtags, voice, topics and feeds: `channel.yml`. The rules on wording, and the disclaimer: `rules.py`.
- Keys and switches: see `SECRETS.md`. Switches are off unless set to `true`: `ENABLE_PUBLISH`, `ENABLE_YOUTUBE`, and `ENABLE_SCHEDULE` (a draft at 8 AM India time, Monday to Friday, only while the repository is private). There is no switch that posts without approval.

## Where the figures may come from

Only from offices whose figures are free to reuse: the US Treasury, the Federal Reserve and the US Bureau of Economic Analysis, or a release from another official agency. Not from FRED, Yahoo Finance or an exchange, because their terms limit republishing. A newspaper's figure is given as that newspaper's report, with its name and date.

## Checks

`python -m unittest discover tests` tests the rules, the facts and the script checks. `python reel.py render-test` draws a sample without any key.
