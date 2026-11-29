# Turbofan / jet tonal signatures heard by a single ground microphone during a flyover

Research date: 2026-11-28. Evidence tags used below:
- **[full text]** = I read the paper/slides themselves.
- **[figure-read]** = number read off a published plot by eye; approximate (roughly +/-10 %, +/-2 dB).
- **[snippet]** = taken from a search-result summary or abstract only; the document itself was not opened or could not be parsed.
- **[computed]** = my own arithmetic from cited inputs (always placed under Inferences).

Short version for the report writer: jets DO emit trackable narrow-band lines, but not one universal, propeller-like line. The candidates, best first, are (1) the A320ceo FOPP wing-cavity double tone at about 560 and 610 Hz (fixed frequency, 15-20 dB above broadband, present 12-40 km from the runway on unmodified pre-2014 aircraft); (2) the A320-family nose-gear cavity tone at about 1.7 kHz (fixed frequency, more than 10 dB above broadband, gear-down final approach only); (3) the geared-turbofan fan BPF at 440-590 Hz on approach (A321neo/PW1100G, E195-E2/PW1900G), which is low enough to survive propagation but sits in strong broadband noise; (4) the buzz-saw comb on departure (shaft-rate spacing 40-90 Hz, forward arc only); (5) conventional fan BPF harmonics at 1-9 kHz, which are clearly visible as Doppler ridges at 35-100 m and still detectable at 0.6-1.1 km, but which are killed by atmospheric absorption beyond a few km. Cruise overflights: no evidence of any trackable jet tone.

---

## 1. Fan blade-passage frequency (BPF): blade counts, N1, resulting BPF per flight phase, and visibility on the ground

### Takeaway
BPF = blades x N1(rpm)/60. For conventional direct-drive narrow-body engines it lies at roughly 1.0-1.4 kHz on approach and 1.9-2.9 kHz at takeoff; for geared fans (PW1100G, PW1900G) it is only about 440-590 Hz on approach and about 1.0-1.1 kHz at maximum. Fan-tone ridges with a clean Doppler S-curve are plainly visible in single-microphone spectrograms at 35-100 m slant range and are still machine-detectable at 640-1110 m, but mostly as higher harmonics (2-9 kHz); the fundamental is often weak or buried in low-frequency broadband noise.

### Cited Findings

**Engine data (blade count B, 100 % or maximum LP/fan speed)**
- CFM56-7B (737NG): 100 % N1 = 5175 rpm; fan diameter 61 in (155 cm); blade count given as 24 in the -7 section ("reduced from 36 (CFM56-5) to 24") but as 22 in the same article's fan section [snippet of full page] — [Wikipedia, CFM International CFM56](https://en.wikipedia.org/wiki/CFM_International_CFM56). A 2026 TU Delft paper uses 22 blades and n_max = 5175 rpm for the B737NG in its Table 1 [full text] — [Besnea et al. 2026, CEAS Aeronaut. J.](https://doi.org/10.1007/s13272-026-00962-2). The two sources conflict on 22 vs 24; see Gaps.
- CFM56-5 family (A320ceo, A340): 36 fan blades; 100 % N1 = 5000 rpm (-5A/-5B), 4784 rpm (-5C). CFM56-2: 44 blades, 5176 rpm. CFM56-3: 5179 rpm — [Wikipedia, CFM56](https://en.wikipedia.org/wiki/CFM_International_CFM56). The CFM56-5A5 BPF is at engine order 36 in DLR's de-Dopplerised A319 flyover spectra [full text] — [Siller & Michel, AIAA 2002-2562](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- LEAP-1A (A320neo): max LP speed 3894 rpm, fan 78 in (198 cm), BPR 11:1. LEAP-1B (737 MAX): max LP 4586 rpm, fan 69.4 in (176 cm), BPR 9:1. Page shows an "18 blade fan" — [Wikipedia, CFM International LEAP](https://en.wikipedia.org/wiki/CFM_International_LEAP); 18 wide-chord blades for the LEAP-1A also stated by [AviationPros](https://www.aviationpros.com/engines-components/aircraft-engines/turbine-engines-parts/article/12328944/taking-the-leap-cfms-successor-to-the-fabulous-56) [snippet].
- PW1133G (A321neo): 20 fan blades, n_max (fan) = 3281 rpm. PW1900G (E195-E2): 18 fan blades, n_max = 3461 rpm [full text, Table 1, values taken by the authors from the type-certificate data sheets] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2). PW1100G fan diameter 81 in (206 cm), 20 blades; gear ratio 1:3.0625; PW1500G max fan speed 3461 rpm (LP rotor 10,600 rpm) — [Wikipedia, PW1000G](https://en.wikipedia.org/wiki/Pratt_%26_Whitney_PW1000G).
- IAE V2500 (A320ceo, MD-90): 22-blade fan (photo caption, V2500-A1); LP speed 5650 rpm; fan 63.5 in (1.613 m) — [Wikipedia, IAE V2500](https://en.wikipedia.org/wiki/IAE_V2500).
- GEnx (787, 747-8): 18 composite fan blades; nominal LP 2560 rpm (GEnx-1B70), 2835 rpm (-1B74/75); fan 111.1 in (282 cm) on the 787 — [Wikipedia, GEnx](https://en.wikipedia.org/wiki/General_Electric_GEnx).
- GE90: 22 composite fan blades [snippet] — [Wikipedia, GE90](https://en.wikipedia.com/wiki/GE90). GE9X: 16 fan blades, fan speed 2510 rpm (N1) [snippet] — [GE Aerospace](https://www.geaerospace.com/commercial/engines/ge9x).
- CF6-80E1A (A330-300): 38 fan blades [full text] — [Merino-Martinez, Snellen, Simons, ICA 2019](https://d-nb.info/1215150504/34).
- Honeywell TECH977 (HTF7000-class business-jet demonstrator): single-stage fan, 34.2 in diameter, 22 blades [snippet] — [NASA NTRS 20120010346](https://ntrs.nasa.gov/api/citations/20120010346/downloads/20120010346.pdf).

**Measured BPF and N1 in real flyovers**
- Final approach, Schiphol, 24 landing aircraft, 34-57.5 m overhead, 64-mic array 640 m before the threshold of runway 18C, 28 Sep 2021 [full text, Tables 1-2] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2):
  - B737NG / CFM56-7B (19 aircraft): BPF 993-1402 Hz, N1 52.3-73.8 % (N1 computed by the authors with 22 blades).
  - A321neo / PW1133G (1 aircraft): BPF 588 Hz (right engine) and 591 Hz (left), N1 53.8-54.0 %.
  - E195-E2 / PW1900G (4 aircraft): BPF 437-536 Hz, N1 42.1-51.6 %.
- A330-300 / CF6-80E1A, 433 recordings (221 approaches, 212 departures) from one unattended noise-monitoring terminal near Schiphol: median N1 about 70 % on approach with a spread of about 30 percentage points (box plot spans about 55-84 %), about 90 % on departure with a spread of about 10 points (about 85-97 %) [full text; range values figure-read] — [Merino-Martinez et al., ICA 2019](https://d-nb.info/1215150504/34).
- A320-214 / CFM56-5B takeoff recorded in an urban setting: tracked fan tone f1 at about 2.7-2.9 kHz and f2 at about 5.8-6.2 kHz over 45 s, corresponding to N1 about 4400-4800 rpm (about 88-97 %) [full text; values figure-read] — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf).
- A319 / CFM56-5A5 at 93 % corrected N1: shaft frequency 73.6-74.0 Hz, so BPF (engine order 36) = about 2650 Hz; flyovers at 203-206 m altitude and 89-93 m/s ground speed [full text, Table 1] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- A320-232 / V2500 at takeoff N1 = 90 %, 73 m/s: the fan BPF falls in the 2 kHz one-third-octave band and turbine tones in the 6.3 kHz band (also 8 kHz) [full text] — [Siller, Schumacher, Hage, AIAA 2021-2160](https://elib.dlr.de/143358/1/AIAA-2021-2160-Siller_et_al.pdf).

**Is the tone visible, at what distance, how far above broadband**
- Single-microphone spectrograms of landing A321neo, B737NG and E195-E2 at 34-57 m show "a multitude of tones and their harmonics" with S-shaped Doppler curves between about 1.5 and 9 kHz over a window of about +/-4 s around overhead; below about 1 kHz the picture is dominated by broadband noise [full text, Fig. 3] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- In that data the individual BPF harmonics stand roughly 5-15 dB above the neighbouring spectrum in 1-s averaged de-Dopplerised spectra (for example peaks near 85-90 dB against a floor near 72-80 dB for the B737NG between 5 and 8 kHz) [figure-read, Fig. 6] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- Fan tones remain detectable in routine monitoring-terminal audio at an average closest distance of 640 m (approaches) and 1110 m (departures): the BPF and "four additional harmonics are clearly detected" in the example; audio was limited to 3.5 kHz (8 kHz sampling), so only harmonics up to the fifth were available [full text] — [Merino-Martinez et al., ICA 2019](https://d-nb.info/1215150504/34).
- The rotor-stator interaction tone of the CFM56-5A is cut off at the BPF fundamental (by design it does not propagate at subsonic tip speed); the BPF peak that does appear in flight is attributed to inflow-distortion interaction, and the first harmonic (2 x BPF) is present [full text] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- A static test of a business-jet-class turbofan (TECH977) showed a significant tonal component at multiples of BPF at low fan power on a broadband floor [snippet] — [NASA NTRS 20120010346](https://ntrs.nasa.gov/api/citations/20120010346/downloads/20120010346.pdf).
- At takeoff power (N1 = 90 %) the A320/V2500 de-Dopplerised narrow-band far-field spectra show discrete spikes of roughly 5-10 dB above the broadband floor between about 0.6 and 4 kHz and a broad turbine-tone hump at 6-8 kHz, at emission angles 60, 90 and 120 degrees [figure-read, Fig. 4] — [Siller et al. 2021](https://elib.dlr.de/143358/1/AIAA-2021-2160-Siller_et_al.pdf).
- Fan-tone tracking "tends to fail for higher frequency tones", attributed to their lower level, atmospheric attenuation and urban propagation; in some recordings broadband or buzz-saw noise masks the fan tones entirely, "making their tracking impossible" [full text] — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf).
- Extra lines exist beside the BPF harmonics: on the B737NG and A321neo each BPF harmonic above about 4 kHz is accompanied by a secondary tone offset by about 2 x shaft frequency (77 % of 113 tone pairs on the 737NG; 83 % of 6 on the A321neo; about 80 % overall); none were seen on the E195-E2. Attributed tentatively to fan-booster interaction [full text] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- The two engines of one aircraft run at slightly different speeds on approach: delta-N1 of 0-3.6 % on the 737NG (BPF offset up to 69 Hz), 0.27 % on the A321neo, 0.3-3.1 % on the E195-E2, so each harmonic is a close pair of ridges [full text] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).

### Inferences
- [computed] BPF at 100 %/max fan speed: CFM56-7B 2070 Hz (24 blades) or 1898 Hz (22 blades); CFM56-5A/5B 3000 Hz; V2500 2072 Hz; LEAP-1A 1168 Hz; LEAP-1B 1376 Hz; PW1100G 1094 Hz; PW1900G/PW1500G 1038 Hz (18 blades x 3461 rpm); GEnx-1B70 768 Hz; GE9X 669 Hz.
- [computed] Scaling those to typical measured approach settings (45-70 % N1) gives about 0.9-1.45 kHz for CFM56-7B/V2500, 1.35-2.1 kHz for CFM56-5B, 0.5-0.8 kHz for LEAP-1A, 0.6-0.95 kHz for LEAP-1B, 0.45-0.6 kHz for the geared fans (matches the measured 437-591 Hz), and about 0.35-0.55 kHz for GEnx. At takeoff/climb (85-100 %) the same engines sit at about 1.75-2.07 kHz (CFM56-7B, V2500), 2.55-3.0 kHz (CFM56-5B), 1.0-1.17 kHz (LEAP-1A), 0.93-1.09 kHz (PW1100G), 0.65-0.77 kHz (GEnx).
- The fleet trend is favourable for this project: newer engines (LEAP, GTF, GEnx, GE9X) have fewer blades and slower fans, moving the BPF fundamental from 2-3 kHz down to 0.45-1.2 kHz, where atmospheric absorption is 3-6 dB/km instead of 10-25 dB/km. But the fundamental is the weakest line by design (cut-off) and competes with jet/airframe broadband noise that peaks below 1 kHz.
- All of the clean published jet spectrograms were taken within 100 m of the aircraft, where the whole pass lasts about 8 s. At the 300-1500 m slant ranges typical of a consumer recording under an approach path, only the lower harmonics (below roughly 3-4 kHz) can be expected, and they were machine-detected (not necessarily obvious by eye) at 640-1110 m.
- Because every harmonic is doubled (two engines) and often has +/-2 x shaft sidebands, a jet ridge is a cluster of lines tens of Hz apart, not a single clean line; a tracker tuned for one narrow propeller line may jump between them.

### Gaps
- CFM56-7B blade count conflict: Wikipedia states both 24 and 22; Besnea et al. use 22. My recollection of CFM literature is 24, but I did not verify it against the type-certificate data sheet. The measured BPFs (993-1402 Hz) are unaffected; only the N1 % derived from them changes (22 -> 24 blades lowers N1 by 8 %).
- Not verified in this session (no source opened): blade counts and N1 for the Trent family, PW4000, CF6-80C2, CF34-3/-8/-10, BR710/715/725, PW300/500/800, HTF7000 production engines, FJ44, Passport, JT8D-200 and other low-bypass engines. Unverified recall only, to be checked against EASA/FAA TCDS: Trent 700 26 blades / 3900 rpm; GE90-115B 2355 rpm; CF34-3 28 blades / about 7400 rpm. Small-fan regional/business engines turn much faster, so their BPF at high power is expected to be several kHz, but I have no measured value.
- No measured cruise or climb N1/BPF from acoustic data was found; cruise N1 values were not sourced.
- The example spectrogram in Merino-Martinez et al. (ICA 2019, Fig. 1) shows ridges at roughly 0.6, 1.3, 1.9, 2.5 and 3.1 kHz, which does not obviously equal 38 blades x 70 % N1; I could not resolve what fundamental those ridges represent, so I have not quoted a BPF for the A330.
- No paper gives a clean "tone-to-broadband ratio versus slant distance" curve for fan tones; the 5-15 dB figures above are read from plots at under 100 m.
- Ramseier & Pieren (J. Aircraft 61, 2024, pp. 58-72), the most rigorous validation of acoustic N1 tracking against cockpit data, was only available as an abstract; its accuracy figures and detection rates were not obtained.

---

## 2. Buzz-saw noise / multiple pure tones (MPT)

### Takeaway
At takeoff/climb power, when fan-tip relative Mach number exceeds 1, the inlet radiates a comb of tones at every multiple of the shaft frequency (N1/60, i.e. 40-90 Hz spacing), strongest below the BPF, i.e. across roughly 400-1500 Hz. This is the closest thing a jet has to a propeller harmonic comb, and it is measurable in ground flyover data, but it is confined to the forward arc (strongest at 45 degrees or less from the flight direction), varies from engine to engine and flight to flight, and is absent on approach.

### Cited Findings
- Definition: "buzz" is tones at multiples of the fan shaft frequency, generated by non-uniform shocks and expansion fans ahead of the rotor "whenever the relative rotor tip Mach number is larger than one"; "a problem of practically all modern aero-engines with high bypass ratios" [full text] — [Siller & Michel, AIAA 2002-2562](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Flight measurement: Airbus A319 / CFM56-5A5 (BPR 6.2), 9-10 Oct 2001, DLR + Lufthansa, 238-microphone ground array. Single-engine passes with one engine at 93 % corrected N1 and the other at flight idle: altitude 203-206 m, ground speed 88.9-93.2 m/s, shaft frequency 73.6-74.0 Hz. Peaks at integer multiples of shaft frequency "can easily be identified in the de-dopplerised narrow-band spectra" from engine order (EO) 1 to beyond EO 72 (about 74 Hz to above 5.3 kHz) [full text, Table 1 and Fig. 3] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Strongest buzz peaks were at EO 14, 15, 16 (about 1.03-1.18 kHz); a second strong group at EO 44-46 (about 3.2-3.4 kHz, above the BPF at EO 36 = 2.65 kHz). At 45 degrees emission angle the EO 14-16 peaks were higher than the BPF peak; they fall strongly between 45 and 70 degrees and more weakly to 90 degrees. EO 30 and 34 fall by 10 dB between 45 and 55 degrees. EO 6-8 (about 440-590 Hz) have a more uniform directivity [full text, Figs. 4-7] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Individual buzz peaks stand roughly 5-15 dB above the adjacent spectrum in the 45-50 degree spectra [figure-read, Figs. 3 and 8] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Directivity: "buzz-saw noise is mainly radiated in the forward arc"; intensity decreases from 45 degrees (the smallest angle that could be evaluated) to 80 degrees. BPF, by contrast, peaked at 85 degrees with a weaker local maximum at 50 degrees; 2 x BPF peaked at 90 degrees [full text] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Variability: the two nominally identical engines of the same aircraft had clearly different buzz spectra at 88 % N1 takeoff; repeat passes of the same engine were "fairly similar" but not identical; characteristics "depend on small variations in the fan" [full text] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Contribution: removing the buzz peaks would reduce engine noise by up to 5 dB(A), but only near the peak radiation angle of 45 degrees or less from the flight direction [full text] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- Liners: liner effectiveness depends on frequency and inlet flow speed, so some buzz components are attenuated more than others; liner splices (6 in the CFM56 casing liner, 2 in the inlet liner) and non-uniform inflow scatter each engine order into many duct modes, giving smooth rather than lobed directivity [full text] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- NASA flight data: for the 777-300ER / GE90-115B (QTD2 test, 2005), which "was only operated at supersonic tip relative Mach numbers", "combination tones dominated the spectrum at far-forward emission angles"; combination tones "are also well-attenuated by liners and will appear more prominently in hard-walled measurements" [full text] — [Clark, Nesbitt, Thomas, Guo, NASA Langley 2025](https://ntrs.nasa.gov/api/citations/20250005494/downloads/2025FanPaper_060325.pdf).
- Operational detection: Ramseier & Pieren (Empa) estimate N1 on departures from the buzz-saw fundamental found in the cepstral domain, and use BPF tracking otherwise; "the second submethod uses buzz-saw noise and is only applied to departures" [abstract only] — [J. Aircraft, DOI 10.2514/1.C037371](https://doi.org/10.2514/1.C037371), abstract via [CiteDrive](https://www.citedrive.com/en/discovery/estimation-of-the-fan-rotational-speed-using-flyover-audio-recordings/). A later paper notes that in some urban flyover recordings buzz-saw noise dominates the spectrum and masks the fan tones [full text] — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf).
- The highest buzz-saw levels occur at engine orders below the first BPF [snippet] — [Univ. Southampton thesis, Active control of low frequency buzz-saw tones](https://eprints.soton.ac.uk/465454/1/956691.pdf). Buzz-saw is strongest near tip relative Mach 1.2, and there can be 20-30 tones to attenuate [snippet, patent text] — [US 8,234,869](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8234869), [US 9,957,840](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9957840).
- A business-jet-class engine (TECH977, 22 blades) also showed MPT noise at high power settings in static tests [snippet] — [NASA NTRS 20120010346](https://ntrs.nasa.gov/api/citations/20120010346/downloads/20120010346.pdf).

### Inferences
- [computed] Comb spacing (shaft frequency) at 85-100 % fan speed: CFM56-5/-7 about 71-86 Hz; V2500 80-94 Hz; LEAP-1A 55-65 Hz; LEAP-1B 65-76 Hz; PW1100G 46-55 Hz; GEnx-1B 36-43 Hz; GE9X about 36-42 Hz. These spacings are in the same range as propeller blade-pass fundamentals, so yes, it is a propeller-like comb, with its energy at harmonics 6-20 (about 0.4-1.5 kHz) rather than 1-5.
- [computed] Fan tip speeds at maximum from cited diameters and speeds: CFM56-7B about 420 m/s, LEAP-1A about 404 m/s, GEnx-1B about 378 m/s, PW1100G about 354 m/s; all are above the speed of sound at takeoff, so all can buzz; at 55 % (approach) all are below about 235 m/s, so no buzz-saw on approach. The geared fan is closest to the threshold and is likely to buzz least; I found no measurement confirming that.
- For Doppler tracking, buzz-saw has two awkward properties: (a) it is beamed forward, so a ground observer hears it mainly while the aircraft approaches (the high-frequency half of the S-curve) and loses it near and after overhead, where the Doppler inflection that fixes closest approach occurs; (b) it exists only at high power, where the thrust-reduction (cutback) step changes N1 mid-recording.
- A cepstral (harmonic-spacing) tracker is the natural detector for this comb and was the approach chosen by Empa; it would transfer directly from the project's propeller pipeline.

### Gaps
- No quantitative level of buzz-saw tones versus broadband at realistic community distances (1-5 km ahead of a departing aircraft) was found. The only flight spectra are at about 200 m.
- No measured comparison of buzz-saw strength for modern engines (LEAP, GTF, GEnx, Trent XWB) with current zero-splice inlet liners. An older NASA result that inlet liners "effectively suppressed" MPTs on a TF-34 came from a search summary only and could not be tied to a specific report ([candidate NTRS reports](https://ntrs.nasa.gov/api/citations/19770025214/downloads/19770025214.pdf)).
- Ramseier & Pieren's success rate for buzz-saw detection and the microphone distances used were not obtained (paywalled).

---

## 3. Turbine, compressor, core/combustion tones and haystacking: which survive to the ground

### Takeaway
Turbine tones exist (6-8 kHz at takeoff on an A320/V2500) and radiate aft, but they are too high in frequency to travel far and are spectrally broadened ("haystacked") by the exhaust shear layer, so they are not useful beyond a few hundred metres. The one core-related tone of practical interest is the PW1500G/PW1900G low-power combustor "howl" on approach, which is transient rather than steady.

### Cited Findings
- Turbine tones on the A320-232/V2500 at takeoff (N1 90 %) sit in the 6.3 kHz and 8 kHz one-third-octave bands; they were deliberately excluded when integrating overall levels (160 Hz-4 kHz). In the narrow-band spectra the 6-8 kHz feature is strongest at the 90 and 120 degree emission angles [full text; angle trend figure-read] — [Siller et al., AIAA 2021-2160](https://elib.dlr.de/143358/1/AIAA-2021-2160-Siller_et_al.pdf).
- Haystacking: fan and turbine tones lose power from the tone into a broadband skirt around the tone frequency when they cross the turbulent jet shear layer; turbine tones "exhibit little or no haystacking when measured inside the engine but are sometimes so strongly haystacked in the far-field that the original tone is hard to identify"; broadening grows with flow speed, source frequency and shear-layer thickness [snippet] — [Univ. Southampton, Tone Haystacking, AIAA 2009](https://eprints.soton.ac.uk/71516/1/Tone_Haystacking_AIAA_2009.pdf); [McAlpine & Tester, AIAA J.](https://eprints.soton.ac.uk/436365/1/McAlpineTester_AIAAjp_2018_final_version.pdf); [Tester & Sijtsma, TU Delft record](https://repository.tudelft.nl/record/uuid:ccdd116a-77c2-44a8-ad5d-c8cfbd111f4a).
- NASA's flyover processing of 787/GEnx and 777/GE90 data explicitly has to remove "broad 'hay-stack' tones" in addition to narrow tones to isolate broadband noise, confirming that haystacked tones appear in real flyover spectra [full text] — [Clark et al., NASA 2025](https://ntrs.nasa.gov/api/citations/20250005494/downloads/2025FanPaper_060325.pdf).
- Aft-radiated fan noise is reflected by the wing and contributes significantly even at forward emission angles down to 45-50 degrees [full text] — [Clark et al., NASA 2025](https://ntrs.nasa.gov/api/citations/20250005494/downloads/2025FanPaper_060325.pdf).
- Secondary tones at n x BPF +/- 2 x shaft frequency above 4 kHz on the B737NG and A321neo are attributed to fan-booster (low-pressure compressor) interaction [full text] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- PW1500G (A220): observers report a "strange howling noise" on landing approach; Pratt & Whitney attributed it to a "low power transient combustor tone" at low or idle power on approach — [Wikipedia, PW1000G](https://en.wikipedia.org/wiki/Pratt_%26_Whitney_PW1000G). Zurich residents described a howl lasting a few seconds, occurring during throttle movements at low power [snippet] — [Bloomberg, 5 Nov 2018](https://www.bloomberg.com/news/articles/2018-11-05/self-styled-airbus-whisperjet-is-too-loud-for-zurich-residents).
- The E195-E2 (PW1900G) approach spectrogram shows one very strong ridge sweeping from about 5.5-6 kHz down to about 4.2 kHz, far stronger than its neighbours [figure-read, Figs. 3c, 5, 12] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).

### Inferences
- Shear-layer haystacking applies to tones that exit through the exhaust (turbine, aft fan); inlet-radiated fan tones and airframe cavity tones do not cross the jet shear layer, so they stay narrow. This is one reason the airframe cavity tones (section 4) are better tracking targets than anything from the core.
- [computed] At 6-8 kHz the absorption is 46-78 dB/km (20 C, 70 % RH), so turbine tones are gone beyond roughly 300-500 m.
- The strong 4-6 kHz ridge on the E195-E2 is not identified in the paper; it may be a high BPF harmonic or a turbine/compressor tone. It is an observation, not an explained source.

### Gaps
- No measured frequency for the PW1500G/PW1900G combustor howl was found. The only figure, "roughly 400-800 Hz", comes from a forum post quoting a news site and is unverified ([Straight Dope thread](https://boards.straightdope.com/t/whale-songs-in-the-skies-the-a220-engine-sound/1032485)).
- No quantitative haystack bandwidths or tone-loss figures were obtained (papers surfaced only as snippets).
- No ground-measured compressor tones or core (combustion) tones were found for any other engine. NASA has a 2025 paper on "Far Field Combustion Noise from Full-Scale Flight Tests" (cited as ref. 3 in Clark et al.) that I did not open.

---

## 4. Airframe tones on approach (A320 FOPP whistle, nose-gear tone, others)

### Takeaway
The A320-family FOPP cavity whistle is a fixed-frequency double tone at about 560 and 610 Hz, 15-20 dB above broadband, emitted at 180-240 kt with gear up, i.e. 12-40 km from the runway at 2000-6000+ ft; it is the single most propeller-like jet signature, but only on aircraft built before May 2014 that have not been retrofitted. Separately, every A320-family aircraft (ceo and neo) emits a nose-landing-gear cavity tone at about 1700 Hz (constant frequency, more than 10 dB above broadband) once the gear is down. Both are resonator tones whose frequency does not scale with airspeed; only their level does.

### Cited Findings

**FOPP (fuel over-pressure protector) wing-cavity tones**
- "Two tonal noise components are generated by the Fuel Over Pressure Protector (FOPP) cavities ('whistling noise')"; "perceived on ground at 12 to 40 km from runway on initial approach"; "noticeable in low high-lift configuration with landing gear up, between 180 and 240 knots" [full text, slide 2] — [Airbus, A320 family FOPP Air Flow Deflector presentation](https://www.advocnar.fr/wp-content/uploads/2016/05/SA-FOPP-Air-Flow-Deflectors.pdf).
- Typical trajectory in the affected zone: clean at about 250 kt at 50 km; 3000 ft, about 200 kt, Conf 1 from 25 to 18 km; 2000 ft, about 185 kt, Conf 2 at 12 km, then the 3 degree glide slope [full text, slide 3] — [Airbus FOPP presentation](https://www.advocnar.fr/wp-content/uploads/2016/05/SA-FOPP-Air-Flow-Deflectors.pdf).
- Far-field flight-test power spectral density (averaged over 40-140 degree emission angles, TAS 240 kt): two peaks at about 560 Hz (about 71 dB/Hz) and about 610 Hz (about 67 dB/Hz) over a broadband floor of about 50 dB/Hz, i.e. about 17-21 dB above broadband; with deflectors the peaks vanish completely. "Similar results are obtained at 220, 200 and 180 knots" [figure-read, slide 5] — [Airbus FOPP presentation](https://www.advocnar.fr/wp-content/uploads/2016/05/SA-FOPP-Air-Flow-Deflectors.pdf).
- Ground measurement of an A320 at Mach 0.3 on approach: "the Doppler effect shifts the two peaks from around 800 Hz (red) to 400 Hz (green) during the flyover event"; the measured peaks are about 15-20 dB above the surrounding spectrum (approaching: about 28 and 23 dB/Hz against about 8-10; receding: about 33 dB/Hz against about 15) [full text; levels figure-read, Fig. 2] — [Pieren, Bertsch, Lauper, Schaeffer, ICA 2019](http://pub.dega-akustik.de/ICA2019/data/articles/000098.pdf).
- Mechanism and stability: "cavity tones are generated by a Helmholtz resonator excited by a grazing airflow, featuring a random excitation pattern and a certain spectral bandwidth"; the authors synthesise them as noise through peak filters with about 2 Hz bandwidth at about 550 and 620 Hz (source frame). "The sound power of this double tone shows a strong speed dependency ... an airspeed increase from 80 to 100 m/s leads to a 10 dB increase in sound power" [full text; synthesis frequencies figure-read] — [Pieren et al., ICA 2019](http://pub.dega-akustik.de/ICA2019/data/articles/000098.pdf).
- Source: circular fuel-tank pressure-equalisation openings on the wing underside, "as if blowing air across a glass bottle" [snippet] — [Business Traveller (DE) on Lufthansa/DLR measurements](https://www.businesstraveller.com/news/lufthansa-macht-laermschutz/). Forum-quoted frequencies for the two opening sizes are 530 Hz and 580 Hz [unverified forum] — [PPRuNe thread](https://www.pprune.org/tech-log/614222-a320-vortex-generator-retrofit.html).
- Benefit of the deflector on the maximum A-weighted level under the track (noise simulated on real Toulouse flight-test trajectories, A320-231): up to 11 dB between about 15 and 23 km from the runway on a level-segment approach, and up to 9 dB between about 20 and 35 km on a 2 degree continuous descent [full text, slides 6-7] — [Airbus FOPP presentation](https://www.advocnar.fr/wp-content/uploads/2016/05/SA-FOPP-Air-Flow-Deflectors.pdf). Model-based: the affected one-third-octave bands differ by 5-8 dB at Mach 0.35, raising the A-weighted level by 2.1-3.2 dB [snippet] — [Zellmann, Jaeger, Schlatter, Euronoise 2018](https://www.euronoise2018.eu/docs/papers/38_Euronoise2018.pdf). Airport summary: up to 9 dB [snippet] — [Toronto Pearson](https://airportnoise.torontopearson.com/?p=3095).
- Roll-out: line-fit on all A320-family aircraft from May 2014; retrofit service bulletin available early 2014; about 10 man-hours per aircraft plus partial de-fuelling; valid for wing-tip-fence and sharklet aircraft and for the neo [full text, slides 8-9] — [Airbus FOPP presentation](https://www.advocnar.fr/wp-content/uploads/2016/05/SA-FOPP-Air-Flow-Deflectors.pdf); Airbus public statement, July 2014 — [World Airline News](https://worldairlinenews.com/2014/07/11/airbus-introduces-air-flow-deflectors-on-the-a320-family/). DLR developed the vortex generator about 17 years before 2018 and it is standard on new A320s — [DLR news, 18 Sep 2018](https://www.dlr.de/de/aktuelles/nachrichten/2018/3/20180918_technologien-laermminderung-fliegen).
- Retrofit uptake (all [snippet] unless noted): Lufthansa retrofitted 157 existing aircraft (over 200 including new deliveries) — [Business Traveller](https://www.businesstraveller.com/news/lufthansa-macht-laermschutz/), [Lufthansa Group](https://lufthansagroup.com/en/focus-areas/aircraft-related-hardware/vortex-generator.html); easyJet completed a fleet-wide retrofit (headline only) — [Aviation Week](https://ngstage.aviationweek.com/air-transport/airlines-lessors/easyjet-completes-fleetwide-fuel-noise-reducing-technology-retrofit); JetBlue announced in 2018 it would retrofit 130 A320s and 8 A321s during heavy checks through 2021 — [PPRuNe thread quoting the press release](https://www.pprune.org/tech-log/614222-a320-vortex-generator-retrofit.html); United completed its first retrofit in mid-August 2017 and planned 2-3 aircraft per month; Delta (2017) would fit new aircraft but gave no plan for its existing fleet — [LAWA noise briefing](https://www.lawa.org/media/10678); Jetstar concluded in 2024 there was no business case for retrofitting its A320s — [Australian Aviation, Jan 2024](https://australianaviation.com.au/2024/01/jetstar-focuses-on-new-planes-not-retrofits-to-curb-brisbane-noise/).

**Nose-landing-gear (NLG) cavity tone, A320 family**
- "The NLG system is a dominant tonal noise source for all aircraft subtypes measured (A319, A320, A320neo, A321, and A321neo) around 1700 Hz"; the tone "can protrude more than 10 dB from the surrounding broadband noise"; 38 flyovers at 38-99 m altitude (mean 62 m), V = 53-78 m/s (Mach 0.16-0.23), Schiphol [full text] — [Merino-Martinez, Besnea, von den Hoff, Snellen, AIAA 2024-3398](https://doi.org/10.2514/6.2024-3398) ([TU Delft copy](https://repository.tudelft.nl/file/File_4fc5feb7-5bb0-426b-a3be-787db70787c0?preview=1)).
- Frequency stability: "even though the aircraft velocities V vary from approximately 60 to 78 m/s, the tonal peak frequency remains relatively constant around 1710 Hz" (scatter 1670-1740 Hz at 10 Hz resolution); level correlates with speed (Pearson 0.65), acoustic power scaling as V^12.6; peak level 52-54 dB in the examples after scaling to 1000 m altitude [full text, Fig. 9] — [Merino-Martinez et al. 2024](https://doi.org/10.2514/6.2024-3398).
- It "follows the typical Doppler-shift curve" in every example spectrogram; 4 of 38 flyovers (two A319, one A320neo, one A321) showed no clear NLG tone at the overhead time; the tone is most prominent at emission angles of about 53 and 127 degrees [full text] — [Merino-Martinez et al. 2024](https://doi.org/10.2514/6.2024-3398).
- Independent confirmation on an A321neo: NLG tone observed sweeping between about 2000 and 1500 Hz, de-Dopplerised to 1730 Hz, attributed to a cavity with half-wavelength about 10 cm (for example the width of a towing fitting). No prominent NLG tone on the B737NG or E195-E2 [full text] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- Gear doors start opening about 10 km from touchdown (about 500 m altitude), so the gear tone affects that whole final segment [full text] — [Merino-Martinez et al. 2024](https://doi.org/10.2514/6.2024-3398).
- Landing-gear Aeolian (vortex-shedding) tones are typically around 100 Hz and negligible in level compared with cavity tones [full text] — [Merino-Martinez et al. 2024](https://doi.org/10.2514/6.2024-3398).

**Other**
- In DLR's A319 flyovers a non-engine tone appears at engine order about 18.5 (about 1.36 kHz at 73.6 Hz shaft frequency), first visible at 70 degrees and standing alone at 90 degrees; "this tone results from an aerodynamic noise source" [full text] — [Siller & Michel 2002](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- A small extra source near the tail of the A321neo at 1.6 kHz "could perhaps be attributed to a cavity present in the auxiliary power unit (APU) exhaust outlet or an air conditioning outflow valve" [full text] — [Merino-Martinez et al. 2024](https://doi.org/10.2514/6.2024-3398).
- Parasitic tonal sources (pin-hole cavities, anti-ice vents, fuel over-pressure ports) "can be perceived in cruise configuration and can even dominate the noise signature during landing" [full text] — [Merino-Martinez et al. 2024](https://doi.org/10.2514/6.2024-3398).

### Inferences
- [computed] FOPP Doppler range: for a 560/610 Hz source at 180-240 kt (93-123 m/s, Mach 0.27-0.36) the received tones sweep from about 770-950 Hz (approaching, low elevation) to about 410-480 Hz (receding), consistent with the published 800 -> 400 Hz example. The two lines stay a fixed ratio apart (610/560 = 1.09), which is a distinctive fingerprint and a built-in check on a tracker.
- The FOPP tone meets the method's constant-source-frequency assumption better than any engine tone: it is a resonator (fixed by geometry, about 2 Hz wide, same frequency from 180 to 240 kt) and independent of thrust. Its amplitude, not its frequency, changes when the aircraft decelerates.
- [computed] Geometry is also favourable: at 2000-6000 ft (0.6-1.8 km) slant ranges are 0.6-3 km, and absorption at 400-900 Hz is only about 2-5 dB/km. Airbus's "perceived on ground" statement and the 9-11 dB(A) effect on the whole-aircraft maximum level confirm the tone dominates at these ranges.
- The usable population is shrinking: only A319/A320/A321ceo built before May 2014 and not retrofitted. In the US, JetBlue (complete by about 2021 per plan) and United (retrofitting since 2017) should now be mostly silent; the status of American, Delta (existing fleet), Spirit, Frontier and Allegiant ceo aircraft is unknown, so the tone may still be common on those fleets. This should be checked empirically (a recording 15-40 km out on an arrival route will show the 560/610 Hz pair immediately).
- The NLG 1.7 kHz tone is present on the whole A320 family including neo and is not being retrofitted away, but it exists only gear-down (last 10 km, altitude under about 500 m), and at 1.7 kHz absorption is about 8 dB/km, so it should be trackable from roughly 1-2 km at most. Its level falls very fast with speed (V^12.6: about -5.8 dB for a 10 % speed reduction).
- "Cavity tones scale with flow speed" is true for shear-layer (Rossiter) modes of open shallow cavities, but both A320 tones documented here behave as locked resonances with constant frequency over the operating speed range. That is good news for a constant-frequency Doppler fit.

### Gaps
- No figure for the share of the world or US A320-family fleet still without FOPP deflectors as of 2024-2026 was found. A Heathrow noise-forum paper of March 2023 on exactly this topic exists but returned HTTP 403 ([Heathrow NACF, 29 Mar 2023](https://www.heathrow.com/content/dam/heathrow/web/common/documents/company/local-community/noise/nacf/meeting-notes/2023/NAP_Update_NACF_20230329.pdf)).
- No retrofit status found for American, Spirit, Frontier, Allegiant, or Delta's pre-2014 aircraft.
- No documented tonal airframe sources were found for the Boeing 737 (beyond the absence of an NLG tone), 757/767/777/787, A220, A330/A350, CRJ or E-Jet E1 airframes. The widely discussed 737 and 787 sounds were not researched to a citable source.
- Flap side-edge and slat-track cavity tones: nothing quantitative found.
- Exact FOPP source frequencies are read from plots (Airbus: about 560/610 Hz; Empa synthesis: about 550/620 Hz; forum: 530/580 Hz). The Zellmann Euronoise 2018 paper, which would settle this, could not be opened (certificate error).

---

## 5. Frequency stability of N1 (and so BPF) during a 20-60 s flyover

### Takeaway
On approach N1 is not constant: it differs by up to about 30 percentage points between flights, is actively modulated by the pilot/autothrust and turbulence within a single pass, and differs by up to 3.6 % between the two engines. Departure N1 is steadier flight-to-flight (about 10 points spread) but an example takeoff still shows several percent drift within 45 s. Researchers treat N1 as constant only over a few seconds of short final or during a buzz-saw phase.

### Cited Findings
- "Larger variabilities are found in N1 % during approach, with differences of about 30 %, whereas during departure these differences are roughly 10 %, which indicates that pilots need to adjust the throttle to keep the aircraft on the desired flight path during approach, but for departures the throttle is more fixed" (A330-300, 433 flyovers) [full text] — [Merino-Martinez et al., ICA 2019](https://d-nb.info/1215150504/34).
- "Changes in the engine fan settings performed by the pilot during the recording time or due to the turbulence in the atmosphere can also cause 'bumps' in the curves representing the engine fan tones"; their tracker has to allow a user-set increase or decrease of the Doppler-shifted tone with time [full text] — [Merino-Martinez et al., ICA 2019](https://d-nb.info/1215150504/34).
- For an 8-10 s window on short final in low, steady wind, the TU Delft authors "assume that engine setting variations within the analysed interval are limited" and fit a single emitted frequency; the resulting RMSE between traced and modelled tone is 1.8-17.7 Hz per engine (6.3-15.9 Hz for most), on BPFs of 437-1402 Hz [full text, Table 2] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- Engine-to-engine difference on the same aircraft during approach: 0-3.6 % N1 (B737NG), up to 69 Hz in BPF, "probably applied to correct for the wind direction" [full text] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- Departure example (A320-214, 45 s): tracked N1 goes from about 88 % up to about 95 % and back to about 90 % (about 4400 -> 4750 -> 4500 rpm), i.e. the 2.7-2.9 kHz tone moves by about 200 Hz at the source [figure-read, Figs. 2-3] — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf).
- That tracking method "is likely not suited for scenarios where the engine speed may change rapidly (e.g. aircraft landing)" [full text] — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf).
- Ramseier & Pieren assume "during phases with BSN [buzz-saw noise], the rotational speed of the engine is constant" [snippet from a search summary of the paper; full text not read] — [Ramseier & Pieren, DOI 10.2514/1.C037371](https://doi.org/10.2514/1.C037371).
- Anecdotal pilot/passenger-forum report: on some types (Embraer 195, Boeing 717) final-approach power "moves between what sounds like 35-60 % N1 ... with a frequency of about 0.1 Hz" [unverified forum] — [PPRuNe](https://www.pprune.org/passengers-slf-self-loading-freight/499639-automatics-response.html).
- The PW1500G approach howl occurs "during throttle movements at low power" [snippet] — [Bloomberg](https://www.bloomberg.com/news/articles/2018-11-05/self-styled-airbus-whisperjet-is-too-loud-for-zurich-residents).

### Inferences
- [computed] The Doppler swing of an approach flyover at 70 m/s is about +/-20 % of the source frequency (factor 1.5 between approaching and receding asymptotes). A 5-point N1 change (for example 60 % -> 65 %) moves the source frequency by 8 %, i.e. a throttle bump is a large fraction of the Doppler signal and will bias a constant-frequency fit of speed, closest-approach time and distance. Engine-speed changes are slow (seconds), so they are not separable from Doppler by bandwidth alone.
- Mitigations suggested by the literature: fit several harmonics jointly; use short windows around the Doppler inflection; allow a low-order drift term in source frequency; or prefer sources whose frequency is independent of thrust (FOPP and NLG cavity tones).
- Departure before thrust cutback and steady climb after it should each be near-constant N1 segments, but a recording that spans the cutback will contain a step. Cruise N1 is presumably very stable under autothrottle in smooth air, but no data were found.

### Gaps
- No flight-data-recorder statistics for N1 standard deviation over 20-60 s on final approach were found (searches returned only forum and simulator discussions). This is the single most useful missing number; it is probably inside Ramseier & Pieren (2024) and in airline FOQA literature.
- Nothing found on N1 behaviour through noise-abatement cutback as seen acoustically, nor on cruise N1 stability.

---

## 6. Atmospheric absorption (ISO 9613-1 / ANSI S1.26) and what it implies for range

### Takeaway
Pure-tone absorption at 20 C, 70 % RH, 1 atm is about 1.1 dB/km at 250 Hz, 2.8 at 500 Hz, 5.0 at 1 kHz, 9.0 at 2 kHz and 23 at 4 kHz, on top of spherical spreading. A 2-4 kHz fan tone is workable at 1 km, marginal to gone at 3 km, and impossible from cruise altitude; only tones below about 1 kHz can travel 3-10 km.

### Cited Findings
- ISO 9613-1:1993 specifies an analytical method for the pure-tone attenuation coefficient as a function of frequency (50 Hz-10 kHz), temperature (-20 to +50 C), relative humidity (10-100 %) and pressure (101.325 kPa); it was last reviewed and confirmed in 2026 [snippet] — [ISO 9613-1](https://www.iso.org/standard/17426.html).
- Independent published values for cross-checking: long-term Swedish (Uppsala) climate means of 1.92 dB/km at 500 Hz, 4.26 at 1 kHz, 11.89 at 2 kHz, 37.54 at 4 kHz [snippet] — [Larsson, Institute of Acoustics proceedings](https://www.ioa.org.uk/system/files/proceedings/c_larsson_swedish_climate_for_absorption_of_sound_by_the_atmosphere.pdf). At 20 C and 20 % RH: 2.60 dB/km at 500 Hz and 74.1 dB/km at 4 kHz [snippet] — [Wikibooks, Engineering Acoustics](https://en.wikibooks.org/wiki/Engineering_Acoustics/Outdoor_Sound_Propagation).
- NASA uses ANSI S1.26-1995 to back-propagate flyover spectra to 1 ft lossless, and notes "noise floor issues due to atmospheric absorption" at the higher frequencies even for a dedicated flight test [full text] — [Clark et al., NASA 2025](https://ntrs.nasa.gov/api/citations/20250005494/downloads/2025FanPaper_060325.pdf).
- En-route (cruise) noise at the ground "is characterized by relatively low noise levels, a lack of high-frequency spectral content, and long durations" [snippet] — NASA en-route annoyance study, among [NTRS 19920011237](https://ntrs.nasa.gov/api/citations/19920011237/downloads/19920011237.pdf) and related reports returned by search.

### Inferences
- [computed, by me, from the ISO 9613-1 equations at 101.325 kPa; my 20 C/70 % row reproduces the ISO 9613-2 Table 2 values I know (1.1, 2.8, 5.0, 9.0, 22.9 dB/km), and my 10 C/70 % row matches the Uppsala means above] Absorption coefficient in dB/km:

| T, RH | 125 Hz | 250 Hz | 500 Hz | 1 kHz | 2 kHz | 3 kHz | 4 kHz | 6 kHz | 8 kHz |
|---|---|---|---|---|---|---|---|---|---|
| 20 C, 70 % | 0.33 | 1.12 | 2.79 | 4.98 | 9.04 | 14.96 | 23.09 | 46.0 | 77.6 |
| 20 C, 50 % | 0.44 | 1.31 | 2.73 | 4.66 | 9.89 | 18.19 | 29.67 | 61.8 | 105.3 |
| 20 C, 30 % | 0.61 | 1.42 | 2.51 | 5.01 | 14.12 | 28.89 | 48.89 | 102.2 | 168.4 |
| 15 C, 70 % | 0.38 | 1.12 | 2.36 | 4.08 | 8.78 | 16.26 | 26.61 | 55.6 | 95.0 |
| 15 C, 50 % | 0.47 | 1.21 | 2.23 | 4.16 | 10.83 | 21.67 | 36.54 | 77.2 | 130.2 |
| 10 C, 70 % | 0.41 | 1.04 | 1.92 | 3.66 | 9.70 | 19.55 | 33.06 | 70.1 | 118.4 |
| 0 C, 70 % | 0.39 | 0.76 | 1.60 | 4.64 | 16.21 | 33.93 | 55.96 | 105.7 | 154.5 |
| 30 C, 70 % | 0.25 | 0.95 | 3.12 | 7.41 | 12.77 | 17.49 | 23.18 | 38.7 | 60.0 |
| 30 C, 30 % | 0.54 | 1.67 | 3.66 | 6.15 | 11.88 | 20.74 | 32.96 | 67.3 | 114.0 |
| 35 C, 20 % | 0.67 | 1.99 | 4.11 | 6.82 | 13.73 | 24.62 | 39.65 | 81.6 | 138.2 |

- [computed] Excess loss from absorption alone at 20 C / 70 % (add spherical spreading: 0 dB at 1 km reference, +9.5 dB at 3 km, +20 dB at 10 km):

| Tone | 1 km | 3 km | 10 km |
|---|---|---|---|
| 250 Hz | 1 dB | 3 dB | 11 dB |
| 500 Hz | 3 dB | 8 dB | 28 dB |
| 1 kHz | 5 dB | 15 dB | 50 dB |
| 2 kHz | 9 dB | 27 dB | 90 dB |
| 4 kHz | 23 dB | 69 dB | 231 dB |

- Tones and broadband noise at the same frequency are absorbed equally, so the tone-to-broadband ratio at the source is preserved; what kills detection is that the whole band sinks below the ambient/self-noise floor of the recorder. A consumer device in a residential ambient of 35-45 dBA has perhaps 20-40 dB of headroom on a jet at 1 km in the 1-4 kHz band; after 27 dB (2 kHz at 3 km) plus 9.5 dB spreading that headroom is gone.
- Practical range by source: 4-9 kHz harmonics and turbine tones: under about 0.5 km. 2-3 kHz BPF (CFM56-5B/-7B, V2500 at takeoff): about 1-2 km. 1-1.4 kHz BPF (737NG approach; LEAP/GTF takeoff) and the 1.7 kHz NLG tone: about 2-3 km. 440-600 Hz geared-fan BPF, FOPP 560/610 Hz and buzz-saw orders below 1 kHz: several km, limited by spreading and ambient noise rather than absorption.
- Cruise (10-12 km altitude): anything above about 500 Hz is absorbed beyond recovery; the 10 km sea-level figures above overstate nothing important because the cold, dry upper troposphere generally absorbs mid frequencies at least as strongly per km. Only sub-300 Hz content survives, and a turbofan has no known steady narrow-band source there (shaft-order buzz-saw at 40-90 Hz multiples is forward-beamed and requires supersonic tips; whether it is detectable from cruise is unknown).

### Gaps
- The ISO 9613-1 / ISO 9613-2 tables themselves were not retrieved (paywalled); the table above is my own evaluation of the standard's formulae, cross-checked against two independent published data points only.
- No layered-atmosphere calculation for a real cruise-altitude path was done or found.
- No measured narrow-band spectrum of a jet overflight at cruise altitude was found.

---

## 7. Published measured flyover narrow-band spectra/spectrograms showing Doppler-shifted jet tonal ridges

### Takeaway
There is a solid recent literature (TU Delft, DLR, Empa, NASA) that shows, tracks and exploits Doppler-shifted tonal ridges from jets, and three groups already run essentially this project's signal chain (ADS-B trajectory + spectrogram ridge + Doppler model) in reverse to estimate N1. All of it is within about 1.1 km of the aircraft and close to airports.

### Cited Findings
- TU Delft / Schiphol, 2021 campaign, 24 landings at 34-57 m: single-microphone spectrograms (0-9 kHz, +/-4 s) of A321neo, B737NG, E195-E2 with multiple S-curve ridges; ADS-B (OpenSky, 1 Hz) used for the Doppler model f_obs = f0/(1 - M cos(theta)); a visible ridge is traced, f0 found by RMSE minimisation, spectrogram de-Dopplerised. Per-engine and nose-gear spectrograms reconstructed by beamforming (Figs. 3, 5, 7, 11, 12) [full text] — [Besnea, Dedoussi, Sijtsma, Snellen 2026](https://doi.org/10.1007/s13272-026-00962-2).
- TU Delft / Schiphol, 38 A320-family landings at 38-99 m: spectrograms (0-10 kHz, 0.1 s x 10 Hz) each showing the about 1.7 kHz NLG ridge following "the typical Doppler-shift curve", plus engine ridges; neo aircraft show more energy above 3 kHz (Fig. 4) [full text] — [Merino-Martinez et al., AIAA 2024-3398](https://doi.org/10.2514/6.2024-3398).
- TU Delft / Schiphol noise-monitoring terminal (single unattended microphone, audio stored at 8 kHz sampling): A330-300 spectrograms (0-3.5 kHz, about 28 s) with a fitted Doppler curve and five tracked tone ridges; trajectories from ATC radar every 4 s; average closest distance 640 m (approach) and 1110 m (departure); about 70 m/s; 433 recordings processed automatically [full text] — [Merino-Martinez, Snellen, Simons, ICA 2019](https://d-nb.info/1215150504/34); journal version (not opened): Merino-Martinez et al., J. Aircraft 56(1), 2019, 284-294, summarised at [TU Delft portal](https://research.tudelft.nl/en/publications/improving-aircraft-noise-predictions-consideringfan-rotational-sp), which also covers the Boeing 777-200.
- Empa: de-Dopplerised spectrogram, multi-harmonic fan-tone tracking by dynamic programming (global optimum), plus cepstral buzz-saw fundamental for departures; validated against concurrent cockpit N1 [abstract only] — [Ramseier & Pieren, J. Aircraft 61, 58-72](https://doi.org/10.2514/1.C037371).
- Univ. Campania / RWTH: open-source-data pipeline (ADS-B trajectory, EASA TCDS engine data, GPS-synchronised audio, de-Dopplerisation, 2-D convolution ridge enhancement); de-Dopplerised spectrogram of an A320-214 takeoff with two flat ridges at about 2.8 and 6 kHz over 45 s (Fig. 2). Notes that de-Dopplerisation ignores reflected/diffracted urban paths, which mis-shifts tones [full text] — [Fatela, Masullo, Vorlaender, Maffei, DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf).
- DLR: A319/CFM56-5A5 at about 200 m, de-Dopplerised narrow-band spectra versus emission angle 45-90 degrees with the frequency axis in engine orders, showing the buzz-saw comb and BPF (Figs. 3, 8-10). The authors state that before this, "no studies with de-dopplerised narrow-band spectra of buzz-saw noise in flight are known" [full text] — [Siller & Michel, AIAA 2002-2562](https://elib.dlr.de/761/1/AIAA-2002-2562_Siller-Michel.pdf).
- DLR: A320-232/V2500 ATRA, 238-microphone array, takeoff configuration at N1 90 %, de-Dopplerised narrow-band spectra at 60, 90, 120 degrees with fan and turbine tones (Fig. 4) [full text] — [Siller, Schumacher, Hage, AIAA 2021-2160](https://elib.dlr.de/143358/1/AIAA-2021-2160-Siller_et_al.pdf).
- Empa / DLR: narrow-band spectra of the A320 wing-cavity double tone measured approaching (about 800 Hz) and receding (about 400 Hz) at Mach 0.3 (Fig. 2) [full text] — [Pieren et al., ICA 2019](http://pub.dega-akustik.de/ICA2019/data/articles/000098.pdf).
- NASA: 787-10/GEnx-1B (ecoDemonstrator 2020, Glasgow MT, 840-microphone phased array + 42 ground microphones) and 777-300ER/GE90-115B (QTD2, 2005); "tone-accurate narrowband spectra" de-Dopplerised with recorded Mach number; fan tones treated in a companion paper (Nesbitt et al., "Flight Effects on Turbofan Fan Tones", AIAA 2024-3222, not opened) [full text for the broadband paper] — [Clark et al., NASA 2025](https://ntrs.nasa.gov/api/citations/20250005494/downloads/2025FanPaper_060325.pdf).
- Seismology cross-over: a University of Alaska Fairbanks study used 303 seismic sensors (Feb-Mar 2019) and Flightradar24 tracks; aircraft appear as Doppler-shifted frequency combs in spectrograms; after removing the Doppler effect the base-frequency combs were grouped by engine type "including piston aircraft, turboprops and jets" [snippet, press release] — [UAF news](https://www.uaf.edu/news/uaf-study-seismic-data-can-identify-aircraft-by-type.php).

### Inferences
- The N1-estimation literature is the mirror image of this project: they know the trajectory and solve for source frequency; the project knows neither precisely and solves for geometry. Their reported difficulties (multiple close lines, throttle bumps, buzz-saw masking, urban reflections, higher harmonics fading with distance) are a ready-made list of failure modes to expect.
- The UAF seismic result, if it holds up on reading the paper, is the only evidence found that jets leave a classifiable Doppler comb on low-frequency ground sensors away from airports; it deserves a direct read because seismometers respond below a few hundred Hz, which would imply low-frequency jet line content (shaft orders?) that the aeroacoustic literature above does not document.

### Gaps
- NLR and ONERA flyover narrow-band publications were not located in this session.
- The Nesbitt et al. fan-tone paper (AIAA 2024-3222), Ramseier & Pieren full text, the Merino-Martinez J. Aircraft 2019 paper (HTTP 403) and the UAF/Seppi et al. seismic paper were not read in full.
- No published jet spectrogram recorded with consumer hardware (phone, camera, AudioMoth) was found.
- No published jet narrow-band spectrogram at slant ranges above about 1.1 km was found.

---

## 8. Military fast jets and older turbojets / low-bypass engines

### Takeaway
Evidence found points to broadband only: full-scale tactical-jet exhaust noise is dominated by turbulent mixing noise and broadband shock-associated noise, and the screech tones seen in laboratory jets do not appear significantly at full scale. No trackable narrow-band flyover line was found for military aircraft; this section rests on abstracts only.

### Cited Findings
- Screech (a feedback-driven tone) is strong in laboratory jets but "does not factor significantly in actual high-performance jet engine exhausts" and "has not been consistently observed in full-scale tactical aircraft engines" [snippet] — BYU/AFRL publications, for example [BYU physics publication 3141](https://physics.byu.edu/docs/publication/3141) and [publication 8785](https://physics.byu.edu/docs/publication/8785).
- Broadband shock-associated noise is the main shock-related component, prominent to the front and side, and significant at military and afterburner power (F/A-18E tied down; F404 in the T-7A); spectra match broadband similarity spectra; flyover data show azimuthal directivity and shocks persisting in the forward direction [snippet] — [BYU publications](https://physics.byu.edu/docs/publication/12155), [BYU thesis 1529](https://physics.byu.edu/docs/thesis/1529).
- For a contemporary low-bypass civil-derived case, the V2500 at takeoff still shows fan and turbine tones (section 1), and the 1970s-era high-bypass CFM56-2 (KC-135R) uses a 44-blade fan — [Wikipedia, CFM56](https://en.wikipedia.org/wiki/CFM_International_CFM56).

### Inferences
- Fast jets are poor targets for tone tracking: jet-mixing and shock noise are intrinsically broadband, and low-bypass fans are buried in it. Their Doppler signature would have to be extracted from broadband spectral shape, not a ridge.
- Military transports and tankers with civil high-bypass engines (C-17/F117 = PW2000, KC-135R/CFM56-2, KC-46/PW4062, P-8/CFM56-7B) should behave like the corresponding airliners.

### Gaps
- No narrow-band flyover spectra for any military jet were opened; all statements are from search summaries of BYU/AFRL abstracts.
- Nothing found on older civil low-bypass engines still flying in the US (JT8D-200 on MD-80s, Tay, Spey) or pure turbojets; no data on whether their multi-stage fans or compressor tones (historically the "whine" of early turbofans on approach) are trackable.

---

## 9. Small / business jets and very light jets

### Takeaway
Very little measured flyover data exist. A static test of a business-jet-class turbofan shows the same two signatures as airliner engines (BPF harmonics at low power, multiple pure tones at high power), so tones exist at the source, but no ground flyover spectrogram of a business jet was found.

### Cited Findings
- Honeywell TECH977 (two-spool, business-jet category, 34.2 in fan, 22 blades), 32-microphone inlet array, static: "significant tonal component at multiples of the blade passage frequency (BPF) at low fan power settings" on a broadband floor; "recordings made at high power settings also contained multiple-pure-tone (MPT) noise due to fan blade tips" [snippet] — [NASA NTRS 20120010346](https://ntrs.nasa.gov/api/citations/20120010346/downloads/20120010346.pdf).
- The Embraer E195-E2 regional jet (PW1900G) is the smallest type with published approach spectrograms: BPF 437-536 Hz at 42-52 % N1, clear harmonic ridges to 9 kHz at about 55 m, no secondary shaft-offset tones, no nose-gear tone [full text] — [Besnea et al. 2026](https://doi.org/10.1007/s13272-026-00962-2).
- Similar N1-noise correlations to the A330 result were reported for landing Boeing 737 and Fokker 70 (Rolls-Royce Tay, a low-bypass regional-jet engine), implying fan tones were trackable on the Fokker 70 as well [full text, citing Snellen et al., J. Aircraft 54(6), 2017] — [Merino-Martinez et al., ICA 2019](https://d-nb.info/1215150504/34).

### Inferences
- Small fans spin faster with similar blade counts, so the BPF at approach power is probably 2-5 kHz and at takeoff higher still; that is the worst band for propagation (10-50 dB/km), so business-jet fan tones are likely audible only within a few hundred metres. This is reasoning from scaling, not a measurement.
- Small engines at high power can buzz like large ones (TECH977), with a wider shaft-order spacing (probably 150-300 Hz given small-fan speeds); unverified.

### Gaps
- No blade counts or N1 limits were verified for CF34, PW300/500/800, HTF7000 production variants, FJ44, FJ33, PW600, Passport, BR700 or Silvercrest.
- No flyover narrow-band measurements for Citation, Learjet, Gulfstream, Falcon, Challenger, Phenom, HondaJet or any very light jet were found.
- No information on airframe cavity tones for business jets.
