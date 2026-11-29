# Practical limits for jet-pass geolocation: flight-data coverage, altitude, audibility, recording chain, geometry

Scope: United States, 2023-2026. Jets only. Compiled 2026-11-28.

Reading conventions used below:
- "derived" = my own arithmetic from the cited inputs; the arithmetic is shown.
- "via search snippet" = the number was returned by a search summary of the named page; the page itself refused automated fetch (faa.gov, bts.gov and dtic.mil all returned HTTP 403), so the figure was not read in its original table.
- "local archive" = measured by me on the project's own adsb.lol day (2026-09-08, `$FLYOVER_DATA/adsb_conus/traces`, sampled with [`../scripts/trace_stats.py`](../scripts/trace_stats.py)), not from the web.

---

## 1. ADS-B equipage and archive coverage: jets versus piston general aviation

### Takeaway
Jets are the best-covered population in a crowd-sourced archive: they must carry 1090 MHz ADS-B Out to enter Class A/B/C airspace, they spend their flights inside rule airspace, and neither FAA privacy program (LADD, PIA) removes a track from an unfiltered receiver network such as adsb.lol. The real coverage holes for jets are (a) military aircraft, which have a standing regulatory exception, and (b) the last few hundred metres above the ground far from any volunteer receiver; piston GA has two extra holes that jets do not (no equipage outside rule airspace, and 978 MHz UAT that most hobby receivers do not decode).

### Cited Findings
- The US mandate (14 CFR 91.225) "applies to operations in Domestic Class A/B/C airspace, and Domestic Class E airspace above 10,000 ft MSL or 2,500 ft above the local terrain, whichever is higher"; it does not apply beyond 12 NM from the coast. — [FAA paper to ICAO SURICG/9, IP/13, May 2024](https://www.icao.int/sites/default/files/APAC/Meetings/2024/2024%20SURICG-9/4-Information%20Papers/IP13_USA-AI.6-ADS-B-Equipage-and-Quality-Performance.pdf); rule text at [14 CFR 91.225](https://www.ecfr.gov/current/title-14/section-91.225) (rule text not re-fetched in this session; it additionally covers the 30 NM "Mode C veil" around Class B primary airports from the surface to 10,000 ft MSL, and requires 1090ES rather than UAT in Class A, i.e. at and above FL180).
- FAA's ADS-B Performance Monitor counted 168,434 ICAO addresses broadcasting ADS-B Version 2 inside US ground-station coverage in March 2024 (up from 159,911 in April 2022); only 20 Version 0 and 57 Version 1 addresses remained. — [FAA/ICAO IP/13](https://www.icao.int/sites/default/files/APAC/Meetings/2024/2024%20SURICG-9/4-Information%20Papers/IP13_USA-AI.6-ADS-B-Equipage-and-Quality-Performance.pdf)
- By link type (same period): 126,917 addresses on 1090ES, 40,230 on 978 MHz UAT (it peaked at 41,344 in Nov 2022), and about 1,260-1,310 "dual". — [FAA/ICAO IP/13](https://www.icao.int/sites/default/files/APAC/Meetings/2024/2024%20SURICG-9/4-Information%20Papers/IP13_USA-AI.6-ADS-B-Equipage-and-Quality-Performance.pdf)
- Air carrier fleet: 9,926 air-carrier aircraft were observed in the two months ending 9 April 2024, of which 3,131 (31.5 %) were foreign-registered; 9,575 operated inside rule airspace. 98.6 % of their position reports had NIC 8 (containment radius < 0.1 NM = 185 m) and 99.98 % had NIC >= 7 (< 0.2 NM); for NACp, about 91 % of reports claimed estimated position uncertainty below 30 m (NACp 9: 40.9 %, NACp 10: 53.4 %, NACp 11: 1.1 %). — [FAA/ICAO IP/13](https://www.icao.int/sites/default/files/APAC/Meetings/2024/2024%20SURICG-9/4-Information%20Papers/IP13_USA-AI.6-ADS-B-Equipage-and-Quality-Performance.pdf)
- FAA's equipage table lists 111,398 equipped US general-aviation fixed-wing aircraft as of 1 Jan 2025 (105,744 "good installs", 5,654 non-performing emitters). — [FAA Current Equipage Levels](https://www.faa.gov/air_traffic/technology/equipadsb/installation/current_equipage_levels) (via search snippet)
- Compliance by segment, secondhand: "88 % for business aircraft, but only around 40 % for light GA based on raw data". — [Plane & Pilot](https://planeandpilotmag.com/the-ga-fleet-is-ready-for-the-ads-b-mandate-well-not-really-but-kind-of/) (via search snippet; method not verified). Pre-mandate baseline: 44 % of GA aircraft equipped in Sept 2019. — [General Aviation News](https://generalaviationnews.com/2019/09/19/only-44-of-ga-aircraft-equipped-with-ads-b)
- readsb trace files: `--json-trace-interval` is the "interval after which a new position will guaranteed to be written to the trace"; default 30 s; setting 0.1 writes every received position. — [readsb man page](https://dyn.manpages.debian.org/unstable/readsb/readsb.1.en.html); [wiedehopf/readsb](https://github.com/wiedehopf/readsb)
- adsb.lol `globe_history` is a daily dump of the production readsb trace directory (gzip JSON), fed by adsb.lol feeders and partners (FlyItalyADSB, TheAirTraffic.com); ODbL licence; about 1,455 GiB for 2024. The README states no coverage caveats and no feeder count. — [adsblol/globe_history_2024](https://github.com/adsblol/globe_history_2024)
- local archive (measured by me on a random sample of 4,000 of the 48,496 CONUS trace files for 2026-09-08; gaps longer than 120 s treated as coverage breaks and excluded; altitude is barometric, not height above ground). Time between consecutive trace points:

  | Barometric altitude | Median gap | 25th-75th percentile | 90th percentile | 99th percentile | Point pairs |
  |---|---|---|---|---|---|
  | below 3,000 ft | 2.0 s | 0.9-4.5 s | 8.2 s | 19.8 s | 1.65 million |
  | 3,000-10,000 ft | 3.1 s | 1.7-6.4 s | 12.6 s | 19.9 s | 1.39 million |
  | 10,000 ft and above | 12.3 s | 4.7-19.6 s | 19.9 s | 20.0 s | 1.44 million |
  | all | 3.7 s | 1.5-10.1 s | 19.6 s | 20.0 s | 4.48 million |

  So in this archive the guaranteed interval behaves as about 20 s (not the 30 s readsb default), and low, manoeuvring aircraft are sampled every 1-5 s. — local archive, `$FLYOVER_DATA/adsb_conus/traces`, sampled with [`../scripts/trace_stats.py`](../scripts/trace_stats.py); trace format per [wiedehopf/readsb](https://github.com/wiedehopf/readsb)
- local archive, same 4,000-file sample, position source of each trace point: direct ADS-B with ICAO address 94.7 % of points; ADS-R (FAA ground rebroadcast of aircraft on the other link, in practice 978 MHz UAT aircraft) 3.6 %; TIS-B (FAA rebroadcast of radar targets that have no ADS-B) 1.1 %; MLAT 0.37 %. By aircraft (dominant source): direct ADS-B 2,850 (71.3 %); TIS-B track-file or other non-ICAO targets 809 (20.2 %); ADS-R 282 (7.1 %); MLAT 26 (0.65 %). 816 of the 4,000 files (20.4 %) have non-ICAO ("~") identifiers. — local archive
- local archive, same sample, database flags carried in the trace files: LADD 299 aircraft (7.5 %), military 122 (3.1 %), PIA 3 (0.08 %). These aircraft are present with full tracks, which confirms directly that adsb.lol does not filter them. — local archive
- adsb.lol, adsb.fi and airplanes.live run the same tar1090/readsb software and "none of them filter military or LADD aircraft". — [MiGFlug flight-tracker comparison](https://migflug.com/afterburner/?p=33702377) (secondary source). Aircraft using a PIA address are still displayed on ADS-B Exchange. — [Bellingcat toolkit](https://bellingcat.gitbook.io/toolkit/more/all-tools/ads-b-exchange)
- PIA (Privacy ICAO Address) is open only to US-registered, 1090 MHz-equipped aircraft; 74 users had enrolled between launch (19 Dec 2019) and Nov 2020; FAA streamlined the program in late 2024. — [FAA ADS-B Privacy](https://www.faa.gov/air_traffic/technology/equipadsb/privacy) (via search snippet); [Aviation Today, Nov 2020](https://www.aviationtoday.com/2020/11/04/faa-privacy-icao-program-gains-foothold-extent-limited-thus-far/); [AOPA, Apr 2025](https://aopa.org/news-and-media/all-news/2025/april/03/faa-enables-aircraft-registration-privacy)
- Military: FAA finalized in 2019 two accommodations for DoD aircraft "not equipped with ADS-B or not transmitting ADS-B Out data" for security reasons. — [DCMA/DoD memorandum, 9 Oct 2019](https://www.dcma.mil/Portals/31/Documents/Aircraft%20Operations/38ADS-B_MFR_(10-9-19).pdf); rule change at [84 FR, 18 July 2019](https://www.govinfo.gov/content/pkg/FR-2019-07-18/html/2019-15248.htm). GAO found ADS-B Out lets adversaries track military aircraft. — [GAO-18-177](https://www.gao.gov/products/gao-18-177). The Army helicopter in the January 2025 DCA collision was not transmitting ADS-B Out, and GAO estimated about 11,000 military flights a year in the National Capital Region (2017-2019). — [Senate Commerce Committee, March 2025](https://www.commerce.senate.gov/2025/3/cantwell-asks-dod-to-explain-why-capital-area-flights-aren-t-using-key-safety-feature/bdfb1c52-0d31-4bf6-afc1-a5d3358e98d6)
- Crowd-sourced reception is not only line-of-sight limited: raising the receiver lowers the altitude threshold, but "signal strength and interference also matter". — [Modelling ADS-B Reception Probability Using OpenSky Data, J. Open Aviation Science](https://journals.open.tudelft.nl/joas/article/download/7895/6437?inline=1). "Not all aircraft are equipped with ADS-B nor are all ADS-B aircraft surveilled by the OpenSky Network." — [MIT Lincoln Laboratory, 2020](https://www.ll.mit.edu/r-d/publications/frequency-ads-b-equipped-manned-aircraft-observed-opensky-network)
- The Nov 2026 AircraftWitness benchmark (the study that motivates this work) reports, for propeller/rotor Doppler: best locator within 1 km at 4 of 24 pre-registered locations (chance 0.57), 6-8 % of 360 clips on a GPS-timed network, and at most 2 placements from 1,600 random public recordings; it used a 300 s time tolerance and a 20 km search square. — [arXiv:2611.08791](https://arxiv.org/abs/2611.08791). Note: the abstract does not itself give the "no matching archived flight" failure breakdown quoted in our brief; that is in the body, which I did not read.

### Inferences
- derived: UAT-only share of US ADS-B addresses = 40,230 / 168,434 = 23.9 %; 1090ES share = 126,917 / 168,434 = 75.4 %. UAT is legal only below FL180, so it is essentially a piston-GA link. A typical volunteer feeder is a single 1090 MHz dongle, so a large part of that 24 % is invisible to a crowd-sourced archive unless a nearby feeder also runs a 978 MHz receiver. Jets cannot use UAT-only (they fly in Class A), so this hole does not exist for jets. This is a second, independent reason (besides non-equipage) why piston GA goes missing and jets do not.
- derived: US-registered air-carrier aircraft seen in two months = 9,926 - 3,131 = 6,795. All are ADS-B V2 with sub-200 m containment, i.e. effectively 100 % equipage for airliners.
- LADD and PIA do not delete tracks from adsb.lol. LADD only binds vendors that take FAA data feeds; PIA swaps the 24-bit address for one not tied to the registry. For track matching we need position versus time, not identity, so both programs are irrelevant to us except that a PIA aircraft's type cannot be looked up from the registry (so "is it a jet?" must be inferred from speed/altitude).
- The practical holes for jets are therefore: (1) military jets using the 91.225(f)-type exception or broadcasting Mode S without position (these appear only if four or more feeders can multilaterate them, and MLAT positions are noisier and sparser); (2) low altitude away from feeders. Hub airports sit in dense feeder areas, so a jet on final at 300 m AGL over a city is almost always received; a business jet on approach to a rural airport may drop out below roughly 300-600 m AGL.
- Trace density is good enough for jets. derived from the local-archive medians: below 3,000 ft a point every 2.0 s is 2.0 x 75 = 150 m of travel on approach; at 3,000-10,000 ft, 3.1 x 129 = 400 m at 250 kt; in cruise, 12.3 x 240 = 3.0 km (worst case 20 x 240 = 4.8 km). For a steady pass, linear interpolation is adequate; the worst-case mid-interval error from an unmodelled 0.5 m/s2 deceleration over a 20 s gap is a x T^2 / 8 = 0.5 x 400 / 8 = 25 m (derived), i.e. well under 1 s of along-track time on approach.
- derived from the local sample, scaled to the full day (x 48,496 / 4,000 = 12.1): about 9,900 of the 48,496 "aircraft" are non-ICAO TIS-B fragments, i.e. radar targets without ADS-B that FAA ground stations rebroadcast only while an ADS-B In client is nearby; they average about 30 points each (24,000 TIS-B non-ICAO points / 809 targets) and one airframe can appear as several fragments. This is the non-equipped, mostly piston population, visible only in scraps. About 3,400 aircraft (7.1 %) are known mainly through ADS-R, i.e. UAT aircraft seen second-hand. About 3,600 LADD-flagged, 1,480 military-flagged and 36 PIA aircraft are present. Sampling error on these shares is under +/-1.3 percentage points (95 %, n = 4,000). No jet depends on TIS-B or ADS-R, so the 94.7 % direct-ADS-B share of points understates how completely jets are covered.
- The count of distinct ICAO airframes on the archive day is therefore nearer 48,496 x (1 - 0.204) = 38,600 than 48,500 (derived).

### Gaps
- No authoritative percentage of the piston fleet that is equipped: FAA publishes counts, and I could not fetch the active-fleet denominator (FAA GA Survey / GAMA Databook table 2.2). The "about 40 % of light GA" figure is secondhand.
- No published measurement of what share of low-altitude GA flights are absent from adsb.lol specifically; the only quantitative evidence is our own archive and the AircraftWitness body text.
- No current PIA enrolment number (the 74 is from 2020), no count of LADD-listed aircraft, and no current DoD equipage percentage.
- adsb.lol publishes no feeder map or low-altitude coverage statement that I could find. That LADD, PIA and military aircraft are present is confirmed from the archive itself rather than from adsb.lol documentation.
- The local sample was not split by aircraft type or by height above ground, so "how often does a jet track stop before touchdown" is still unmeasured; it is a short follow-up on the same files.

---

## 2. How many jets versus non-jets fly over the continental US in a day

### Takeaway
FAA handles about 44,000-45,000 flights a day with roughly 5,500 airborne at peak; the project's own archive day shows 48,496 distinct aircraft over CONUS of which about 13,000 (27 %) are jets. Jets are the minority of airframes but the large majority of low-altitude traffic near big cities, because each airliner flies several legs a day into a few dozen hub airports.

### Cited Findings
- FAA Air Traffic Organization: 44,360 average daily flights and 5,500 aircraft in the sky at peak operational times (current page); the FY2019 edition gave 45,000 daily flights and 2.9 million passengers a day; earlier editions gave 5,000 at peak (2018) and 7,000 "at any given time" (2016). — [FAA Air Traffic By The Numbers](https://www.faa.gov/air_traffic/by_the_numbers) (via search snippet)
- 9,926 air-carrier airframes (6,795 US-registered) were seen by FAA ground stations in a two-month window in 2024. — [FAA/ICAO IP/13](https://www.icao.int/sites/default/files/APAC/Meetings/2024/2024%20SURICG-9/4-Information%20Papers/IP13_USA-AI.6-ADS-B-Equipage-and-Quality-Performance.pdf)
- Project archive, 2026-09-08: 48,496 aircraft with traces over the continental US. — local archive (project memory note `local-data-setup`); "roughly 13,000 jets" is the figure given in the research brief.

### Inferences
- derived: jets = 13,000 / 48,500 = 26.8 % of trace files on the archive day. About 20 % of the trace files are non-ICAO TIS-B fragments rather than airframes (section 1), so against roughly 38,600 real ICAO airframes the jet share is about 13,000 / 38,600 = 34 % (derived; assumes the 13,000 jet count excludes TIS-B fragments).
- The FAA's 44,360 counts flights it handles (mostly IFR); the archive's 48,496 counts airframes including VFR GA, so the two are not the same quantity. A rough reconciliation: about 7,000 airliners flying 3-5 legs each gives 21,000-35,000 airline flights, which is the bulk of the FAA daily total; the remaining airframes are mostly GA flying one or two short legs.
- For a listener, what matters is passes per hour below about 2 km. A single busy arrival runway delivers 30-40 jets an hour on one line; a non-towered GA field delivers a handful of piston aircraft an hour on scattered tracks. So near any hub the heard-aircraft population is jet-dominated even though jets are 27 % of airframes.

### Gaps
- I could not fetch the FAA "by the numbers" PDF for the split of daily flights into scheduled passenger, cargo, air taxi, GA and military, nor any OpenSky/adsb.lol published daily jet/non-jet count. The 13,000 figure is the project's own.
- Number of jet passes per day below a given height at a given place is not published anywhere I found; it has to be computed from the archive.

---

## 3. Where and how low jets fly; who lives under them

### Takeaway
Jets are below 1 km above ground only within about 19 km of the runway on arrival and roughly 10-12 km on departure; below 3 km within about 57 km on arrival. The only official population figure is for the loudest zone (DNL 65 dB): about 430,000 people in 2018, roughly 0.13 % of the US population. No source gives the population or area under jets below 1, 2 or 3 km; that has to be computed from the archive.

### Cited Findings
- 250 kt indicated airspeed limit below 10,000 ft MSL; 200 kt at or below 2,500 ft AGL within 4 NM of a Class C/D primary airport and beneath Class B. — [14 CFR 91.117](https://www.ecfr.gov/current/title-14/section-91.117) (rule text not re-fetched in this session)
- Departure obstacle-clearance standard: cross the departure end of the runway at least 35 ft up, climb to 400 ft before turning, and maintain at least 200 ft per NM. — [FAA AIM text](https://faraim.org/faa/aim/358/pdf.txt) (via search snippet)
- Noise-abatement departures: NADP 1 keys on 800, 1,500 and 3,000 ft above field elevation (flaps held until 3,000 ft AGL); NADP 2 reduces thrust and retracts flaps from about 800 ft AGL; thrust reduction is operator-specified. — [AOPA, NADP 1 versus NADP 2](https://www.aopa.org/news-and-media/all-news/2018/november/19/nadp-1-versus-nadp-2); [City of Newport Beach / John Wayne Airport study](https://newportbeachca.gov/home/showpublisheddocument?id=62372); [FAA AC 91-53A](https://www.faa.gov/documentLibrary/media/Advisory_Circular/ac91-53.pdf) (all via search snippet)
- People exposed to "significant" aircraft noise (DNL 65 dB or more): about 7 million in the 1970s, 430,000 in 2018 (FAA estimate, NPIAS 2021-2025). — [CRS R46920, Federal Airport Noise Regulations and Programs](https://www.everycrsreport.com/reports/R46920.html); annual series (with a COVID dip in 2020) at [BTS](https://www.bts.gov/content/number-people-residing-areas-significant-noise-exposure-around-us-airports) (table values not retrievable, HTTP 403)
- FAA's Neighborhood Environmental Survey (about 10,000 people near 20 airports) found significant annoyance at levels "as low as DNL 50 dB and DNL 55 dB". — [CRS R46920](https://www.everycrsreport.com/reports/R46920.html)
- A DOT-hosted study modelled US exposure areas at DNL 45, DNL 65 and Lnight 45 for 1995-2015. — [ROSA P dot/73727](https://rosap.ntl.bts.gov/view/dot/73727/dot_73727_DS1.pdf) (existence and thresholds via search snippet; numbers not read)
- Measured jet levels well away from airports (EASA BANOERAC, 1,118 valid events near Madrid): regression LAmax 46.1 dB(A) at 5 km slant distance in climb, 40.0 dB(A) at 5 km in descent, 36.9 dB(A) at 10 km in cruise; "noise in the descent phase is clearly audible". — [EASA BANOERAC executive summary, 2009](https://www.easa.europa.eu/sites/default/files/dfu/BANOERAC%20Executive%20summary.pdf)

### Inferences
- derived, 3-degree glide path, height = distance x tan 3 deg = 0.0524 x distance (plus about 15 m threshold crossing height):

  | Distance from threshold | Height above runway |
  |---|---|
  | 5 km | 262 m (860 ft) |
  | 10 km | 524 m (1,720 ft) |
  | 20 km | 1,048 m (3,440 ft) |
  | 30 km | 1,572 m (5,160 ft) |

  Inverse: below 1 km within 19.1 km, below 2 km within 38.2 km, below 3 km within 57.2 km of the threshold. Real arrivals usually fly level at 2,000-4,000 ft before intercepting the glide path, so beyond about 12-20 km they are lower than this line, not higher.
- derived, departure floor from the 200 ft/NM standard (worst case, not typical): 35 ft + 200 ft/NM x distance past the runway end gives 575 ft (175 m) at 5 km, 1,115 ft (340 m) at 10 km, 2,195 ft (670 m) at 20 km.
- derived, typical twin-jet departure (assumptions are mine and unsourced: lift-off about 2 km after brake release; initial climb 2,500 ft/min at 155 kt ground speed = 12.7 / 80 = 16 % gradient; about 7 % while accelerating and cleaning up between roughly 1,500 and 3,000 ft; about 9 % at 250 kt):

  | Distance from brake release | Typical height | Plausible range |
  |---|---|---|
  | 5 km | 3 km x 0.16 = 480 m (1,600 ft) | 300-600 m |
  | 10 km | 480 + 5 km x 0.07 = 830 m (2,700 ft) | 600-1,100 m |
  | 20 km | 830 + 10 km x 0.09 = 1,730 m (5,700 ft) | 1,200-2,200 m |

- Speeds by phase (derived conversions): final approach 130-160 kt = 67-82 m/s; 250 kt = 129 m/s; cruise Mach 0.78-0.85 at about 295 m/s local sound speed = 230-251 m/s true airspeed. Ground speed differs by the wind (tens of m/s at cruise).
- derived: 430,000 / about 327 million (2018 US population) = 0.13 % of people live inside DNL 65. This is the "very loud, very close" set (roughly under the last 3-6 km of final and the first few km of departure), and it is a lower bound on "people who can hear individual jets clearly". The set of people under jets below 1-3 km is one to two orders of magnitude larger but unquantified.
- Footprint reasoning: each active runway end has an arrival strip about 19 km long in which jets are under 1 km, and about 57 km long in which they are under 3 km. A metropolitan area of radius 50-60 km around a hub is therefore largely within reach of sub-3 km jets on the arrival and departure sectors, but only narrow strips (a few km wide, see section 7) are overflown below 1 km.

### Gaps
- No source found for the fraction of US population or land area under jet traffic below 1, 2 or 3 km AGL. DNL contours are energy averages and do not map onto "height of the jets overhead". The archive itself (count of jet track points below a height per grid cell, joined to census population) is the only way I can see to get this number.
- No published table of real departure height versus distance was retrieved (AEDT/ANP profile data exist but were not accessible); the departure table above rests on my assumed climb rates.
- DNL 45/50/55 population counts exist in FAA/DOT work but I could not read them.

---

## 4. Audibility and what part of the spectrum survives with distance

### Takeaway
At cruise distance a jet is a 30-45 dB(A) low-frequency rumble whose usable content is below about 500 Hz (measured studies simply discard everything above 1 kHz); at 3 km the band up to roughly 1.5-2 kHz survives; only within about 1 km does anything in the 2-4 kHz band, where turbofan fan tones sit, arrive at useful strength.

### Cited Findings
- Measured en-route jet LAmax versus slant distance (all jet types pooled, ground-plane "inverted" microphone): cruise 36.9 dB(A) at 10 km (standard deviation 4.0 dB); climb 46.1 dB(A) at 5 km (sd 4.3); descent 40.0 dB(A) at 5 km (sd 5.4); individual types deviate by up to +/-10 dB(A). Read from the regression plots: climb about 60 dB(A) at 4 km and about 30 dB(A) at 14 km; descent about 65 dB(A) at 1 km and about 28 dB(A) at 10 km; cruise about 40 dB(A) at 8 km falling to about 29 dB(A) at 18 km. — [EASA BANOERAC executive summary](https://www.easa.europa.eu/sites/default/files/dfu/BANOERAC%20Executive%20summary.pdf)
- In the same study bird noise masked the aircraft, so a metric with "a cut-off for all noise above 1 kHz" was adopted and "for aircraft noise events this metric was fully equivalent with the standard metrics", i.e. essentially no en-route aircraft energy above 1 kHz reaches the ground. — [EASA BANOERAC executive summary](https://www.easa.europa.eu/sites/default/files/dfu/BANOERAC%20Executive%20summary.pdf)
- Natural-only background at the quietest rural site: LAeq 29 / 27 / 23 dB(A) and L95 23 / 22 / 19 dB(A) for day / evening / night; the modelled daytime L95 map for populated Europe runs mostly 30-50 dB(A). Wind with low elevation angles increased scatter. Current aircraft are quieter and cruise higher than in older studies. — [EASA BANOERAC executive summary](https://www.easa.europa.eu/sites/default/files/dfu/BANOERAC%20Executive%20summary.pdf)
- Terrain and woods between aircraft and listener cut levels by roughly 15-25 dB. — [HMMH/NPOA Report 91-4](https://www.npshistory.com/publications/sound/aircraft-sound-levels.pdf) (via search snippet; attribution to this exact PDF uncertain)
- ISO 9613-1:1993 gives pure-tone atmospheric absorption for 50 Hz-10 kHz, -20 to +50 C, 10-100 % relative humidity; confirmed current in 2026. — [ISO 9613-1](https://www.iso.org/standard/17426.html)
- FAA notes that most noise-prediction codes were validated only for low-altitude take-off and landing sources, which limits en-route prediction; work to add en-route noise to AEDT is ongoing. — [ROSA P dot/12253](https://rosap.ntl.bts.gov/view/dot/12253) (via search snippet)

### Inferences
- derived, atmospheric absorption computed by me from the ISO 9613-1 formulae (uniform sea-level air; one-way path loss in addition to spherical spreading):

  | Frequency | dB/km at 15 C, 70 % RH | Loss over 1 km | 3 km | 10 km | dB/km at 20 C, 50 % | dB/km at 0 C, 70 % |
  |---|---|---|---|---|---|---|
  | 100 Hz | 0.25 | 0.3 | 0.8 | 2.5 | 0.29 | 0.30 |
  | 250 Hz | 1.12 | 1.1 | 3.4 | 11 | 1.31 | 0.76 |
  | 500 Hz | 2.36 | 2.4 | 7.1 | 24 | 2.73 | 1.60 |
  | 1 kHz | 4.08 | 4.1 | 12 | 41 | 4.66 | 4.64 |
  | 2 kHz | 8.78 | 8.8 | 26 | 88 | 9.89 | 16.2 |
  | 3 kHz | 16.3 | 16 | 49 | 163 | 18.2 | 33.9 |
  | 4 kHz | 26.6 | 27 | 80 | 266 | 29.7 | 56.0 |
  | 8 kHz | 95.0 | 95 | 285 | 950 | 105 | 154 |

  The values agree with the tabulated ISO 9613-2 coefficients I remember for 15 C / 80 % (about 4.1 dB/km at 1 kHz, 8.3 at 2 kHz, 23.7 at 4 kHz), which is a sanity check, not a citation. For a path down from cruise altitude the air is colder and thinner, so the real profile differs; treat the 10 km column as order-of-magnitude.
- Spherical spreading relative to the 305 m (1,000 ft) reference used in noise data: 10.3 dB at 1 km, 19.9 dB at 3 km, 30.3 dB at 10 km (derived, 20 log10(r/304.8)).
- Usable band (taking "usable" as less than about 25 dB of excess absorption):
  - 1 km slant range: up to about 4 kHz (27 dB lost at 4 kHz, 9 dB at 2 kHz). Fan tones and their Doppler are available.
  - 3 km: up to about 1.5-2 kHz (26 dB lost at 2 kHz, 12 dB at 1 kHz). Fan tones in the 2-4 kHz region are gone on most days; low-order "buzz-saw" and combustion/jet broadband remain.
  - 10 km: below about 500 Hz (24 dB lost at 500 Hz, 41 dB at 1 kHz). Only broadband jet rumble; consistent with BANOERAC's above-1-kHz cut-off losing nothing.
- Audibility against ambient: a 37 dB(A) cruise pass stands 14-18 dB above a 19-23 dB(A) rural background but is at or below the 40-50 dB(A) daytime background of a suburb. The brief's "35-50 dB(A) at 10-12 km" is on the high side for the current fleet: BANOERAC's mean is about 37 dB(A) at 10 km with the +/-10 dB spread reaching 47 dB(A) for the loudest types. Its ground-plane microphone also reads up to about 6 dB higher than a free-field one, so a phone at head height would see less.
- For final approach (gear and flaps down, 300-1,000 m overhead) levels are well above the BANOERAC "descent" curve, which is for clean, idle-thrust en-route descent; the 65 dB(A) at 1 km on that curve is a floor for approach.

### Gaps
- I did not find sourced one-third-octave spectra of modern turbofans at the ground for approach, departure and cruise, nor fan blade-pass frequencies by engine type (assumed to be covered by the researcher handling jet source acoustics).
- The DTIC audibility study of cruise noise (ADA223687) and the NASA/FAA 1989-90 en-route noise symposium papers could not be fetched; they would give ground signatures at 35,000 ft, Mach 0.8.
- No US measurement set equivalent to BANOERAC was found.

---

## 5. Doppler and delay geometry for jets

### Takeaway
Doppler on a jet is large (ratios of 1.5 on approach, 2.2 at 250 kt, more than 5 at cruise), so if any narrow spectral feature survives, its shift is easy to measure; the problem is that the features that survive long paths are broadband, and at cruise the sound arrives 30+ s late from an aircraft that has since moved about 8 km. A cruise pass can tell you "a jet went over at about this time", not a usable Doppler curve.

### Cited Findings
- Full Doppler curve fits to phone recordings of 40 aircraft passes agreed with flight-tracking data to about 3 % in speed and about 12 % in height for steady passes; using only the asymptotic start/end frequencies consistently underestimated both "because the recorded frequencies did not reach their limiting values". — [Pathak, Rakestraw and Singh, arXiv:2611.12033 (Nov 2026)](https://arxiv.org/abs/2611.12033) (abstract only; aircraft types and tone frequencies not stated)
- Scatter in measured en-route levels rises with low elevation angles even in light wind; atmospheric conditions are "very important" for propagation but not the only cause of scatter. — [EASA BANOERAC executive summary](https://www.easa.europa.eu/sites/default/files/dfu/BANOERAC%20Executive%20summary.pdf)

### Inferences
- derived Doppler factors, f_received / f_source = 1 / (1 - M cos(theta)), M = speed / sound speed (340 m/s near the ground; 295 m/s at cruise altitude):

  | Case | Speed | M | Limit approaching | Limit receding | Approach/recede ratio | Ratio while elevation >= 30 deg | >= 45 deg |
  |---|---|---|---|---|---|---|---|
  | Approach, 140 kt | 72 m/s | 0.212 | x1.27 (+27 %) | x0.83 (-17 %) | 1.54 | 1.45 | 1.35 |
  | Approach, 150 kt | 77 m/s | 0.227 | x1.29 | x0.82 | 1.59 | 1.49 | 1.38 |
  | 250 kt | 129 m/s | 0.378 | x1.61 (+61 %) | x0.73 (-27 %) | 2.22 | 1.97 | 1.73 |
  | Cruise, M 0.81 | 240 m/s | 0.814 | x5.36 | x0.55 | 9.7 | 5.8 | 3.7 |

  The limiting values are reached only when the aircraft is far away and low on the horizon, which is exactly when it is inaudible; the elevation-limited columns are what a recording can actually contain (the arXiv:2611.12033 finding above is the same effect).
- derived propagation delay: 1 km takes 1000 / 340 = 2.9 s. Overhead from 11 km with a mean sound speed of about 318 m/s (340 at the surface, 295 at the tropopause) takes 11,000 / 318 = 34.6 s, during which a 240 m/s aircraft travels 8.3 km. On approach at 500 m overhead the delay is 1.5 s and the aircraft moves about 110 m.
- derived wind and temperature effects:
  - Sound is carried with the air: a 20 m/s mean wind over a 35 s path shifts the apparent source position by about 700 m; over a 1.5 s approach path a 10 m/s wind shifts it 15 m.
  - Sound speed changes about 0.6 m/s per degree C (0.18 %): a +/-10 C error on a 3 km path (8.8 s) is +/-0.16 s, or 12 m at 75 m/s. Negligible for low passes; several seconds and hundreds of metres for cruise.
  - ADS-B gives ground speed; Doppler depends on speed through the air relative to the listener's air mass. With a 10 m/s head- or tailwind on approach the mismatch is about 13 % of a 75 m/s speed unless wind is modelled.
- What is measurable from a cruise-altitude pass in consumer audio: the existence and rough time of the pass (level envelope peaking 30-40 s after the overhead point, lasting a minute or more) in a quiet place; perhaps the slow downward drift of the low-frequency spectral centroid. Not measurable: a Doppler curve of a tone (no tones survive, and the spectrum is below 500 Hz where phones and wind noise are worst, see section 6). Timing from such a pass is good to perhaps +/-5-10 s, i.e. +/-1-2.5 km along track, with the track itself displaced by wind advection. So cruise passes are weak corroboration at best.

### Gaps
- No published experiment was found that tracks the Doppler of a jet (as opposed to propeller) feature in consumer audio and compares it with ADS-B; arXiv:2611.12033 may include jets but the abstract does not say.
- No quantitative source for how long and how far out an approach-phase jet's fan tone stays trackable.

---

## 6. Recording chain: microphones, processing and codecs

### Takeaway
Evidence here is thin and mostly indirect. What can be supported: purpose-built recorders (AudioMoth) are flat enough across 100 Hz-17 kHz; older phones were unusable below about 200 Hz; wind-noise features are switchable high-pass filters aimed at the same low band where distant-jet energy lives; and perceptual codecs are explicitly allowed to replace noise-like bands with synthetic noise, which preserves a clear tone but destroys fine structure inside broadband noise. No measurement of weak-tone or spectral-fringe survival through Opus/AAC at social-media bitrates was found.

### Cited Findings
- AudioMoth (analogue MEMS microphone): "mostly flat on-axis response with a boost above 3 kHz", generally omnidirectional; measured 100 Hz-17 kHz. — [Sensors 2023, 23(11), 5254](https://mdpi.com/1424-8220/23/11/5254)
- iPhones: before iOS 6 a high-pass filter was applied to the built-in microphone, making it "of limited value for frequencies below about 200 Hz" for measurement. — [Acoustics Today, Summer 2017](https://acousticstoday.org/issues/2017AT/2017Summer/files/basic-html/page14.html). Older-model comparison: response rolls off by 15 dB or more at 20 Hz; built-in mic not recommended if content below 200 Hz matters. — [Faber Acoustical](https://www.faberacoustical.com/blog/?p=178) (old devices)
- Samsung Galaxy S8 built-in microphones were characterised over 0.5-2,000 Hz octave bands (method paper; roll-off figures not retrieved). — [Garces, Williams and Asmar, JASA 2019 (catalogue record)](https://katalog.lib.cas.cz/KNAV/EdsRecord/edsair,edsair.doi.dedup.....41508bfaa8bd9fe2f68443232f5cc5dd)
- Phone vendors ship a user-switchable "wind noise reduction" for video and audio recording without publishing the filter. — [Sony Xperia help guide](https://helpguide.sony.net/mobile/xperia-1m7/v1/en/contents/reduce_wind_noise_record.html). Patent descriptions: a high-pass path selectively activated when wind is detected; wind often already saturates the microphone. — [US 10,212,511](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10212511); [US 5,701,344](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5701344) (via search snippet; patent-to-quote mapping not individually checked). Practical guidance puts wind rumble removal in the 20-250 Hz range. — [RODE](https://rode.com/blog/all/ways-to-reduce-wind-noise-when-recording-outside)
- YouTube audio streams: Opus (itag 251) variable bitrate capped near 160 kbps, about 130 kbps in practice; AAC-LC (itag 140) 128 kbps; Opus itag 250 about 70 kbps. — [community itag table](https://gist.github.com/AgentOak/34d47c65b1d28829bb17c24c04a0096f); [Hydrogenaudio](https://hydrogenaudio.org/index.php/topic,117221.0.html)
- AAC Perceptual Noise Substitution rests on the premise that noise-like components "cannot be distinguished from each other if they have a similar spectro-temporal envelope"; encoders may apply a tonality check so PNS is disabled for tonal components. — [AudioLabs Erlangen AAC coding tutorial](https://www.audiolabs-erlangen.de/content/resources/aesCodingTutorial/pns.html)
- Low-bitrate transform codecs (AAC, USAC/xHE-AAC, Opus/CELT) quantise parts of the spectrum to zero ("spectral holes") and fill them with noise; filling noise next to a tonal component degrades it. — [noise-filling patent literature, e.g. US 9,524,724](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9524724) (via search snippet)
- ENF (mains-hum) forensics, the closest studied analogue of a weak narrow tone: "strong compression, e.g., Adaptive Multi-Rate, can limit ENF capturing"; MP3-versus-WAV ENF matching has been tested. — [Hajj-Ahmad et al., IEEE TIFS 2018 (NSF PAR copy)](https://par.nsf.gov/servlets/purl/10254057); [Huijbregtse and Geradts, AAFS 2009](https://www.aafs.org/sites/default/files/media/documents/AAFS-2009-B20.pdf) (results not visible in snippets)

### Inferences
- The distant-jet band (below 500 Hz at 10 km; below about 1.5 kHz at 3 km) coincides with the band where consumer chains are weakest: MEMS/phone low-frequency roll-off, wind-noise high-pass filters (tens to a few hundred Hz), and wind noise itself. A jet rumble is also exactly the kind of "steady broadband noise" that voice-oriented noise suppression is designed to remove; with suppression on (video calls, many doorbell/security cameras, voice memos in "voice" mode) a distant jet may be attenuated to nothing. Automatic gain control additionally pumps the level envelope, which corrupts the amplitude-versus-time shape one would use to time the closest approach.
- Close passes (under about 1 km) put fan-tone energy at 1-4 kHz, squarely in the best part of every microphone and codec; a tone standing 10 dB or more above the surrounding noise in its critical band should survive AAC or Opus at 96-160 kbps because encoders protect tonal peaks. A tone at or below the local noise level, visible only in a long spectrogram, has no such protection: the encoder may zero it and noise-fill the band.
- Fine spectral fringes inside broadband noise (for example the comb pattern from interference between direct and ground-reflected sound) are the feature most at risk: PNS and noise filling reproduce a band's envelope, not its fine structure. Expect them to survive in PCM/AudioMoth WAV and high-bitrate AAC from a phone's camera app, and to be unreliable after re-encoding by a social platform, especially at 64-70 kbps Opus.
- Platform re-encoding is usually the second lossy generation (phone AAC, then platform Opus/AAC), and action cameras and doorbells often record at lower bitrates and narrower bandwidth than phones.

### Gaps
- No measurements were found of: (a) survival of a weak 1-4 kHz tone under broadband noise through Opus/AAC/MP3 at 64-160 kbps; (b) survival of comb-filter fringes; (c) frequency response of current iPhone/Pixel/Galaxy, GoPro, or Ring/Nest microphones over 50 Hz-8 kHz in video mode; (d) the actual behaviour of phone video noise suppression and AGC on steady aircraft noise. The Android Compatibility Definition (section 5.4, audio recording) specifies capture flatness and when noise reduction must be off, but the fetch did not reach that section. These are cheap to measure in-house: play a synthetic weak tone plus noise and a comb-filtered noise through each codec and device.
- ENF-through-codec results (Archer 2012; Grigoras 2007 AES) exist but their numbers could not be retrieved.

---

## 7. Geometric information: corridors, dispersion and timing sequences

### Takeaway
Near an airport, jets repeat one line: several passes on the same approach or RNAV departure constrain the listener to a strip (really two mirror-image strips) parallel to the track, and their relative timing gives almost no along-track information because successive aircraft pass every point at nearly the same interval. Along-track position then rests on absolute clock accuracy (75-130 m per second of error) or on hearing a second track at a different heading.

### Cited Findings
- RNAV procedures let aircraft "fly designed tracks very precisely"; communities cite the resulting concentration on one track as the noise problem. — [DOT report, ROSA P dot/56961](https://rosap.ntl.bts.gov/view/dot/56961/dot_56961_DS1.pdf) (via search snippet)
- Conventional departures relied on controller vectors and show "larger dispersions along both straight and turning flight segments" than non-vectored RNAV departures in DFW radar tracks. — [MITRE, DFW RNAV departures](https://www.mitre.org/sites/default/files/pdf/07_0083.pdf) (via search snippet; no numeric widths retrieved)
- Gatwick: RNAV-1 SID replications reduced the departure swathe width "in the main around 40 %" versus the conventional SIDs, about 50 % in the early part of the departure; the RNAV-1 requirement itself is only +/-1 NM for 95 % of flight time. — [UK CAA Gatwick RNAV-1 SID post-implementation review](https://caa.co.uk/publication/download/15311) (via search snippet; UK, not FAA)
- Systematic dispersion schemes "do not always provide the same or as much track variability as natural (or random) dispersion" from radar vectors; FAA favours PBN for safety and efficiency; proposals at SAN (diverging departure headings, "ELSO") and DCA (arrivals joining from several directions instead of one waypoint) were attempts to reintroduce spread. — [Allerdice, "Dispersion in the Age of RNAV", UC Davis Aviation Noise and Emissions Symposium 2021](https://anesymposium.aqrc.ucdavis.edu/sites/g/files/dgvnsk3916/files/inline-files/Session1_Jim_Allerdice_Dispersion%20In%20the%20Age%20of%20RNAV.pdf)
- Standard noise-modelling practice when radar data are absent: lateral spread about the backbone track is Gaussian with standard deviation S; 98.8 % of movements lie within +/-2.5 S; usually represented by 7 sub-tracks carrying 28.2 % (centre), 22.2 %, 10.6 % and 3.1 % of movements at 0, +/-0.71 S, +/-1.43 S and +/-2.14 S. — [Directive (EU) 2015/996, Appendix C (ECAC Doc 29 method)](https://legislation.gov.uk/eudr/2015/996/annex/appendix/C/data.xht)
- ILS finals: radar-measured lateral deviations at Memphis supported independent parallel approaches at 3,400 ft (1,036 m) runway spacing but not at 3,000 ft (914 m) without changes; deviations were most sensitive to low visibility and certain autopilots. — [MIT Lincoln Laboratory, Memphis PRM ILS final approach study](https://www.ll.mit.edu/r-d/publications/memphis-precision-runway-monitor-program-instrument-landing-system-final-approach)
- AircraftWitness needed a 300 s time tolerance when using recorders' own clocks. — [arXiv:2611.08791](https://arxiv.org/abs/2611.08791)

### Inferences
- What one straight pass gives: time of closest approach (a line across the track, if the clock is right) and, if a Doppler or level curve can be fitted, slant range at closest approach. With altitude known from ADS-B, slant range gives lateral offset magnitude but not side. One corridor heard N times gives the same two mirror strips N times; averaging improves the lateral number but not the ambiguity or the along-track position.
- Lateral dispersion scale (my synthesis; measured sigma values were not retrieved): on an ILS or RNP final within about 15 km of the runway, tracks are within tens of metres of the centreline, so every arrival is geometrically the same line. RNAV departures and arrivals away from the runway concentrate into a swathe roughly half the width of the old vectored ones; before the final and after the first departure fix, vectoring, speed control and "direct-to" shortcuts still spread tracks by hundreds of metres to kilometres. A spread smaller than the lateral-offset error from audio (likely 10-20 % of slant range, per the 12 % height error in arXiv:2611.12033) adds no information.
- derived, why the timing sequence is weak along the track: let aircraft i pass along-track position x at time t_i(x). The interval between successive aircraft heard at x is D(x) = t_(i+1)(x) - t_i(x), and dD/dx = 1/v_(i+1) - 1/v_i. If both fly the same speed profile, D is the same everywhere on the track and carries no position information, whatever the clock offset. With a 10 % speed difference on final (70 versus 77 m/s): dD/dx = 1/77 - 1/70 = -1.3 ms per m = 1.3 s per km. Measuring an interval to +/-1 s therefore resolves about +/-0.8 km along track per aircraft pair; a dozen pairs with random speed differences might reach a few hundred metres. On speed-controlled finals (everyone assigned the same speed to a fix) the differences are smaller and the constraint is worse.
- derived, absolute-clock route: along-track error = speed x clock error. 1 s is 75 m on approach, 129 m at 250 kt, 240 m at cruise; a 300 s tolerance is 22.5 km at 75 m/s, i.e. no along-track constraint at all from one corridor.
- What breaks the degeneracy, in rough order of availability:
  1. A second track at a different heading: another runway direction, a crossing departure stream, traffic to a second airport (New York, Los Angeles basin, Bay Area, Chicago, Washington-Baltimore, Dallas-Fort Worth and South Florida all have overlapping flows), or an overflight. Two non-parallel tracks give a point (up to mirror choices) and, because the interval between passes on different tracks does depend on position, also calibrate the clock offset.
  2. A parallel but laterally offset track (parallel runway, downwind leg opposite to final): resolves the left/right ambiguity and tightens lateral position; does nothing along track.
  3. A turn in the track near the listener (base-to-final turn, RNAV departure turn): the pass is no longer a straight line, so its Doppler/level history depends on along-track position.
  4. Changing geometry along the corridor: on a 3-degree final the height changes 52 m per km, so the fitted slant range for a listener at fixed lateral offset maps to along-track position, but only at the accuracy of the range fit (10-20 % of 300-1,000 m is 30-200 m in height, i.e. 0.6-4 km along track, derived as height error / 0.0524).
- How often a listener hears crossing jet tracks: no data found. Reasoning from the footprint in section 3, listeners close enough to hear fan tones (under about 1 km slant range) are mostly under a single final or initial departure path and will hear one line. Listeners 15-50 km out hear several flows at 1-3 km height, where geometry is rich but tones are gone (section 4). The informative zone and the audible-detail zone overlap poorly; this is the central structural limit for jets.

### Gaps
- No measured cross-track standard deviations (in metres) for US RNAV SIDs/STARs or ILS finals were retrieved; the Memphis PRM, FAA LAX ILS and MITRE DFW reports contain them but were not readable. The ECAC Doc 29 default S-versus-distance formulae for departures were searched for and not confirmed.
- No statistic on how many distinct jet track headings a random urban or suburban location experiences within audible range; computable from the archive (count of distinct track bearings below a given slant range per grid cell).
- Whether per-aircraft speed differences on final are large enough in practice for the timing-sequence method is untested; the archive can answer this directly.

---

## 8. Timing accuracy needed and what clocks actually deliver

### Takeaway
To exploit a single jet corridor along its length, the recording's absolute time must be good to about 1-3 s (75-400 m); nothing I found shows that ordinary video or audio timestamps meet this, and container metadata is frequently wrong by seconds to hours for reasons unrelated to clock drift. The one benchmark that used recorders' own clocks budgeted 300 s.

### Cited Findings
- AircraftWitness' pre-registered test used "the recorders' own clocks" with a 300 s time tolerance; its GPS-timed network was treated as a separate, better-timed condition. — [arXiv:2611.08791](https://arxiv.org/abs/2611.08791)
- iPhone QuickTime `CreateDate` (UTC) versus `CreationDate` (local) are often confused; when `CreateDate` is wrong it is "always later ... never earlier" and can be off "by a tiny amount or a huge amount". — [ExifTool forum](https://exiftool.org/forum/index.php?msg=80803)
- Time-zone handling and file-copy tools produce apparent errors of hours (examples of 5.5 h and 12 h), and epoch mismatches (1904 versus 1970) have produced a 66-year error. — [Apple Support Communities](https://discussions.apple.com/thread/255761949); [DJI forum](https://forum.dji.com/thread-209359-1-1.html); [FFmpeg ticket 1471](https://ffmpeg.org/trac/ffmpeg/ticket/1471)
- On Samsung phones, voice-recording files and call logs carry device time and shift with any manual change to the system clock; "a common standard for evaluating timestamps in mobile forensic analysis has not yet been established". — [DFRWS APAC 2026](https://dfrws.org/?p=21466)

### Inferences
- derived requirement: along-track error = ground speed x time error. 75 m per second on approach; 129 m per second at 250 kt; 240 m per second at cruise. To match the roughly 100 m accuracy reported for propeller Doppler work, a jet-corridor solution needs absolute time to about 1 s.
- MP4/QuickTime header times are stored as whole seconds, and devices differ on whether the stamp marks the start or the end of the recording (the "always later" iPhone observation is consistent with stamps written at or after the end). Unless the convention is known per device, the uncertainty is the clip length.
- Networked phones are normally disciplined by network time to around a second, but doorbells, dash cams, action cameras and AudioMoths (set once, then free-running) can drift by seconds per week. Content downloaded from social platforms usually has no capture time at all, only upload time.
- Because a clock offset is common to every pass in one recording, it can be solved for rather than assumed, but only if the passes are on at least two non-parallel tracks (section 7). With a single corridor, clock offset and along-track position are the same unknown.
- Other timing terms are small by comparison for low passes: propagation delay known to about 0.2 s (section 5), trace interpolation under 1 s (section 1), closest-approach picking from a level or Doppler curve about 0.5-2 s for an approach pass. Absolute clock error dominates.

### Gaps
- No published measurement of the real-world accuracy of phone, action-camera or doorbell recording timestamps against UTC was found; the "about a second for networked phones" statement is my expectation, not a sourced figure.
- Start-versus-end timestamp convention by device and app is not documented in any source I found.

---

## 9. Conditions under which a jet pass is usable

### Takeaway
A jet pass is almost always in the flight data, is heard with usable spectral detail only within about 1 km (roughly the last 19 km of an approach or first 10 km of a departure), and is geometrically informative only when combined with a second, non-parallel track or a clock good to a couple of seconds. The three conditions are individually common and jointly uncommon.

### Cited Findings
- All figures in this section are restated from sections 1-8; sources are given there. Key anchors: mandate airspace and equipage counts — [FAA/ICAO IP/13](https://www.icao.int/sites/default/files/APAC/Meetings/2024/2024%20SURICG-9/4-Information%20Papers/IP13_USA-AI.6-ADS-B-Equipage-and-Quality-Performance.pdf); en-route levels and the 1 kHz cut-off — [EASA BANOERAC](https://www.easa.europa.eu/sites/default/files/dfu/BANOERAC%20Executive%20summary.pdf); track concentration — [UK CAA Gatwick review](https://caa.co.uk/publication/download/15311) and [Allerdice 2021](https://anesymposium.aqrc.ucdavis.edu/sites/g/files/dgvnsk3916/files/inline-files/Session1_Jim_Allerdice_Dispersion%20In%20the%20Age%20of%20RNAV.pdf); clock tolerance — [arXiv:2611.08791](https://arxiv.org/abs/2611.08791).

### Inferences
(a) The pass is present in the flight data when:
- the aircraft is a civil jet (airline, cargo, business): 1090ES ADS-B is required everywhere it normally flies, and LADD/PIA do not remove the track from adsb.lol;
- it is not a military aircraft operating without ADS-B Out (then MLAT-only or absent);
- it is within range of at least one volunteer 1090 MHz receiver at that height: near-certain around hub airports and above about 600 m anywhere populated, doubtful in the last few hundred metres at remote airports;
- trace spacing is not a limiting factor: in the project archive the median gap is 2.0 s below 3,000 ft and 12.3 s above 10,000 ft, with about 20 s as the ceiling.

(b) The pass is low enough to be heard with usable detail when:
- slant range is under about 1 km for fan-tone Doppler (content to about 4 kHz survives): on arrival this is within about 19 km of the threshold and close to the centreline; on departure within about 10-12 km of brake release;
- slant range is 1-3 km for coarse spectral shape only (content to about 1.5-2 kHz): arrivals out to about 57 km, departures out to 30 km or more;
- beyond about 5 km (and all cruise traffic, 30-45 dB(A), below 500 Hz) the pass yields only a time stamp of +/-5-10 s, and only where the background is under about 35 dB(A);
- the recording chain has not removed it: no voice-mode noise suppression, wind filter off or light wind, original file rather than a low-bitrate platform re-encode, and for distant passes a microphone that still responds below 200 Hz.

(c) The pass is geometrically informative when:
- at least two heard jets flew non-parallel tracks (different runway direction, crossing arrival and departure flows, second airport, or an overflight), which fixes a point and solves the clock offset; or
- the track turns near the listener; or
- the recording's absolute time is trustworthy to about 1-3 s, so that even a single corridor pins along-track position to 75-400 m; and
- for lateral position, a Doppler or level-curve fit gives slant range (lateral offset then follows from ADS-B altitude), with the left/right ambiguity removed by a second, laterally offset or non-parallel track.
- Not informative: several jets on the same final or the same RNAV departure with an untrusted clock. That case gives two mirror-image strips parallel to the track, with along-track resolution of kilometres from inter-arrival timing (about 1.3 s of interval change per km for a 10 % speed difference).

Net assessment against the propeller case: jets fix the dominant propeller failure (no matching archived flight) but replace it with two others, loss of trackable tones beyond about 1 km and repeated-line geometry near airports. The favourable niche is a listener under or near the approach/departure paths of a multi-runway or multi-airport area, recorded on a device with an honest clock and an unprocessed, lightly compressed audio track.

### Gaps
- The joint probability of (a), (b) and (c) for a random recording cannot be taken from the literature; it requires counting, in the archive, the locations and times where two or more non-parallel jet tracks pass within about 1 km slant range inside a typical clip length.
