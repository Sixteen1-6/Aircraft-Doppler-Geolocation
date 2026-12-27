# flyby: from sound to place

`./locate` hands a recording and its date to this package. It gives back a place, a start time, how sure it is, and a
page that shows why. Nothing in between needs a person.

## The idea

A propeller plane hums on a steady note. Coming towards you it sounds higher, going away lower, and as it passes the
note slides down. **When it slides, and how fast, depends on where you stand:**

![One plane passes three listeners. The closest hears the pitch drop steeply, the farthest hears a long slow slide, and
each hears it at another moment.](how.svg)

Public flight data says where every plane was, every few seconds. So for any place on the map and any start time, the
program can work out what each plane *must* have sounded like there, and then ask the recording whether it did.

One plane fits at thousands of places. Two planes that both fit are rarer. Four planes that all fit, at one spot and with
one start time, hardly ever come from luck. How rarely is not a matter of opinion: every run measures it.

## The steps

Each step is one file, and each says on the screen what came out of it.

| Step | Its question | How it answers |
| --- | --- | --- |
| [`listen`](listen.py) | How loud is each pitch at each moment? | It draws the sound as a picture on a logarithmic scale, where all harmonics of a plane make the same line. Hum, wind and steady tones are taken out. |
| [`files`](files.py) | Only if there are several: when did each begin? | Their names say it, or what the device wrote into them. They become one recording with holes, with one unknown start. Files that follow each other are joined and listened to in one piece. |
| [`lines`](lines.py), [`templates`](templates.py) | Which planes pass? | It looks for lines that fall as a passing plane's must, then follows each one second by second, through turns too. The same search run backwards in time finds only false lines, and so shows how many to expect. The 16 clearest lines are used. |
| [`flights`](flights.py), [`ahead`](ahead.py), [`midnight`](midnight.py), [`ground`](ground.py) | Where was every plane? | Each propeller plane, helicopter and plane of unknown type over the lower 48 states, every 4 seconds of the day, without the jumps and speeds that no plane can make. If the recording runs past midnight UTC, the first flights of the next day too. The heights of the ground, every 500 m. For a new date a second process gets all this ready during the listening. |
| [`match`](match.py) | Does this plane explain that line? | It lays the plane's curve on the line and measures how much of the line lies on it. Then 100,000 random planes of the same day are laid on the same line, to see how often luck does as well. |
| [`notes`](notes.py), [`engines`](engines.py) | Does it sound like that aircraft? | It takes the motion out of the sound. What is left are the notes of the aircraft itself, and these are compared with the ones that its propeller or rotor and its cylinders make. For types whose speeds and blades it doesn't know, it goes by the kind of engine. |
| [`sweep`](sweep.py) | Where do several planes fit at once? | It tries every plane at every spot of the country, one spot every 500 m, for every start time of the day. |
| [`solve`](solve.py) | Where and when exactly? | At the best 200,000 of those it moves the place and the start until all curves lie on their lines as well as they can. The best thousand get there once more from eight sides, in case the first way ended beside the best fit. |
| [`verdict`](verdict.py) | Is that place clearly the one? | It compares the best place with all the wrong ones the same search has found. |
| [`area`](area.py) | Only if the state is known: what belongs to it? | The state's outline, and a little more, because outlines are drawn roughly: 5 km over the border into another state, 25 km out to sea. |
| [`report`](report.py) | Why? | One page with the map, the recording, and each fly-over with its plane's curve drawn over it. |

[`run.py`](run.py) puts them in order. It is the place to start reading the code.

## How a place earns its points

Every place gets points, and the most points win. A point is a natural logarithm: 2.3 points more mean ten times
likelier.

**A line that a plane explains adds points.** The *share* is the part of the line that lies on the plane's curve, from 0
to 1. The program then asks two questions about that share. How often does the right plane reach it? And how often does a
random plane of that day reach it, on this very line? The points are the logarithm of the first over the second. A long,
steep, clear line that no other plane fits is worth a lot. A short flat one that anything fits is worth next to nothing.
No rule had to be written for either: it follows from the count.

**A plane that should have been heard, but wasn't, takes points away.** Planes that come close and pass high overhead are
heard more often than those that stay far off or low over the horizon. That was measured on recordings from known places.

**It should also sound like that aircraft.** How fast the propeller or rotor of a type turns, how many blades it has and
how many cylinders its engine: [`notes.py`](notes.py) knows that for 136 types, which make up 95 % of the traffic that
counts here. So it knows their notes. If the notes that are heard suit the aircraft better than they suit the day's
planes on average, that adds points. If they don't, it takes some away. A helicopter can gain a lot like that, because
few aircraft sound like it. A Cessna gains little, because a hundred others do. Which type an aircraft is counts once,
however often it passes. For a type that isn't in the table, only the kind of engine counts: four cylinders, six
cylinders and turboprops hum at different pitches.

## Could it be luck?

The program looks at every spot of a country for every second of a day. With that many tries, something always fits a
little. So "it fits" proves nothing: the question is whether it fits better than luck can.

The run itself has the answer. At most one of its places is right. All the others are wrong, and they show what luck
reaches in this recording, on this day: so many places with 10 points, a few with 12, hardly one with 14. Carried on,
that says how many wrong places with the points of the best one were to be expected. This number is called *luck*, and
the verdict rests on it:

| Verdict | What it takes |
| --- | --- |
| **located** | luck makes a place this good in at most 1 of 50 recordings, *and* the best place is 3 points ahead of any place more than 2 km away, about ten times likelier, *and* at least two different planes fit there |
| **ambiguous** | luck makes one this good in at most 1 of 5 recordings, but it isn't enough to be sure: luck isn't rare enough, another place comes close, or only one plane fits, even if it passes twice |
| **not located** | luck does as well. The best guess is still named, as a guess |

The rule is the same whether nothing, a rough start time or an exact one is known. A narrower question leaves luck fewer
tries, so its best is worse, and the right place stands out more.

A very narrow question, a few minutes, may leave too few wrong places to learn from. Then the program looks further, at
the hours around the allowed starts, where every place is wrong. It counts the allowed part of the luck it finds there, a
quarter of it if a quarter of those starts were allowed. If even that gives fewer than ten wrong places, nobody can say
how likely luck is, and the answer is at most "ambiguous".

### If the state is known

Then a wrong place in another state does no harm, and luck has fewer tries. The program still searches the whole country,
because that shows how far luck gets, but it counts only the state's share. If 12 of the 900 wrong places lie in New York,
that is 13 of 901. The one more is the best place itself: if it is wrong too, there are 13. Without it, a state in which
no wrong place turned up would seem to have no luck at all, and anything would pass there. The same goes for an area
between two latitudes and two longitudes.

What was given may be wrong. So the program also looks outside. If a place there is clearly the one, or explains the same
planes better, the answer is not "located", and it names that place.

### If an area is only likely

Some clues point to a region without being certain, the birds in the recording for example. Such a region comes with a
trust, say 9 in 10, and rules nothing out. It is one more reason for a place, and so it adds points, or takes some away.
Say 1 in 10 of the wrong places lies in the region, but the right one lies there 9 times in 10. Then a place in it is 9
times likelier than before and gets 2.2 points more. One outside is 9 times less likely and gets 2.2 points less.

Luck counts the same way: a ninth of it for a place in the region, nine times as much for one outside. Both sides
together have as much luck as the whole country, so a region that is wrong doesn't make a wrong place "located" more
often. The answer without the region is always worked out as well, and a place that was "located" there is never kept
back. If the region puts another place first, or speaks against this one too strongly, the answer is "ambiguous" and
names it.

If the state is known as well, a place in the region is still as many times likelier than one outside, and both sides
together have the luck of the state. But within the state the region is never taken to be surer than its trust says,
because a wrong region often misses narrowly. A region that holds the whole state, or nothing of it, says nothing about
where in the state. It isn't used then, and the report says so.

## What it can't do

- **Jets** roar without a note. Only propeller planes, turboprops among them, and helicopters help.
- **Planes that send no position** can't be found. The report shows their lines as "no plane fits".
- **One plane** is never enough for a place, even if it passes again and again, as beside a training airfield. Two
  sometimes are, four usually are.
- **Another country, or the wrong date**: it searches the lower 48 states on the UTC date it is given, nothing else.
- **After midnight UTC, if only the date is known.** Planes heard then are left unexplained. With a start that is known to
  six hours or better, the next day's flights are used as well.

A result is a lead, not proof. [`docs/ACCURACY.md`](../docs/ACCURACY.md) says how often it is right, and where every number
in this code comes from.

## Working on it

```bash
python -m pytest flyby/tests          # a small made-up world, no downloads, about a minute
```

The tests check that the code does what it says. They can't say how well it finds real places: only real recordings can.
