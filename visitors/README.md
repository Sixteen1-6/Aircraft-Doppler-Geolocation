# Visitors locate their own recordings

On the page [`site/locate/`](../site/locate/) anyone can choose an audio file, give its date and, if they know it, about
when it starts. They get back where in the lower 48 states it was made, or the 15 points that fit best if no place stands
out, then slides that go through the mathematics with the numbers of their recording, and the full report. The search
itself is `./locate`, unchanged. It runs on GitHub's computers (GitHub Actions), at most 20 times a day, or on a computer
of your own. Visitors need no account.

**Most everyday recordings come back "not located",** and the page says so before anything is chosen. The numbers there are
from the blind test ([`docs/ACCURACY.md`](../docs/ACCURACY.md)): of 20 ordinary hours, 3 were located from their date alone.

## The way of a recording

1. **The visitor's browser** makes the sound small: one channel, and only the pitches below 1,150 Hz, which are more than
   the search for planes listens to. This muffles speech but doesn't remove it. Two hours become a file of 22 MB.
2. The browser **locks** it, together with the date and time, with the project's public key, and shows the visitor a
   **private link**.
3. The browser sends the locked file, piece by piece, to **the mailbox** ([`mailbox/`](mailbox/)), a small program on
   Cloudflare. It is there because a public page can't hand GitHub a file: it would have to carry a key to the repository
   that every visitor could copy. The mailbox can't open what it holds.
4. The mailbox **starts [`locate.yml`](../.github/workflows/locate.yml)**, up to 20 times a day (UTC) and for up to 3
   recordings of one visitor. What comes later waits in line and starts by itself after midnight UTC.
5. `locate.yml` runs two jobs. `search` counts today's runs once more ([`gate.py`](gate.py)), brings the recording from the
   mailbox, unlocks it, searches and locks the answer. `answer` publishes the locked answer on the branch `answers`. Then
   the mailbox deletes the recording.
6. The page shows each step while it happens, and then the answer. The private link does the same on any device.

**The progress that the page shows is real.** It counts the bytes that have left. The mailbox knows the place in line and
whether the search has begun. `job.py` reports each step of `./locate` with what came out of it, locked with the visitor's
key. For the hum it counts the power grids whose records are done. Where nobody can know how much is left, the page shows the time that has passed instead of a percentage.

## What the answer shows

- **Located:** the place on a map, with the planes that gave it away flying past. Beside the coordinates stands the
  nearest street, the town, the state, the ZIP code and the county. [`places.py`](places.py) looks them up in the Census
  Bureau's files on the computer that searches, so the place itself is sent to nobody. The streets come one county at a
  time, so the Bureau's server sees that a computer has asked for the county. There is no house number, because the
  place can be 750 m off. The ZIP code is that of the nearest street with addresses. At 150 random points within 700 m
  of a street, in six counties, it was the one of the Bureau's ZIP code areas 145 times; the others lay near a border.
- **Not sure:** the 15 points that fit best, ranked, on a map and in a list with the score of each. The page says that
  they are guesses and that the real place may be none of them. `./locate` lists 12 places in its report; `job.py` sets
  that one number to 15 (`LISTED`) and changes nothing else, so the search and its verdict are the same.
- **Both:** a replay of the fly-overs, eight slides with the mathematics, the code behind each slide, the full report, and
  a button that saves all of it as one file that works without the internet.

Two real answers are on the page to look at: [`#example`](../site/locate/example.json), the hour from Oyster Bay, and
[`#example-unsure`](../site/locate/example-unsure.json), only its first 20 minutes with the start known to 30 minutes.

## Who can see what

| | Everyone | You, with the secret key | The visitor |
| --- | --- | --- | --- |
| That a search ran, and when | yes | yes | yes |
| The date of the recording | can be worked out (below) | yes | yes |
| The recording and its time | no | yes, if you unlock the file while the mailbox has it | yes |
| Where it was made | no | no, but you could search again | yes, with the private link |

**The date is not a secret.** Each search downloads the flights of its day, for most days from this repository's
Releases, and GitHub shows everyone how often each file there was downloaded. Who watches these numbers and the list of
searches can tell which day a recording is from. They say nothing about who sent it, the time of day or the place.

Cloudflare carries the locked file and sees the address that it comes from. The mailbox keeps no address: to count each
visitor's recordings it keeps a fingerprint that can't be followed beyond the day. It deletes a recording when its search
has ended, after 3 days at the latest. Locked answers go after 30 days, with the next answer that is published.

## Open the page

Do this once, as the owner of the repository. All of it is free.

1. **The keys.** `visitors/new_key.py Sixteen1-6/Aircraft-Doppler-Geolocation`, on a computer where `gh` is signed in,
   stores the secret key as the secret `LOCATE_KEY` and puts the public one into `site/locate/setup.json`. The secret key is
   not kept anywhere else. If it is lost, make new ones; only recordings that are waiting are lost with it.
2. **The mailbox.** It needs a free Cloudflare account and two more secrets in the repository's settings (Secrets and
   variables, Actions):
   - `CLOUDFLARE_API_TOKEN`, a token from Cloudflare that may edit Workers Scripts,
   - `MAILBOX_TOKEN`, a fine-grained token from GitHub for this repository alone, with the permission "Actions: read and
     write". It ends after a year at the latest. Then make a new one, or searches no longer start.

   Then run the workflow [`mailbox`](../.github/workflows/mailbox.yml) under Actions. Its last line is the mailbox's
   address. It makes one program, `doppler-mailbox`, and touches nothing else in the account.
3. **The address** goes, for the page, into `site/locate/setup.json` as `"mailbox"`. Then [publish the website](../site/README.md).

**To close it**, set `"PER_DAY"` in [`mailbox/wrangler.json`](mailbox/wrangler.json) to 0: what is sent then waits in line,
up to 24 recordings. Or set `"mailbox"` in `setup.json` to `null` and publish: then the page says that sending isn't open.

**To let more or fewer in**, change `"PER_DAY"` and `"PER_VISITOR"` in the same file, and the number on the page. The
mailbox is put in place again by itself when that file changes on `main`.

## On one computer, without GitHub

```bash
visitors/serve.py            # then open http://localhost:8000/locate/
```

The same page then sends the recording to this computer, which searches it and shows the answer on the same page. It
needs what `./locate` needs: 4 cores, 8 GB of memory and room for a day of flights. It takes at most 4 a day
(`--per-day`), one after the other. Only this computer can open the page. For others, put a tunnel or a web server with
https in front of it; browsers lock files only on https pages or on `localhost`.

## What the page accepts

- **Place:** the lower 48 states. The search looks nowhere else, so for a recording from elsewhere it should answer "not
  located". It can't notice by itself that a recording is from abroad.
- **State:** optional, `"state"` for `./locate`. Only places there count then, or a little beyond the border. With a
  wrong state the answer is never the right place. If the right one stands out in the whole country, or explains the
  same planes better, the page shows it; otherwise it only says "not located". The state is locked with the recording,
  so nobody else reads it.
- **The hum of the power lines:** ticked from the start, and a visitor can untick it; `"hum"` for `./locate`, which
  would use it if nothing were said, so `job.py` always says yes or no. It says no if the start is known to 15 seconds,
  because the hum tells it no better. It uses the sound that is sent anyway, and gets the power grids' records of that
  day from [`hum-data/`](../hum-data/README.md). For a day that isn't packed there it puts them together from public
  seismometers, which takes 2 to 10 minutes. Their data centre gives each internet address a limited amount a day, and
  GitHub's computers may share theirs. After 12 minutes the search goes on with the records that are there, or without
  the hum if there are none, and the answer says so. The data centres see that a computer asks for that day. Don't keep
  those records in GitHub's cache: its name and time would show everyone which day a visitor recorded. For a packed day,
  of flights or of the hum, somebody who watches the Releases can tell it too: GitHub shows how often each file was
  downloaded. What the hum changes, for better and worse, is in
  [`sound-cues/`](../sound-cues/README.md#what-they-change). It can't date a recording that runs past midnight UTC.
- **The birds:** only if a visitor ticks them; `"birds"` for `./locate`. They sing above what is sent for the planes, so
  the page adds up to ten pieces of one minute, spread evenly over the recording, at 16,000 samples a second
  (`birds.js`; Opus at 64 kbit/s, 4.9 MB). Beside a recording of two hours there is room for six. **Speech in them can
  be understood,** so this is off unless it is ticked, and the page says it there and once more above the button that
  sends. In the blind test the birds added 1 recording to 23 of 67. If the pieces can't be made or read, the search goes
  on without them, and the answer says so. `job.py` turns the pieces into a wav file with ffmpeg, which may read them
  only as Ogg, because they come from a stranger. The search asks [GBIF](https://www.gbif.org/) where and when in the
  year the kinds of birds that it heard are seen; that names neither the day nor a place.
- **Date:** from 2023-03-10, the first day in the archive of flights, up to yesterday. The one day that the archive
  lacks, and the hours in which it has almost nothing, are listed in [`when.js`](../site/locate/when.js).
- **Start time:** optional, with a give or take. Only then does the page ask for the time zone, because the flights are
  stored by UTC. With a date alone every start is searched from midnight Eastern time, the first midnight in the lower 48
  states, to the end of that date in UTC. The page says until when that is.
- **Length:** 15 minutes to 2 hours, best the full 2 hours: the longer it runs, the more planes pass. Of 20 practice
  recordings, cut to 40 minutes, 1 hour and 2 hours, 3, 7 and 11 were located with the date alone, none at a wrong place
  ([more](../docs/ACCURACY.md#how-long-should-a-recording-be)). Shorter ones were measured on ten other development
  recordings of 40 minutes, with the start known to 30 minutes: whole, and then only their first or their last part. More
  of these are located, because they were picked for the planes that pass in them. The 20 begin at random.

  | Length | Located | Of these, at a wrong place |
  | --- | --- | --- |
  | 40 minutes | 9 of 10 | none |
  | 25 minutes | 9 of 20 | none |
  | 15 minutes | 5 of 20 | none |

  So a short recording gets an answer less often, but it wasn't given a wrong one. The search was developed on these
  recordings or at their places, so the numbers compare lengths; they don't say how many recordings of strangers will be
  located. Of longer ones only the first two hours are used, because the mailbox takes 25 MB.
  With its date alone, a file of two hours took 1 minute to be made small in the browser and 8.5 minutes to be
  searched, on 4 cores with no flights stored before, and at most 6 GB of memory.

## The files

| File | What it does |
| --- | --- |
| [`site/locate/page.js`](../site/locate/page.js) | the page's flow; `sound.js` makes the sound small (with [mediabunny](https://github.com/Vanilagy/mediabunny) in `vendor/`, which reads MP3, M4A and other files piece by piece), `birds.js` cuts the pieces for the birds, `when.js` reads the dates and times, `lock.js` locks and unlocks, `post.js` sends, `way.js` shows how far it is, `sky.js`, `strip.js`, `draw.js` and `day.js` draw what moves |
| [`site/locate/answer.js`](../site/locate/answer.js) | the answer: `finding.js` is the map, `replay.js` the fly-overs, `deck.js` the slides, `chart.js`, `place.js` and `ink.js` help them, `keep.js` saves it as one file |
| [`site/how/`](../site/how/) | the parts that the page shares with the walkthrough: style, moving pictures, physics, maps |
| [`job.py`](job.py) | unlocks a request, runs `./locate`, locks the answer; the code on the slides is read from the running search, so it can't go out of date |
| [`mailbox/mailbox.js`](mailbox/mailbox.js) | the mailbox; `wrangler.json` holds its numbers, `deploy.py` puts it on Cloudflare |
| [`postman.py`](postman.py) | what `locate.yml` says to the mailbox and gets from it |
| [`gate.py`](gate.py) | the limit per day, counted once more |
| [`publish.py`](publish.py) | the branch `answers` |
| [`new_key.py`](new_key.py) | the pair of keys |
| [`serve.py`](serve.py) | the page on one computer |
| [`example.py`](example.py) | makes the page's two examples from real answers, without the planes' registrations |

```bash
uvx --with cryptography pytest -q visitors/tests          # the Python side
node --test visitors/tests/page.test.mjs                  # the page's side
(cd visitors/mailbox && npm ci && npm test)               # the mailbox, in Cloudflare's own runtime
```
