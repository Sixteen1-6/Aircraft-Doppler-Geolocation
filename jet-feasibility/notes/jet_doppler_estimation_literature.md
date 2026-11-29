# Jet aircraft flight-parameter estimation from Doppler-shifted tones in ground recordings: literature and prior practice

Research date: 2026-11-28. Read-status tags used on every source:
**[FULL]** = full text read in this session; **[PARTIAL]** = part of full text read (pages stated); **[ABSTRACT]** = abstract/landing page only; **[SNIPPET]** = only a search-engine snippet or a third-party index line was seen; **[NEWS]** = press release / secondary coverage only. Accuracy figures are quoted only where the source states them; otherwise "not stated".

Three citation corrections to the brief, found while searching:
- "Determination of aircraft engine speed based on acoustic measurements" is **Schlüter & Becker, INTER-NOISE 2016** (Empa sonAIR project), not a TU Delft paper. The TU Delft titles are "Improving aircraft noise predictions considering fan rotational speed" (J. Aircraft) and "Calculation of the fan rotational speed based on flyover recordings..." (ICA 2019). — [DAGA 2024 reference list](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf); [Ingenta record](https://ince.publisher.ingentaconnect.com/content/ince/incecp/2016/00000253/00000004/art00057?format=bib)
- "Drozdov et al. 2020, Moscow Univ. Phys. Bull. 75:459" is indexed as **Bogomolov, Drozdov, Suleymanov & Dragan**, "A Method to Determine Aircraft Speed from Ground Acoustic Measurements", 75:459-464, DOI 10.3103/S0027134920050082. — [Springer](https://link.springer.com/article/10.3103/S0027134920050082)
- The JASA 2016 "three-element planar acoustic array" paper could not be located under that title in any index searched; the PubMed ID that surfaced for it (27106332) is actually Tong et al. 2016 (see Q4). — [Europe PMC record](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:27106332&resultType=core&format=json)

---

## Q1. Has the narrow-band instantaneous-frequency Doppler fit been applied to turbofan aircraft (N1 recovery by de-Dopplerization; speed/altitude from fan tones at noise-monitoring stations)?

### Takeaway
Yes for the tone-tracking half, no for the inverse problem: at least five groups (TU Delft, Empa, Univ. Campania/RWTH, plus Rolls-Royce-era de-Dopplerization) routinely track Doppler-shifted fan blade-passing-frequency (BPF) tones of airliners in single-microphone recordings at 0.4-1.5 km, but every one of them takes the trajectory from radar/ADS-B and solves for the emitted frequency (N1), not for speed/height/CPA time. I found no paper that inverts a turbofan fan-tone Doppler curve for kinematics and scores it against truth.

### Cited Findings

**TU Delft: Merino-Martinez, Heblij, Bergmans, Snellen & Simons, "Improving Aircraft Noise Predictions Considering Fan Rotational Speed", Journal of Aircraft (online 2018), DOI 10.2514/1.C034849. [PARTIAL: accepted-manuscript pp. 4-21 of 29 read; intro, final results and conclusions not read]**
- Dataset: 1,121 audio files from three NOMOS noise-monitoring terminals around Amsterdam Schiphol in 2016; Airbus A330-300 (623 flyovers) and Boeing 777-200 (498); 565 approaches and 556 departures. — [TU Delft repository PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Recording conditions: mean minimum aircraft-to-microphone distance 790 m; per-terminal box plots span roughly 400 m (approach) to 1,500 m (departure). Flyover altitudes were below the cutback points (1,500 ft departures, 1,000 ft arrivals). Mean true airspeed at closest approach about 68 m/s. — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Stored audio was resampled to 8 kHz, so only content below 3,500 Hz was available; "few higher harmonics were found in the spectrograms in practice". — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Method: trajectory comes from ATC radar (positions every 4 s, linearly interpolated). The expected Doppler ratio f'/f = 1/(1 - M cos θ) is computed from the trajectory, then a least-squares curve fit searches the spectrogram (2048-sample Hann blocks, 50% overlap) for narrow-band peaks that follow that predicted curve inside an engine- and phase-specific search band. Harmonics at integer multiples confirm the pick. Output is the Doppler-corrected BPF at closest approach, converted with BPF = B·n/60 to N1%. — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- In their worked A330 approach example the Doppler ratio runs from about 1.22 to about 0.84 over 28 s, and the BPF plus the next four harmonics are detected. Harmonics above the fifth are "rarely found", attributed to the 3.5 kHz limit and atmospheric absorption. — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Tone is not constant: "Changes in the engine fan settings performed by the pilot during the recording time or turbulence in the atmosphere can also cause 'bumps'" in the otherwise monotonically decreasing curve; the search explicitly tolerates small user-set increases. — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- N1 spread at the same location: more than 20 percentage points on approach, about 10 on departure (pilots/autothrust adjust thrust on the glide path). — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Departure caveat: buzz-saw tones (harmonics of shaft rotation frequency, far below BPF) appear when fan tips go supersonic; "additional care needs to be taken ... to only consider fan tones and not buzz-saw tones". — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Fan tonal sound is "specially noticeable in the forward direction" (θ < 90°), i.e. before closest approach. — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Engine constants tabulated (blades B, max fan rpm): CF6-80E1 38 / 3320; PW4168A 34 / 3600; Trent 772 26 / 3900; GE90-94B 22 / 2262; Trent 892 24 / 3300. — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Validation of N1 against onboard/FDR values: not stated in the pages read (the paper validates indirectly, via correlation with measured noise level; ρ² about 0.29-0.45). — [same PDF](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Earlier TU Delft array work on landing Boeing 737 and Fokker 70 aircraft used minimum distances of only about 70 m. — [same PDF, citing Snellen et al. 2017, DOI 10.2514/1.C033950](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)

**Merino-Martinez, Snellen & Simons, "Calculation of the fan rotational speed based on flyover recordings for improving aircraft noise prediction models", Proc. 23rd ICA, Aachen, 2019, pp. 1600-1607, DOI 10.18154/RWTH-CONV-239171. [ABSTRACT]**
- More than 400 A330-300 flyovers; BPF found by searching its tonal peak and harmonics "accounting for the Doppler effect"; N1 explains up to 43% of noise-level variability. N1 accuracy: not stated. — [TU Delft research portal](https://research.tudelft.nl/en/publications/calculation-of-the-fan-rotational-speed-based-on-flyover-recordin)

**Schlüter & Becker, "Determination of Aircraft Engine Speed Based on Acoustic Measurements", INTER-NOISE 2016 Proceedings 253(4):4366-4373. [SNIPPET: bibliographic record only, paywalled]**
- Empa sonAIR project; N1 determined from external microphone measurements "at far and close range of an airport". Method details and accuracy: not seen. — [Ingenta record](https://ince.publisher.ingentaconnect.com/content/ince/incecp/2016/00000253/00000004/art00057?format=bib)

**Ramseier & Pieren (Empa), "Estimation of the Fan Rotational Speed Using Flyover Audio Recordings", Journal of Aircraft 61:58-72, DOI 10.2514/1.C037371. [ABSTRACT]**
- Two sub-methods combined: (1) track multiple fan-tone harmonics over time in a de-Dopplerized spectrogram using dynamic programming for the global optimum; (2) for departures, estimate the buzz-saw fundamental in the cepstral domain. Both "validated separately" against flight-deck recordings. Numerical N1 error: not stated in the abstract. — [CiteDrive abstract](https://www.citedrive.com/en/discovery/estimation-of-the-fan-rotational-speed-using-flyover-audio-recordings/); volume/pages from [DAGA 2024 reference list](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)

**Fatela, Masullo, Vorländer & Maffei, "Aircraft Engine Speed Estimation from Flyover Audio Recordings: an Open Access Solution?", DAGA 2024 Hannover, pp. 519-521. [FULL]**
- Pipeline: ground recording GPS-synchronised with an ADS-B (OpenSky) trajectory; de-Dopplerize in the time domain by shifting samples by the propagation time τ = d/c (or ray-traced τ) and resampling; STFT; 2-D convolution to favour long narrow-band ridges; BPF tracking; N1 = 60·BPF/B. — [DAGA paper](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- Worked example, Airbus A320-214 takeoff (twin CFM56-5B): de-Dopplerized f1 tone sits near 2.6-2.9 kHz and f2 near 5.6-6.2 kHz, giving N1 about 4,400-4,800 rpm (values read from their Figs. 2-3). — [DAGA paper](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- Failure modes stated: "tone tracking tends to fail for higher frequency tones" (weaker source level, atmospheric attenuation, urban propagation); broadband or buzz-saw noise sometimes dominates and makes fan-tone tracking "impossible"; method "likely not suited for scenarios where the engine speed may change rapidly (e.g. aircraft landing)"; de-Dopplerization ignores reflected/diffracted paths. — [DAGA paper](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- Validation: none, because true engine speed data are not openly available. — [DAGA paper](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)

**Besnea, Dedoussi, Sijtsma & Snellen, "Retrieving spectral information of individual noise sources from aircraft flyover array measurements", CEAS Aeronautical Journal (2026), DOI 10.1007/s13272-026-00962-2. [ABSTRACT]**
- Phased-array separation of left engine, right engine and nose landing gear; per-engine N1% for 24 aircraft. For A321neo and B737NG about 80% of aircraft showed extra engine tones at twice the shaft frequency alongside the BPF harmonics; N1% differences between the two engines are visible; a nose-landing-gear tone can also be present; whole-aircraft spectra "can lead to inaccurate estimations". — [TU Delft repository record](https://repository.tudelft.nl/record/uuid:fe149311-ec4f-44b9-a6dd-34ac7c9ce3be)
- A search-engine summary of the full text says the de-Dopplerization starts from a Doppler factor computed from ADS-B geometry and then traces the observed tone. [SNIPPET, not verified in the abstract] — [Springer landing page](https://link.springer.com/article/10.1007/s13272-026-00962-2)

**Howell, Bradley, McCormick & Brown, "De-Dopplerization and acoustic imaging of aircraft flyover noise measurements", J. Sound Vib. 105:151-167 (1986), DOI 10.1016/0022-460X(86)90227-0. [SNIPPET]**
- Classic single-microphone de-Dopplerization; the paper "includes details of aircraft tracking", i.e. trajectory is an input. — [ADS record](https://ui.adsabs.harvard.edu/abs/1986JSV...105..151H/abstract)

**Pathak, Rakestraw & Singh, arXiv:2611.12033 (9 Nov 2026). [FULL, pp. 1-12]** — the only acoustic paper found that fits kinematics and scores them against ADS-B on a set that includes jets.
- The 40 phone-recorded passages were "small propeller aircraft, but turboprops, business jets, a regional airliner, and a helicopter were also recorded"; slant distances 0.3-5.7 km; harmonics used lie between about 100 and 1,200 Hz. — [arXiv PDF](https://arxiv.org/pdf/2611.12033)
- Results are not broken out by propulsion type in the main text; the six illustrated passages are identified only by registration (ADS-B speeds 188-475 km/h). Which tone was tracked on the jets is not stated. — [arXiv PDF](https://arxiv.org/pdf/2611.12033)

### Inferences
- The fan-tone literature shows the forward problem works on real airliners at slant ranges up to about 1.5 km: given the track, a predicted Doppler curve lines up with a visible BPF ridge often enough to process hundreds of flyovers. That is direct evidence a trackable narrow-band ridge exists for turbofans on approach and departure near airports. It is not evidence about cruise-altitude overflights.
- Nobody in this literature needed the inverse (kinematics from the tone) because radar/ADS-B was always available, so its absence is a gap in motivation, not a demonstrated impossibility.
- BPF values implied by the TU Delft engine table (my arithmetic, B·n_max/60): CF6-80E1 about 2,100 Hz at 100% N1; PW4168A about 2,040 Hz; Trent 772 about 1,690 Hz; GE90-94B about 830 Hz. At the reported approach N1 of roughly 55-84% this puts the A330/CF6 BPF near 1.2-1.8 kHz and the 777/GE90 BPF near 0.5-0.7 kHz. Large-fan engines therefore have BPFs low enough to survive propagation better than the roughly 2.7 kHz CFM56 takeoff tone in the DAGA example.
- Buzz-saw harmonics (multiples of shaft frequency, roughly 35-80 Hz spacing by the same arithmetic) and the "twice shaft frequency" tones reported by Besnea et al. are low-frequency narrow-band jet signatures that the N1 literature treats as a nuisance or as a second estimator; for a geolocation pipeline they are candidate ridges in the same band already used for propellers.

### Gaps
- No paper found that estimates ground speed, altitude or CPA time from a turbofan fan-tone Doppler curve at a noise-monitoring station and compares to radar/ADS-B. Searches of TU Delft, Empa, DLR, NLR, ONERA and NASA flyover work returned only trajectory-as-input methods.
- N1 accuracy against FDR: Ramseier & Pieren and Schlüter & Becker both validated against flight-deck data but the numbers are behind paywalls (AIAA, Ingenta); not retrieved.
- DLR (Siller/Michel), NLR, ONERA and NASA flyover-array papers were not individually retrieved; nothing surfaced suggesting they invert tones for trajectory.
- Fraction of flyovers in which a BPF ridge was actually found (TU Delft, Empa): not stated in the pages read.

---

## Q2. Ferguson, Lo and co-authors (DSTO): did any of their papers treat jets, with which aircraft and what accuracy?

### Takeaway
DSTO did treat jets, but deliberately not with the narrow-band Doppler method: their jet papers (2002 Lloyd's mirror, 2003 multipath delay) use the broadband interference between direct and ground-reflected sound, on the stated premise that a jet is a broadband source. The narrow-band Doppler papers are propeller/turboprop/helicopter only.

### Cited Findings
- **Lo, Perry & Ferguson, "Aircraft flight parameter estimation using acoustical Lloyd's mirror effect", IEEE Trans. AES 38(1):137-151 (2002), DOI 10.1109/7.993235. [ABSTRACT]** Models the Lloyd's mirror interference fringes in the time-frequency distribution of a microphone near the ground "during the transit of a jet aircraft"; Cramér-Rao bound analysis; nonlinear least squares and generalized Hough transform compared "using real acoustic data". Jet type: not stated in abstract. Numerical accuracy: not stated in abstract. — [index record with abstract](https://manuscript.isc.ac/Inventory/49/1267618.htm)
- **Lo, Ferguson, Gao & Maguer, "Aircraft flight parameter estimation using acoustic multipath delays", IEEE Trans. AES 39(1):259-268 (2003), DOI 10.1109/TAES.2003.1188908. [ABSTRACT]** Model for the time variation of multipath delay "for a jet aircraft or other broadband acoustic source in level flight with constant velocity over a hard ground"; speed and altitude estimated from delay-vs-time via autocorrelation or cepstrum; on real data the cepstrum method "provides the most precise aircraft speed and altitude estimates" versus the autocorrelation method and two existing methods. Jet type and numerical errors: not stated in abstract. — [index record with abstract](https://manuscript.isc.ac/Inventory/49/1164654.htm)
- **Lo & Ferguson, "Broadband passive acoustic technique for target motion parameter estimation", IEEE Trans. AES 36(1):163-175 (2000), DOI 10.1109/7.826319. [ABSTRACT]** Broadband time-delay method validated on ground vehicles; abstract says only that it "can also be applied to airborne targets". — [index record](https://manuscript.isc.ac/Inventory/49/1306867.htm)
- A DSTO-group paper indexed on ResearchGate states that the narrow-band Doppler method "requires the aircraft to emit an acoustic tone that is often absent in the case of a jet aircraft", and that for jets the multipath time delay at a single microphone above the ground is used instead. **[SNIPPET: which of the group's papers carries this sentence was not confirmed]** — [ResearchGate listing](https://www.researchgate.net/publication/3003148_Broadband_passive_acoustic_technique_for_target_motion_parameter_estimation)
- **Ferguson & Lo, JASA 108:1763 (2000)**: title and indexed text restrict it to turboprop and rotary-wing aircraft; a turboprop signal is described as a strong narrow-band tone on a broadband component. [SNIPPET] — [ResearchGate listing](https://www.researchgate.net/publication/12274180_Turboprop_and_rotary-wing_aircraft_flight_parameter_estimation_using_both_narrow-band_and_broadband_passive_acoustic_signal-processing_methods)
- **Lo & Ferguson, "Flight Parameter Estimation Using Instantaneous Frequency Measurements From a Wide Aperture Hydrophone Array", IEEE JOE**: index keywords name turboprop aircraft in straight, constant-speed, constant-altitude transit. Propeller only. [SNIPPET] — [IEEE Xplore](https://ieeexplore.ieee.org/document/6670116)
- A related later study uses the Lloyd's mirror effect with a single acoustic vector sensor to estimate speed, altitude and elevation angle of a low-flying aircraft. [SNIPPET; citation not resolved] — [search result set, Springer reference list](https://link.springer.com/article/10.1007/s11767-005-0215-6)

### Inferences
- The DSTO split (narrow-band for propellers, broadband multipath for jets) is the origin of the "Doppler only works for propeller aircraft" rule of thumb. It reflects their targets (military jets in level transit over a sensor) rather than a test of airliner fan tones near airports.
- The Lloyd's mirror / cepstrum route gives height and speed from a single microphone without any tone, so it is the established single-sensor alternative for jets. It needs a hard, flat reflecting ground and a microphone at known height above it, which a casual phone recording does not guarantee.

### Gaps
- Jet type, altitude, microphone height and numerical speed/altitude errors for the 2002 and 2003 papers: full text (IEEE Xplore) not retrieved.
- "Flight parameter estimation using instantaneous frequency and time delay measurements from a three-element planar acoustic array" (JASA 2016): not found under that title; aircraft type unknown.
- DSTO/DST Group technical reports were not searched directly (no accessible index found).

---

## Q3. Physics-education and hobby work measuring aircraft speed from Doppler shift in a phone recording: which used jets, which tone, what result?

### Takeaway
Only one education paper (Pathak et al. 2026) documents jets in its sample, and it does not report them separately; the 2026 wave of open-source "Doppler geolocation" projects is propeller-only by design or untested on jets, and one of them asserts without evidence that airliners have no usable tone.

### Cited Findings
- **Pathak, Rakestraw & Singh, arXiv:2611.12033 [physics.ed-ph] (2026). [FULL, pp. 1-12]** Phone left outdoors within about 5 km of a general-aviation airport for about 40 h over six days; 40 passages matched to ADS-B. Model: constant f0, constant speed, straight path, constant height, with sound-travel delay; four fitted parameters (f0, V, R_min, t_pc); unweighted nonlinear least squares. — [arXiv PDF](https://arxiv.org/pdf/2611.12033)
- Accuracy (mixed aircraft set, eight steady passages): full-curve fit speeds "typically agree with ADS-B within 3%, and heights within 12%"; the endpoint method reads about 19% low in speed and about 40% low in height because the recording never reaches the asymptotic frequencies (|V_r| reaches 0.95 V only about 3·R_min/V from closest approach). — [arXiv PDF](https://arxiv.org/pdf/2611.12033)
- CPA time: acoustic and ADS-B closest-approach times "typically agree within one or two seconds". Refitting without the propagation delay changes speed and height by only a few percent but puts closest approach late by nearly the sound travel time (about 5 s in their example). — [arXiv PDF](https://arxiv.org/pdf/2611.12033)
- Stated error sources: ridge extraction (resolution, SNR, manual tracing); "changes in engine or propeller speed may therefore bias both V and R_min"; wind not modelled; fixed c = 340 m/s (a 10 K error shifts c, V and R_min by about 1.7%); discretely sampled ADS-B. — [arXiv PDF](https://arxiv.org/pdf/2611.12033)
- **Costa & Mocellin, "Noise Doppler-Shift Measurement of Airplane Speed", The Physics Teacher 45:356-358 (2007), DOI 10.1119/1.2768692. [SNIPPET]** Per Pathak et al., it showed speed can be estimated from the approaching and receding frequencies in an FFT spectrogram of aircraft noise (the endpoint method). Aircraft type, tone and numerical result: not retrieved. — [described in arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)
- **Bogomolov, Drozdov, Suleymanov & Dragan, Moscow Univ. Phys. Bull. 75:459-464 (2020), DOI 10.3103/S0027134920050082. [ABSTRACT via index]** Speed from peak sound level at several points has error above 200%; speed from the Doppler shift of spectral components at one ground point has error below 10%; accuracy improves when direct/ground-reflected interference and the altitude dependence of sound speed are included; three measurement points give ground speed and spatial position. Aircraft type: not stated in abstract. — [Springer](https://link.springer.com/article/10.3103/S0027134920050082)
- **Al-Ani (2010), "An Improved Method for the Determination of Airplane Radial Velocity Using Doppler Shift", Iraqi Journal of Physics. [SNIPPET]** Radial velocity from recorded digital sound; aircraft type not stated. — [journal page](https://www.ijp.uobaghdad.edu.iq/index.php/physics/article/view/834)
- **colsto (YouTube, 2026), covered by Hackaday 9 Nov 2026. [NEWS]** Locates a recording by matching spectrogram Doppler curves against ADS-B tracks; article does not say whether jets were used and gives no error figures. A separate aggregator reports a self-claimed result of roughly 100 m. — [Hackaday](https://hackaday.com/2026/11/09/determining-location-by-listening-for-airplanes/); [Digg item](https://digg.com/ai/7wr4rmyp)
- **dyneresearch/DopplerGPS (GitHub, 2026). [FULL README]** Propeller aircraft only; filters out non-propeller traffic by ICAO class; README asserts that commercial airliners at altitude "emit broadband jet exhaust turbulence" rather than discrete tones. No citation or test supports the assertion; only a synthetic demo (25.6 m error) is reported. — [GitHub](https://github.com/dyneresearch/DopplerGPS)
- **cbonitz/doppler-experiments (GitHub, 2026). [FULL README]** Synthetic-only replication targeting propeller blade-passage tones of about 50-150 Hz; jets not modelled. Reports that a straight pass has a left/right mirror ambiguity that turns break, and that using reception-time rather than emission-time velocity distorts the curve by up to 1.6 Hz. — [GitHub README](https://github.com/cbonitz/doppler-experiments/blob/main/README.md)
- **AlanBacker/audio-flyover-geolocation (GitHub, 2026). [FULL README]** Synthetic blind tests only; jets appear only as background traffic and "jet noise" interferer; notes the simple (v, d, f0) fit "is biased for accelerating or climbing aircraft" and that k = v²/d stays well determined when v and d trade off. — [GitHub](https://github.com/AlanBacker/audio-flyover-geolocation)
- Propeller-only, sometimes cited alongside: NTSB Sound Spectrum Study ERA23FA138 (2024) Doppler-corrects a Diamond DA40 propeller fundamental (50-100 Hz) in a witness phone video using ADS-B ground speed and flight-path angle. — [NTSB docket PDF](https://data.ntsb.gov/Docket/Document/docBLOB?ID=17512582&FileExtension=pdf&FileName=ERA23FA138-Spectrum+Report-FINAL-Rel.pdf)

### Inferences
- The education literature has not produced a single documented, jet-specific Doppler fit with truth. Pathak et al.'s Zenodo dataset (40 passages with audio, ridge, ADS-B track and fit results per registration) is the quickest route to one: the business-jet and regional-airliner passages can be pulled out by registration and scored separately.
- The DopplerGPS claim is true at most for cruise-altitude overflights; it is contradicted for approach/departure at under about 1.5 km by the fan-tone tracking in Q1.

### Gaps
- Costa & Mocellin's aircraft type and result (AIP page blocked).
- No Physics Education / Eur. J. Phys. / Am. J. Phys. paper using an airliner was found; the searches surfaced only car-horn, smartphone-in-motion and theory papers.
- Per-aircraft-type breakdown of Pathak et al.'s 40 passages lives in the Zenodo supplement, which was not downloaded.
- colsto's primary video was not viewed; all statements about it are second-hand.

---

## Q4. Unattended ground sensors, seismic, infrasound and DAS work that fits Doppler curves to aircraft, including jets

### Takeaway
The seismic community is doing exactly the four-parameter retarded-time Doppler fit (f0, v, closest distance, t0) on acoustic-to-seismic coupled aircraft sound, at scale and matched to Flightradar24, but in a band capped at 250 Hz by 500 Hz sampling; jets are present in the Alaska catalogue (including Boeing 747s) yet no source I could read gives jet-specific tones or errors, and one DAS study says outright that jet source frequencies lie above its 62.5 Hz Nyquist.

### Cited Findings
**Meng & Ben-Zion, "Characteristics of Airplanes and Helicopters Recorded by a Dense Seismic Array Near Anza California", JGR Solid Earth 123:4783-4797 (2018), DOI 10.1029/2017JB015240. [FULL, main text and Appendix A]**
- 1,108 vertical 10-Hz geophones in 600 m x 600 m, sampled at 500 Hz, 7 May-13 June 2014; spectrograms from 1,024-sample windows. — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Model: f(t') = f0 / [1 + (v0/c)·v0·t / sqrt(l² + (v0·t)²)] with reception time t' = t + sqrt(l² + (v0·t)²)/c and c about 343 m/s; unknowns f0, v0, l, t0'; iterative linearized least squares with outlier rejection. — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Worked "airplane" example: f0 = 130.9 Hz, v0 = 376.9 km/h, l = 4,450 m; called "reasonable values for a small airplane or a passenger airplane that is climbing to (or descending from) a cruising altitude". Fitting l and t0' at every station gives the 3-D flight line (heading northeast at about 4.5 km height). — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- 892 air-traffic events in 29 days. Airplane events "usually contain only one overtone (or sometime two) with frequencies above 70 Hz" and fitted speeds above 300 km/h; helicopters show many overtones above 15 Hz and speeds below 250 km/h. — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Bandwidth limit: sensor response truncates at about 220 Hz; aircraft "may generate overtones with frequencies >250 Hz that are not recorded". — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Detectable range 6-10 km; mean event duration about 200 s. — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Failure modes: "significant changes in the aircraft speed, flying direction, interaction of small aircraft with strong wind gusts" distort the simple curve; a hovering/slowing helicopter fits poorly. — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Validation: none against flight tracks or radar; aircraft are never identified as jet or propeller; no parameter uncertainties are given. — [author PDF](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)

**Seppi, Tape & Fee, "Classification of Aircraft Types Using Seismic Data in Alaska", The Seismic Record 5(4):330 (Nov 2025). [NEWS + conference abstract + data-record page; publisher page returned 403]**
- About 303-306 nodal seismometers sampling at 500 per second, roughly 1 km apart along the Parks Highway, Feb-Mar 2019. — [UAF news](https://www.uaf.edu/news/uaf-study-seismic-data-can-identify-aircraft-by-type.php)
- Closest time, closest distance and speed estimated per flight and compared to Flightradar24 tracks; the Doppler shift is then removed to recover each aircraft's base frequency and harmonics ("frequency comb"), catalogued as piston, turboprop or jet. — [SSA news](https://www.seismosoc.org/news/seismic-sensors-used-to-identify-types-of-aircraft-flying-over-alaska/)
- Counts differ by source: 1,216 flights / 48 types (press release) versus 1,770 flights within 2 km of a sensor / 141 types (meeting abstract). The abstract adds base frequencies "of up to 250 Hz", that uncertainties shrink when temperature and wind are included in the sound speed, and that the dataset includes Boeing 747 jets and Curtiss C-46s. — [SSA meeting abstract](https://seismosoc.secure-platform.com/a/solicitations/40/sessiongallery/1328/application/12607)
- Quantitative speed/distance/time errors versus Flightradar24: not stated in any source read. Jet-specific tones: not stated. — [SSA news](https://www.seismosoc.org/news/seismic-sensors-used-to-identify-types-of-aircraft-flying-over-alaska/)
- Open data: inversion results, parameter databases, a separate "bad fits" database and a Doppler partial-derivatives note, DOI 10.5281/zenodo.16997158 (a newer version exists). — [Zenodo](https://zenodo.org/records/16997158)
- Stated limits: sensors buried in frozen ground under snow (surface would be better); one region, two months; most Alaska stations sample too slowly. — [SSA news](https://www.seismosoc.org/news/seismic-sensors-used-to-identify-types-of-aircraft-flying-over-alaska/)

**Baird (NORSAR), "Detection and Tracking of Aircraft Using the NORFOX Distributed Acoustic Sensing Array", Galileo Conf. Fibre Optic Sensing in Geosciences, 2026, DOI 10.5194/egusphere-gc14-fibreoptic-42. [ABSTRACT]**
- Helicopter Doppler curves give speed, source frequency and closest-approach distance and are validated against ADS-B. For jets "the source frequencies typically exceed the 62.5 Hz Nyquist frequency of the DAS recordings", so Doppler harmonics are not resolved; lower-frequency coherent arrivals are still seen at cruising altitude and give back-azimuth and apparent slowness. Accuracy: not stated. — [Copernicus abstract](https://meetingorganizer.copernicus.org/GC14-FibreOptic/GC14-FibreOptic-42.html)

**"Seismic Doppler Sensing: A Single-Seismometer Approach for Vehicle and Aircraft Monitoring" (2026; ScienceDirect PII S2772467026000199). [SNIPPET: abstract via search engine; authors and journal not confirmed; publisher page 403]**
- One seismometer at Guangzhou Baiyun Airport; Doppler curve fitting used to estimate aircraft acceleration, speed and altitude during takeoff and landing. Numbers and validation: not seen. — [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S2772467026000199)

**"The seismic aircraft footprint: probing near surface and tracking aircraft" (SEG 2020 expanded abstract). [SNIPPET; PDF link dead]**
- Signal from a nearby commercial aircraft seen at 50-300 Hz in seismic data; f0, v, s and h obtained by fitting the Doppler equation; aircraft at high altitude so sound arrives near-vertically. Authors, numbers, validation: not seen. — [search-result source](http://sgpnus.org/papers/SEG_2020/SEG2020-SeismicAircraft%20Footprint.pdf)

**Tong, Xie, Hu, Bao, Li & He, "Estimation of low-altitude moving target trajectory using single acoustic array", JASA 139(4):1848 (2016), DOI 10.1121/1.4944567. [ABSTRACT]**
- Doppler shift of engine sound gives CPA distance, CPA time and speed; array phase gives direction of arrival; total-least-squares trajectory under constant height, direction and speed; field data used. Aircraft type: not stated. — [Europe PMC record](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:27106332&resultType=core&format=json)

**Martín, Genescà, Romeu & Pàmies, "Aircraft tracking by means of the acoustical Doppler effect", Aerospace Science and Technology 28:305-314 (2013), DOI 10.1016/j.ast.2012.11.011; and Martín, Genescà, Romeu & Arcos, IEEE Trans. AES 50(2):1330-1346 (2014), DOI 10.1109/TAES.2013.120176. [ABSTRACT]**
- Relative Doppler stretch between pairs of at least seven distributed microphones around an airport (ambiguity function, genetic-algorithm solve) gives position and speed of a manoeuvring aircraft; claimed suitable for "all kinds of aircraft, not only propeller-driven" because it uses the whole spectrum, not a tone. Tested by computer simulation only; simulated position errors of the order of an aircraft's size; needs the takeoff start position. — [UPCommons](https://upcommons.upc.edu/entities/publication/9ae18a41-e532-4d46-95ea-581283c44d9e)
- The associated PhD thesis did its outdoor test with a radio-controlled model aeroplane, not a full-size aircraft. [SNIPPET] — [thesis PDF](https://core.ac.uk/download/19935595.pdf)

**Military / verification context**
- US patent 4,630,246 (seismic-acoustic low-flying aircraft detector) rests on propeller aircraft and helicopters being correlated at several time lags while "jet aircraft signals are correlated only at zero or near zero time lag", i.e. jets treated as non-periodic. [SNIPPET] — [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4630246)
- Altmann & Liebsch studied acoustic-to-seismic coupling of jet overflights for CTBT on-site inspection; no Doppler parameter estimation. [SNIPPET] — [EGU2015-696](https://meetingorganizer.copernicus.org/EGU2015/EGU2015-696.pdf?pdf)
- Dommermuth & Schiller, JASA 76(4):1114-1122 (1984): trajectory of a non-accelerating aircraft from a directional sensor of three or four microphones (bearing-based, not tone-based). [SNIPPET] — [index listing](https://www.bohrium.com/paper-details/estimation-of-low-altitude-moving-target-trajectory-using-single-acoustic-array/814535259763769346-582)
- Propeller/helicopter-only, often cited in the same breath: Eibl et al. 2015 (J. Volcanol. Geotherm. Res. 304:108-117) and 2017 (helicopters versus volcanic tremor); Nevada-airfield DAS study (Cessna 172). — [SSA news on the DAS study](https://www.seismosoc.org/news/surface-draped-fiber-captured-planes-flight-details-at-nevada-airfield/)

### Inferences
- Meng & Ben-Zion's "airplane" class (one tone above 70 Hz, e.g. 131 Hz at 377 km/h) is consistent with propeller blade-passage tones; nothing in the paper shows these were jets. It should not be cited as a jet demonstration.
- Seppi et al. is the strongest evidence that jets yield fittable Doppler ridges below 250 Hz: a jet class exists in their catalogue and each catalogue entry required a successful closest-time/distance/speed fit. What those sub-250 Hz jet tones are (buzz-saw/shaft-order tones, combustion or core tones, or airframe tones) is not stated in anything I could read. Their Zenodo inversion table is the place to get jet-only error statistics.
- Seismometers low-pass the problem: everything this community reports for jets is below 250 Hz, which is exactly the band where atmospheric absorption is negligible and where phone microphones still work. The fan BPF band (0.5-3 kHz) is untested by them.

### Gaps
- Seppi et al. full text: jet tone frequencies, per-class fit success rate, and errors versus Flightradar24 were not retrievable (GeoScienceWorld 403).
- "Characterizing Complex Air Traffic Kinematics Through Seismic and Acoustic Observations" (The Seismic Record 6(1):23, 2026) appeared in one result list but its page was blocked and no abstract was found; it may address non-straight tracks.
- Leads not opened: Riahi & Gerstoft 2015 (GRL, DOI 10.1002/2015GL063558, aircraft over the Long Beach array); an IEEE TGRS 2023 item (DOI 10.1109/TGRS.2023.3307955) possibly "Seismic Footprints Monitoring and Trajectory Tracking of Moving Aircrafts"; a 2021 Sensors paper on aircraft detection by phase-OTDR fibre.
- ARL unattended-ground-sensor reports, Altmann's journal papers, and UAV sense-and-avoid acoustics: no jet Doppler-fit work surfaced; not exhaustively searched.

---

## Q5. For jets, what accuracy is reported for speed, height and CPA time, and what breaks?

### Takeaway
There is no published jet-only accuracy figure for a narrow-band Doppler fit. The nearest numbers are from mixed or unidentified aircraft sets: about 3% speed, 12% height and 1-2 s CPA time (Pathak et al., steady passes), and under 10% speed (Bogomolov et al.). The documented failure modes are specific and consistent across sources: thrust changes moving the tone, tones masked by broadband or buzz-saw noise, high harmonics lost with distance, two engines at different N1, and band-limited sensors.

### Cited Findings
- Speed within about 3% and height within about 12% of ADS-B for eight steady passages; CPA time within 1-2 s. Set includes business jets and a regional airliner but is mostly propeller aircraft; no jet-only figure. — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)
- Speed error below 10% from single-point Doppler shift; aircraft type not given in the abstract. — [Bogomolov et al. 2020](https://link.springer.com/article/10.3103/S0027134920050082)
- Jets via broadband multipath (not Doppler): cepstrum method gave "the most precise" speed and altitude among four methods on real data; numbers not in abstract. — [Lo et al. 2003 abstract](https://manuscript.isc.ac/Inventory/49/1164654.htm)
- Seismic fits of jets: compared to Flightradar24 but no error metric published in accessible sources. — [SSA news](https://www.seismosoc.org/news/seismic-sensors-used-to-identify-types-of-aircraft-flying-over-alaska/)
- Tone frequency not constant: throttle changes and turbulence put "bumps" in the fan-tone curve; approach N1 varies by more than 20 percentage points between flights at the same point. — [Merino-Martinez et al.](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Rapid engine-speed changes on landing defeat a convolution-based tone tracker. — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- A drifting source frequency biases both fitted speed and fitted distance. — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)
- Tone hidden: broadband or buzz-saw noise sometimes dominates and makes fan-tone tracking "impossible". — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- Wrong-ridge risk on departure: buzz-saw tones at shaft-order harmonics can be mistaken for the BPF. — [Merino-Martinez et al.](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- High-frequency loss: harmonics above the fifth rarely found (band limit plus atmospheric absorption); tracking "tends to fail for higher frequency tones". — [Merino-Martinez et al.](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188); [Fatela et al.](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- Directivity: fan tones are strongest ahead of the aircraft (θ < 90°). — [Merino-Martinez et al.](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Multiple sources on one aircraft: the two engines run at visibly different N1; extra tones at twice shaft frequency appear on about 80% of A321neo/B737NG flyovers; a nose-gear tone may be present; whole-aircraft spectra can give inaccurate N1. — [Besnea et al. 2026](https://repository.tudelft.nl/record/uuid:fe149311-ec4f-44b9-a6dd-34ac7c9ce3be)
- Jets often lack a tone at all, per DSTO (snippet-level, paper not confirmed). — [ResearchGate listing](https://www.researchgate.net/publication/3003148_Broadband_passive_acoustic_technique_for_target_motion_parameter_estimation)
- Sensor band limits: jet source frequencies above a 62.5 Hz DAS Nyquist; geophone data blind above about 220-250 Hz. — [Baird 2026](https://meetingorganizer.copernicus.org/GC14-FibreOptic/GC14-FibreOptic-42.html); [Meng & Ben-Zion 2018](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Mach number near airports is modest: mean true airspeed about 68 m/s at the Schiphol monitors, with an observed Doppler ratio of about 1.22 falling to 0.84. — [Merino-Martinez et al.](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Retarded time matters mainly for CPA time: omitting the delay barely moves speed/height but shifts closest approach by about the travel time. — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)
- Sound speed: a 10 K temperature error scales c, speed and distance by about 1.7%; wind and temperature corrections reduce uncertainty in the seismic fits. — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033); [Seppi et al. abstract](https://seismosoc.secure-platform.com/a/solicitations/40/sessiongallery/1328/application/12607)
- Ground reflection interference and altitude-dependent sound speed must be handled to reduce error. — [Bogomolov et al. 2020](https://link.springer.com/article/10.3103/S0027134920050082)
- Short records: endpoint-style estimators read about 19% low in speed and 40% low in height when the asymptotes are not reached. — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)

### Inferences
- Doublets/beating from twin engines at slightly different N1 are implied by Besnea et al.'s per-engine N1 differences but I found no paper that names beating or split ridges as a Doppler-fit failure. Treat it as expected, not documented.
- "Haystacking" (spectral broadening of tones by turbulence) did not appear in any source retrieved in this context; no evidence either way.
- High Mach as a failure mode is not documented anywhere I found, because every acoustic jet dataset here is approach/departure at about Mach 0.2. For cruise overflights (Mach about 0.8, 10 km slant range, about 30 s travel time) the full retarded-time model is mandatory by the same logic as Pathak et al.'s delay test, but no paper tests a fit there.
- The practical ranking for a phone recording, combining the sources: best prospects are large-fan aircraft (BPF under 1 kHz) and departure buzz-saw combs within 1-2 km of the flight path, using the approach side of the curve; worst are small-fan aircraft (BPF 2-3 kHz) at range, and approaches with active autothrust.

### Gaps
- No jet-only error statistics for speed, height or CPA time exist in anything retrieved. This is the central gap.
- Quantitative atmospheric absorption at 2-4 kHz versus distance was not sourced in this session (ISO 9613-1 is the standard reference; no figure is quoted here).
- No source quantifies how often an airliner flyover yields a usable ridge as a function of slant distance.

---

## Q6. Does the constant-velocity, straight-line, retarded-time model hold on approach/departure, and has anyone fitted curved or 3-D tracks?

### Takeaway
The straight-line constant-speed model is known to bias height (and less so speed) for climbing, descending, accelerating or turning aircraft, and no paper fits a free curved-track model to a single-microphone tone. The workable alternative, used by the N1 community and the 2026 open-source geolocation tools, is to drop the parametric model and compute the exact Doppler curve from the actual 3-D radar/ADS-B track at emission time.

### Cited Findings
- Climbing passage: fitted speed stays close to ADS-B but height is only "the approximate value obtained by applying the constant-height model"; curved ground track with varying speed and height: "speed estimates remain useful, but both height estimates are low". — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)
- During gradual climb, descent or turn the minimum slant distance and the minimum horizontal offset occur at different positions, making derived height less certain. — [arXiv:2611.12033](https://arxiv.org/pdf/2611.12033)
- N1 workflows compute the expected Doppler ratio point by point from the real radar track (4 s samples) through f'/f = 1/(1 - M cos θ), with no straight-line assumption; the example track is a curved 3-D approach. — [Merino-Martinez et al.](https://repository.tudelft.nl/file/File_4df04584-2045-42ba-b818-7c1fcb28f188)
- Time-domain de-Dopplerization from an ADS-B track with either straight-ray τ = d/c or ray-traced propagation in a moving, inhomogeneous atmosphere. — [Fatela et al., DAGA 2024](https://pub.dega-akustik.de/DAGA_2024/files/upload/paper/626.pdf)
- Single-seismometer fits at an airport that include acceleration as a fitted parameter during takeoff and landing (abstract-level only). — [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S2772467026000199)
- Multi-sensor 3-D line: per-station (l, t0') across 1,108 geophones inverted for a straight 3-D flight line including climb angle. — [Meng & Ben-Zion 2018](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)
- Manoeuvring aircraft from relative Doppler across seven or more distributed microphones (simulation only). — [Martín et al. 2014](https://upcommons.upc.edu/entities/publication/9ae18a41-e532-4d46-95ea-581283c44d9e)
- Open-source tools: simple three-parameter fit "biased for accelerating or climbing aircraft"; final scoring uses the exact curve from the real 3-D track at emission time; turns help by breaking the left/right mirror ambiguity (0.1°/s turn gives about 0.7 Hz separation, 1°/s about 6.3 Hz, synthetic). — [AlanBacker README](https://github.com/AlanBacker/audio-flyover-geolocation); [cbonitz README](https://github.com/cbonitz/doppler-experiments/blob/main/README.md)
- Forward model via cubic-spline interpolated 3-D ADS-B positions in a local ENU frame with delayed arrival. — [DopplerGPS README](https://github.com/dyneresearch/DopplerGPS)
- Changes in speed or direction are listed as a cause of distorted Doppler signatures in seismic data. — [Meng & Ben-Zion 2018](https://menghr.weebly.com/uploads/4/1/0/3/41030433/meng_ben-zion_jgr_2018.pdf)

### Inferences
- For approach and departure, two effects stack: the kinematics violate the straight/constant model, and thrust (hence f0) changes at the same time. A fit with free f0 drift and free acceleration from one microphone is likely ill-conditioned; none of the sources attempts it. Matching against candidate ADS-B tracks with the exact forward model sidesteps the kinematic half but not the f0-drift half.
- A stabilised final approach (constant speed, constant 3° path, near-straight) is kinematically the friendliest jet case; the TU Delft data show the remaining problem there is thrust modulation, not geometry.
- The parameter combination v²/d (set by the slope at closest approach) is flagged by one tool as robust when v and d trade off; that is an implementation observation on synthetic data, not a published result.

### Gaps
- No peer-reviewed paper found that fits a curved, accelerating or 3-D single-sensor Doppler model to a real jet and reports errors.
- The Guangzhou single-seismometer paper is the only claimed acceleration-inclusive fit on airliners; its numbers and validation were not accessible.
- The Seismic Record 2026 "complex air traffic kinematics" paper could not be opened.
