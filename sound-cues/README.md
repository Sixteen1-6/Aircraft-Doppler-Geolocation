# Sound cues: what else in a recording gives away when and where it was made

The pipeline listens to planes. Two other cues proved their worth: the **mains hum** says when a recording was made, and
the **birds** say in what part of the country. The hum clock is in this folder. The bird detector has
[its own](../bird-locate/) and is only measured here. The rest of this page says what we learned about every other cue.
`./locate` uses the hum unless you turn it off, and the birds if you ask it to:
[`--no-hum` and `--birds`](#the-hum-and-the-birds-in-locate).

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
chance that the start is farther off than that, and the grid with the area it serves. The first run for a day gets the
three grid logs and keeps them in `$FLYOVER_DATA/gridlog`. For nearly every day since January 2025 they are a download
of 2 MB ([`hum-data/`](../hum-data/README.md)). For any other day it builds them: about 3 minutes each when the stations
that worked before still do (`stations.json`), 15 minutes or more when it has to look for others. After that a clip
takes about 15 seconds.

### How well it works

| 24 development clips, given the sound and the date only | |
| --- | --- |
| Dated | **16** |
| of these, right by the limit fixed beforehand: the start within 5 s, on the right grid | 15 |
| of these, outside that limit: the start 7 s off, on the right grid | 1 |
| Not dated | 8 |

The first version of this page counted a start within 10 s as right, and so all 16. That looser limit was set after the
results were known.

**In the blind test** of 67 sealed recordings, given the sound and the date only, it dated 35, all on the right grid. 31 of
the starts are within 5 s of the true one, 32 within 10 s and 33 within 15 s, which is the tolerance that the command gives
and the search allows for. The other two are less than a minute off, and in at least one of them the hum was wrong, not the
recorder's clock. So take a start from the hum to be off by more than 15 s in about 1 of 17 cases, however far it leads.
Until this test the command gave a chance of 1 in 1,000. That was measured on logs that can't match, so it only said how
rarely a clip fits a wrong grid or a wrong time of day. It said nothing about a start that is a little off on the right log.

A false-alarm test ran every clip against logs it can't match: another day, another grid, or a log run backwards. In 216
such searches the rule would have given a date twice. A separate audit made 216 searches of its own and got three. With
the packed days it asked 4,494 times about a wrong day and got 57, which is 1 in 80. Nearly all of these lead by less
than 2, where right starts are rare. So with such a small lead the command gives a chance of 0.3 that the start is
wrong, and otherwise 0.06.

The older rule, from the research that built `seismic-enf`, follows one harmonic at a time. It dated 5 of the 24, all
rightly; one of those five the new matcher leaves undated. Adding up faint hum is what makes the difference.

Read this with care. The matcher was written while looking at the seven clips on the Texas grid. Its rule was fixed
before the logs of the other two grids were used ([`PROTOCOL.md`](PROTOCOL.md)); on the 17 clips there it dated 10.
These 24 clips come from one project, one kind of recorder and one week. The blind test above has 40 from elsewhere.

On 2026-12-24 the finished clock was run on 11 recordings that it had never been tried on: Oyster Bay, a video from
September 2026, and TS01 to TS10. It dated 5 of them, all within 5 s of the true start and on the right grid.

### When it can't help

- Nothing electric near the microphone, or a phone or video that filters low sounds out.
- Only the lower 48 states: Alaska, Hawaii and Quebec have grids of their own, for which there is no log here.
- It needs the right UTC date, and a recording that begins and ends on that day. Without a date, every day would need
  its own log.
- It says when, and which third of the country. It never says where in it.

## The hum and the birds in ./locate

[`./locate`](../flyby/README.md) tries every start time of the day at every place in the country. Other sounds in the
recording can tell it where to look:

```bash
./locate recording.flac 2024-04-06                       with the hum
./locate recording.flac 2024-04-06 --birds               with the hum and the birds
./locate recording.flac 2024-04-06 --no-hum              with neither
```

The hum is used unless you turn it off, the birds only if you ask for them. Both work together with a start, a state or an
area that you know. If you give the start to within 15 s, the hum isn't asked, because it can't tell more (`--hum` asks it
all the same). Neither works with several files. In an INPUT.json they are `"hum": false` and `"birds": true`. If the birds
should be heard in another file, because the one with the planes was made smaller, that is `"birds_audio"`.

| | the hum | `--birds` |
| --- | --- | --- |
| Says | when the recording began, to 15 s, and on which of the three power grids | a region that holds the place 9 times in 10 |
| Needs | something electric near by | a file with 16,000 samples a second or more, and birds |
| Asks the network for | the day's pitch of the power grids, packed for nearly every day since January 2025 ([2 MB](../hum-data/README.md)). For any other day the ground motion at some 40 public seismometers (about 1.2 GB, once) | [BirdNET](https://github.com/birdnet-team) (394 MB, once), and from GBIF how often birders report these species in that month |
| Takes | 15 s; up to 10 minutes more for a date that isn't packed | 40 s for an hour of sound with four processor cores; 3 minutes more to set up the first time |

Both are heard while the search listens for planes, so an hour of sound with both takes about 3 minutes in all, once
the log of the day and the bird model are there. Plan for 7 GB of free memory: the birds take almost 2 of it.

If one of them can't say anything, the search goes on without it, and the answer says why. The same holds if the network
fails, if the day's hum isn't there after 12 minutes, or the birds after 20, and if the data centre of the seismometers
gives nothing more that day: it allows [1 GiB a day](https://docs.earthscope.org/user-limits/) to each internet address,
about one date that isn't packed. The sound itself never leaves your computer. The data centres of the seismometers see
which day is asked for. If one of them fails, it is asked again the next time. A packed day comes from GitHub, which
shows everybody how often each file was downloaded, but not by whom.

### How they are used

Neither is always right. So they make a place surer or less sure, but never hide one:

- **The hum** asks the search a second question: only starts within 15 s of the hum's, only in the area of its grid. The
  whole day and the whole country are searched as well. If the planes are sure of another place there, both are named,
  and the answer is "ambiguous", never "located".
- **The birds'** region counts as 9 parts of 10 likely. A place inside needs less proof from the planes, a place outside
  more. If the planes are sure of a place without the birds, it is always named. Beside the hum, the region only says
  where on that power grid the place probably is, and isn't used if it can't tell.

[`PROTOCOL.md`](PROTOCOL.md) has the exact rules. They were written down, and corrected by an audit, before anything was
measured. Two faults in the code came to light during the measurement. What they touched was measured again.

### What they change

**In a blind test** on 67 sealed recordings, knowing only the date, and none of them ever used to build this:

| "Located" at the right place | neither | `--hum` | `--birds` | both |
| --- | --- | --- | --- | --- |
| all 67 | 23 | 29 | 24 | **30** |
| of these, 20 ordinary hours, drawn without looking at the flights | 3 | 3 | 3 | **3** |
| the 27 made like the recordings both were developed on | 7 | 12 | 8 | **13** |
| the 40 from other recorders, places and years | 16 | 17 | 16 | **17** |

None was "located" at a wrong place, and none that was located without the two was lost. **Expect the gain of the last row,
1 of 40, unless your recording is like the ones they were developed on.** Before the test it was written down that they
would be switched on for everybody only with at least 2 more in that row, so neither passed. That the hum is on from the
start all the same is the choice of this project's owner.
[`docs/ACCURACY.md`](../docs/ACCURACY.md#the-same-67-with-the-state-the-hum-and-the-birds) has the rules and all results.

**The hum helps when it can be read**, which was so in 35 of the 67, and mostly where few planes passed. **The birds help
little:** they gave a region for 48 of the 67, and all 48 hold the place, but that made only one unsure answer sure. They
can help only where the planes alone are almost sure. That is more likely when the start is
[roughly known too](../docs/ACCURACY.md#if-an-area-is-only-likely), which wasn't tried with real birds.

**A wrong hum has a price.** It hardly ever leads to a wrong place, but it makes the program doubt a right one. With made-up
wrong hums none of 402 answers in the blind test was "located" at a wrong place. But all 138 that were rightly "located"
without the hum turned into "ambiguous", with the right place still named. With the birds of another recording it was none
of 154, and 4 of 45 right ones were no longer sure.

**Before the blind test** both were tried on the 35 real recordings that this project was built with. These are not figures
for new recordings:

| 35 recordings | neither | `--hum` | `--birds` | both |
| --- | --- | --- | --- | --- |
| "located" at the right place | 15 | 19 | 15 | 19 |
| "located" at a wrong place | 0 | 0 | 0 | 0 |
| best guess within 2 km, sure or not | 18 | 24 | 18 | 25 |

The search was built on many of these, and the four that the hum adds are all among the 24 on which the hum clock was built.
On the 11 others, which the hum clock had never heard, it gave the right start for 5 and said nothing for 6. With 18 made-up
wrong hums for each of the 35, 2 of 630 answers were "located" at a wrong place, and with the birds of another recording 4
of 206, just within the 1 in 50 that the program allows itself. Ten older blind recordings, asked once with the finished
code, came out alike: 6 "located" with neither option, 7 with the hum, 6 with the birds, 7 with both, none at a wrong place.

## The other cues

Every cue was ranked by how much it can narrow the place or the time, whether it can be heard in an outdoor recording,
and whether there is open data to match it with. Then the best ones were tried on the 24 development clips. The sounds
were named by [CED](https://huggingface.co/mispeech/ced-small) (Apache-2.0), a free tagging model that runs on an
ordinary computer.

| Cue | Can give | Open data to match | Tried here | Verdict |
| --- | --- | --- | --- | --- |
| Mains hum, HVAC and motor harmonics | start to seconds, and the grid | public seismometers | in the blind test 35 of 67 recordings dated, 33 of them within 15 s; 29 located instead of 23 | used by `./locate`, unless `--no-hum` turns it off |
| Birds | the region | eBird checklists through GBIF (CC BY 4.0) | in the blind test 48 of 67 got a region, and all 48 hold the true place; 24 located instead of 23. The region covers 12 % of the country (24 development clips) | `./locate --birds`, on sound of 16 kHz or more |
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

[`bird-locate` v0.1](../bird-locate/)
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
| `soundcues/hints.py` | what the hum and the birds say, for `./locate` |
| `soundcues/guide.py` | how the search uses them |
| `soundcues/many.py` | asks many questions about one recording at once, for tests |
| `soundcues/humclock.py` | the matcher |
| `soundcues/gridlog.py`, `stations.json` | builds and keeps the grid logs |
| `tests/` | `python -m pytest sound-cues`, no downloads |

Seismic data come from the public archives of each network; every log's JSON file lists them. Credit those networks
when you publish a result.
