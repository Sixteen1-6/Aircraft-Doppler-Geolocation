# Sound cues: what else in a recording gives away when and where it was made

The pipeline listens to planes. Two other cues proved their worth: the **mains hum** says when a recording was made, and
the **birds** say in what part of the country. The hum clock is in this folder. The bird detector already existed on
its own branch and is only measured here. The rest of this page says what we learned about every other cue. `./locate`
uses none of this. An optional command [lets the hum guide its search](#the-hum-clock-guides-the-search).

## The hum clock

The power grid's pitch is 60 Hz give or take a few hundredths. It wanders all day, the same at every outlet on one
grid, and never repeats. Lamps, transformers and air conditioners hum along with it, and an outdoor recorder near a
house picks that up, often far too faintly to hear. Matched against a log of the grid's pitch, the hum says when the
recording was made and on which of the three US grids.

No US grid publishes such a log. [`seismic-enf`](../seismic-enf/) rebuilds one for any day from public seismometers,
which pick up the hum by accident.

```bash
cd sound-cues
pip install -r ../seismic-enf/requirements.txt        # and ffmpeg
python -m soundcues.hum recording.flac 2024-04-06
```

The answer is `dated` or `not dated`. When dated it gives the start in seconds after midnight UTC, a tolerance, the
grid with the area it serves, and the chance that the date is wrong. The first run for a day builds the three grid
logs and keeps them in `$FLYOVER_DATA/gridlog`: about 3 minutes each when the stations that worked before still do
(`stations.json`), 15 minutes or more when it has to look for others. After that a clip takes about 15 seconds.

### How well it works

| 24 development clips, given the sound and the date only | |
| --- | --- |
| Dated | **16** |
| of these, right by the limit fixed beforehand: the start within 5 s, on the right grid | 15 |
| of these, outside that limit: the start 7 s off, on the right grid | 1 |
| Not dated | 8 |

The first version of this page counted a start within 10 s as right, and so all 16. That looser limit was set after the
results were known. The 10 s tolerance the command gives was chosen the same way, so these clips don't test it.

A false-alarm test ran every clip against logs it can't match: another day, another grid, or a log run backwards. In
216 such searches the rule would have given a date twice. A separate audit made 216 searches of its own and got three.

The older rule, from the research that built `seismic-enf`, follows one harmonic at a time. It dated 5 of the 24, all
rightly; one of those five the new matcher leaves undated. Adding up faint hum is what makes the difference.

Read this with care. The matcher was written while looking at the seven clips on the Texas grid. Its rule was fixed
before the logs of the other two grids were used ([`PROTOCOL.md`](PROTOCOL.md)); on the 17 clips there it dated 10.
All clips come from one project, one kind of recorder and one week. The sealed clips have not been run.

### When it can't help

- Nothing electric near the microphone, or a phone or video that filters low sounds out.
- Only the lower 48 states: Alaska, Hawaii and Quebec have grids of their own, for which there is no log here.
- It needs the right UTC date, and a recording that begins and ends on that day. Without a date, every day would need
  its own log.
- It says when, and which third of the country. It never says where in it.

## The hum clock guides the search

[`./locate`](../flyby/README.md) tries every start time of the day at every place in the country. When the hum clock can
date the recording, it needs to try only half a minute, on one of the three grids:

```bash
cd sound-cues
pip install -r ../requirements.txt                    # what ./locate needs
python -m soundcues.locate recording.flac 2024-04-06
```

1. The hum clock dates the recording. If it can't, the usual whole search runs.
2. The search tries the starts within 15 s of the hum's, in the area of its grid. If it can say "located", that is the
   answer.
3. If not, the whole search runs as well, because the hum can be wrong. A place that only the whole search is sure of is
   named beside the hum's, and the answer is "ambiguous", never "located".

`flyby/` is used as it is, not changed, and `./locate` stays the way to search without the hum.

### What it changes

**These numbers are from an earlier state of the search** (commit 2ff73d7). It has since become stricter about just the
kind of question the hum asks. They will be measured again when it is finished ([`PROTOCOL.md`](PROTOCOL.md)).

The 11 build clips of the search, given the sound and the date, on one computer with 4 cores:

| | Without the hum | With the hum |
| --- | --- | --- |
| "Located", at the right place (within 2 km) | 2 | **5** |
| "Located", at a wrong place | 0 | 0 |
| "Ambiguous", with the right place named | 0 | 1 |
| "Ambiguous", without it | 2 | 0 |
| "Not located" | 7 | 5 |
| Best guess right, whatever the verdict | 4 | **6** |
| Time for a clip, median | 96 s | **77 s** |
| Time for all 11 | 18.5 min | 20.5 min |

No clip that was right became wrong. Fewer starts to try means fewer planes that fit by luck, so fewer fly-overs are
enough to be sure.

The search itself drops from 50 s to 5 s, but listening for planes takes 25 to 65 s either way, and the hum clock adds
11 s. So the five clips that the hum settles are 41 % faster, and the six that need the whole search after it are 61 %
slower: five of them listen twice. If the search could be given what was already heard, that would save about 4 of the
20.5 minutes. The first recording of a new date also needs the grid logs, about 3 minutes for each of the three grids.

### When the hum is wrong

Each clip was run again with a hum that was wrong on purpose: 1 to 6 hours off, on a grid drawn at random. The two places
that the whole search is sure of were still named, as "ambiguous". But **one of the 11 was "located" at a wrong place**,
where two fly-overs happened to fit planes on the wrong grid at the wrong hour. The conditions set beforehand allowed
none, so that condition failed.

To see how often this happens, 198 more wrong hums were tried, 18 for each clip. One of them gave a wrong "located". The
search promises at most 1 in 50 when it only has luck to go on, so this is what to expect, and the rule was left as it
was. This second test was thought of after the first had failed. The hum clock itself gave a wrong date in 2 of 216 tries
to fool it, so both going wrong together should be rare. It can happen, and then nothing in the answer shows it.

**Read all of this with care.** The search was built on these 11 clips and the hum clock was tried on them, so this shows
that the two work together, not how often they are right on other recordings. The rules, the conditions and what came of
them are in [`PROTOCOL.md`](PROTOCOL.md).

## The other cues

Every cue was ranked by how much it can narrow the place or the time, whether it can be heard in an outdoor recording,
and whether there is open data to match it with. Then the best ones were tried on the 24 development clips. The sounds
were named by [CED](https://huggingface.co/mispeech/ced-small) (Apache-2.0), a free tagging model that runs on an
ordinary computer.

| Cue | Can give | Open data to match | Tried here | Verdict |
| --- | --- | --- | --- | --- |
| Mains hum, HVAC and motor harmonics | start to seconds, and the grid | public seismometers | 16 of 24 clips dated; 5 of 11 located instead of 2 | use it |
| Birds | the region | eBird checklists through GBIF (CC BY 4.0) | the true place is in its 90 % region for 24 of 24 clips; the region covers 12 % of the country | use it, on sound of 16 kHz or more |
| Rain | places where it rained at that minute | NOAA weather radar, public domain | heard in 2 clips, and the radar agrees; adds at most 1 bit | not worth a step |
| Thunder | places with lightning near by | NOAA GOES lightning maps, public domain | the tagger hears thunder where the nearest lightning was 1,400 km away | don't use |
| Train horns | a railway crossing within a few km | US railway crossing inventory, public domain | no clear one in 24 clips | open |
| Ship horns, sirens, trams, crossing signals | water, a town, a city | OpenStreetMap (ODbL) | no clear one | open |
| Church bells | the exact hour, so the start to seconds | none needed | one doubtful | open |
| Traffic, road and tire noise | town or country | road maps | not tried: the pipeline's spots are mostly near towns already | low |
| Echo, reverberation, absorption, occlusion, stereo | what the surroundings are like | none | not tried: nothing to match them with | no |

**Why not ask a large model where it was recorded?** In a [2026 test of 16 audio models](https://arxiv.org/abs/2601.03227)
the best one was off by about 480 km for half the clips, and did best when it heard people speak. A model is good at
naming sounds. Turning a name into a place is the job of a map.

### How the birds were measured

[`bird-locate` v0.1](https://github.com/Sixteen1-6/Aircraft-Doppler-Geolocation/tree/dev/bird-audio-geolocation/bird-locate)
names the birds with BirdNET (weights Apache-2.0) and scores every place in the lower 48 states by how often birders
report those species there in that month. It was run as it stood, with nothing changed, on the sound and the date.

| 24 development clips | eBird checklists (`--range gbif`) | BirdNET's own range model (its default) |
| --- | --- | --- |
| True place inside the 90 % region | 24 | 24 |
| True place inside the 50 % region | 16 | 21 |
| Size of the 90 % region, median | 12 % of the country | 28 % |
| Best guess to the true place, median | 182 km | 479 km |
| Added to a map of where birders are, mean (least) | 3.2 bits (0.6) | 1.8 bits (0.5) |

One bit halves the places left. Each clip's map also suits its own place better than the places of the other clips:
swapping the maps between the nine groups of places never did as well in 20,000 tries.

**The sound must keep its high notes.** The results above are for the original recordings at 48 kHz. The test suite's own
clips (TS21 on) are cut at 4 kHz, which is enough for planes and drops nearly all bird song:

| eBird checklists; sizes and distances are medians | 48 kHz, 10 clips | 16 kHz, the same 10 | 4 kHz, all 24 |
| --- | --- | --- | --- |
| Species it could use | 22 | 17 | 4 |
| Said "no usable bird cue" | 0 | 0 | 18 |
| True place inside the 90 % region | 10 | 9 | 24, but it covers most of the country |
| Size of the 90 % region | 12 % | 13 % | 71 % |
| Best guess to the true place | 132 km | 336 km | 719 km |

The 48 kHz pieces come from the same recordings and are as long as the clips, but begin up to 78 s earlier or 1.5 s
later: they were cut by the recorder's own clock.

**How steady it is.** Where the detector's 3-second windows fall changes the answer. The bar for a species depends on the
clearest wrong bird, so a cut that begins half a second earlier can halve the number of species. An audit made two more
cuts of two of the recordings, a few seconds apart. The region held the true place in every cut, but its size can change
by a factor of two:

| Three cuts of each | Species used | Size of the 90 % region |
| --- | --- | --- |
| First recording | 29, 15, 28 | 17 %, 21 %, 10 % of the country |
| Second recording | 30, 23, 38 | 12 %, 12 %, 10 % |

The 24 places are in a few states and one week of April, when birds sing most. On 14 recordings from every region and
season the same source had the true place in its 90 % region 14 times too, with a region of 18 % of the country.

### How rain was measured

684 one-minute samples from three recorders, outside the test clips, were tagged and compared with the radar. In heavy
rain (2.5 mm an hour or more) the tagger heard it in 45 % of the minutes, in dry weather in 3 %. One of the three
recorders heard no rain at all, so silence says nothing. Rain fell on about 5 % of the country at any time that day, so
even a sure "rain" rules out much less than one bird does.

## Files

| File | What it is |
| --- | --- |
| [`PROTOCOL.md`](PROTOCOL.md) | how each cue is judged, written before any answer was used |
| `soundcues/hum.py` | the hum clock's command: decides, and gives the answer |
| `soundcues/locate.py` | the command that lets the hum guide the search |
| `soundcues/humclock.py` | the matcher |
| `soundcues/gridlog.py`, `stations.json` | builds and keeps the grid logs |
| `tests/` | `python -m pytest sound-cues`, no downloads |

Seismic data come from the public archives of each network; every log's JSON file lists them. Credit those networks
when you publish a result.
