# Visitors locate their own recordings

On the page [`site/locate/`](../site/locate/) anyone can choose an audio file, give its date and, if they know it, about
when it starts. They get back where in the lower 48 states it was made, or the 15 points that fit best if no place stands
out, then slides that go through the mathematics with the numbers of their recording, and the full report. The search
itself is `./locate`, unchanged. It runs on GitHub's
computers (GitHub Actions), at most 4 times a day, or on a computer of your own.

**The page is closed until its owner opens it.** Until then it shows everything but says that sending isn't open yet.

**Most everyday recordings come back "not located",** and the page says so before anything is chosen. The numbers there are
from the blind test ([`docs/ACCURACY.md`](../docs/ACCURACY.md)): of 20 ordinary hours, 3 were located from their date alone.

## The way of a recording

1. **The visitor's browser** makes the sound small: one channel, and only the pitches below 1,150 Hz, which are more than
   the search listens to. This muffles speech but doesn't remove it. Two hours become a file of 22 MB; GitHub takes 25.
2. The browser **locks** it, together with the date and time, with the project's public key. It saves a `.zip` and shows
   the visitor a **private link**.
3. The visitor attaches the `.zip` to a request on GitHub (an issue). They need a GitHub account for this.
4. **You look at the request and give it the label `locate`.** That is your yes; nothing runs before it.
5. [`locate.yml`](../.github/workflows/locate.yml) runs three jobs: `ask` counts today's runs, `search` unlocks the
   recording, searches and locks the answer, `answer` publishes the locked answer on the branch `answers` and tells the
   visitor under their request.
6. The visitor opens the private link. The page fetches the answer and unlocks it in the browser.

## What the answer shows

- **Located:** the place on a map, with the planes that gave it away flying past. Beside the coordinates stand the town,
  the county and the state. [`places.py`](places.py) looks them up in the Census Bureau's outlines on the computer that
  searches, so nobody else learns the place. A button finds the nearest street, without a house number. It asks
  OpenStreetMap, which learns the place by that, and the page says so.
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
| That someone asked, and when | yes | yes | yes |
| The recording, its date and its time | no | yes, if you unlock the file | yes |
| Where it was made | no | no, but you could search again | yes, with the private link |

GitHub keeps an attached file for as long as it likes, even if the request is deleted. So whoever gets the secret key
later can still open old recordings. The page tells visitors this in plain words. Locked answers go after 30 days, with
the next answer that is published.

## Open the page

Do this once, on a computer where `gh` is signed in as the owner of the repository that takes the requests:

```bash
visitors/new_key.py Sixteen1-6/Aircraft-Doppler-Geolocation      # makes the keys and the label, stores the secret one
git add site/locate/setup.json                                   # now holds the public key
git commit -m "Open the upload page"
```

Then [publish the website](../site/README.md). The page is open as soon as that file is online. Both addresses of the
website send their requests to this one repository, so there is one key, one list to approve and one limit per day.

The secret key is not kept anywhere else. If it is lost, run `new_key.py` again; only waiting requests are lost with it.

**To close it**, set `"key"` in `site/locate/setup.json` back to `null` and publish, or switch the workflow off at once
under Actions, locate, "Disable workflow".

**To let more in per day**, change `PER_DAY` in [`gate.py`](gate.py), and the number on the page.

## On one computer, without GitHub

```bash
visitors/serve.py            # then open http://localhost:8000/locate/
```

The same page then sends the recording to this computer, which searches it and shows the answer on the same page. It
needs what `./locate` needs: 4 cores, 8 GB of memory and room for a day of flights. It takes at most 4 a day too
(`--per-day`), one after the other. Only this computer can open the page. For others, put a tunnel or a web server with
https in front of it; browsers lock files only on https pages or on `localhost`.

## What the page accepts

- **Place:** the lower 48 states. The search looks nowhere else, so for a recording from elsewhere it should answer "not
  located". It can't notice by itself that a recording is from abroad.
- **Date:** from 2023-03-10, the first day in the archive of flights, up to yesterday. The one day that the archive
  lacks, and the hours in which it has almost nothing, are listed in [`when.js`](../site/locate/when.js).
- **Length:** 15 minutes to 2 hours, best 40 minutes or more: the longer it runs, the more planes pass. This was measured
  on ten development recordings of 40 minutes, with the start known to 30 minutes: whole, and then only their first or
  their last part.

  | Length | Located | Of these, at a wrong place |
  | --- | --- | --- |
  | 40 minutes | 9 of 10 | none |
  | 25 minutes | 9 of 20 | none |
  | 15 minutes | 5 of 20 | none |

  So a short recording gets an answer less often, but it wasn't given a wrong one. The search was developed on these
  recordings, so the table compares lengths; it doesn't say how many recordings of strangers will be located. Of longer
  ones only the first two hours are used, because a longer locked file would not fit GitHub's limit for attachments.
  With its date alone, a file of two hours took 1 minute to be made small in the browser and 8.5 minutes to be
  searched, on 4 cores with no flights stored before, and at most 6 GB of memory.

## The files

| File | What it does |
| --- | --- |
| [`site/locate/page.js`](../site/locate/page.js) | the page's flow; `sound.js` makes the sound small (with [mediabunny](https://github.com/Vanilagy/mediabunny) in `vendor/`, which reads MP3, M4A and other files piece by piece), `when.js` reads the dates and times, `lock.js` locks and unlocks, `sky.js`, `strip.js`, `draw.js` and `day.js` draw what moves |
| [`site/locate/answer.js`](../site/locate/answer.js) | the answer: `finding.js` is the map, `replay.js` the fly-overs, `deck.js` the slides, `chart.js`, `place.js` and `ink.js` help them, `keep.js` saves it as one file |
| [`site/how/`](../site/how/) | the parts that the page shares with the walkthrough: style, moving pictures, physics, maps |
| [`job.py`](job.py) | unlocks a request, runs `./locate`, locks the answer; the code on the slides is read from the running search, so it can't go out of date |
| [`gate.py`](gate.py) | the limit per day, and what the visitor is told |
| [`publish.py`](publish.py) | the branch `answers` |
| [`new_key.py`](new_key.py) | the pair of keys |
| [`serve.py`](serve.py) | the page on one computer |
| [`example.py`](example.py) | makes the page's two examples from real answers, without the planes' registrations |

```bash
uvx --with cryptography pytest -q visitors/tests          # the Python side
node --test visitors/tests/page.test.mjs                  # the page's side
```
