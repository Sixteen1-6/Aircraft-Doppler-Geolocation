# Credits and licences

The code in this repository is under the [MIT licence](LICENSE), except where a row below says otherwise.
Recordings and data are not covered by it: each keeps its owner's terms.

| What | Whose | Terms |
| --- | --- | --- |
| The idea, and the Oyster Bay recording | colsto, [*I discovered a sound that leaks your exact location*](https://www.youtube.com/watch?v=UytYrhYLOKI) | the recording belongs to its author; do not redistribute it |
| [`audio-flyover-geolocation/`](audio-flyover-geolocation/) (`afg`) | AlanBacker | MIT, copyright 2026 AlanBacker: its [own LICENSE file](audio-flyover-geolocation/LICENSE) stays with it |
| Parts of [`seismic-enf/`](seismic-enf/) (reading seismometer files, tracking the hum, comparing stations) | [Provenance](https://github.com/jdak907/provenance), Jeff Dumps | MIT, copyright 2026 Jeff Dumps: its notice is in the [LICENSE file](seismic-enf/LICENSE) there |
| Everything else in the code | the authors in this repository's commit history | MIT |
| Flight history | [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) and its volunteer receivers | ODbL 1.0: credit adsb.lol when you publish a result. The packed days in [`flight-data/`](flight-data/) are a changed copy, under the same licence |
| Aircraft types | [tar1090-db](https://github.com/wiedehopf/tar1090-db) | see that repository |
| Ground heights | [Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/) | see the attribution its page asks for |
| Ground motion for the grid logs in [`sound-cues/`](sound-cues/), for the packed ones in [`hum-data/`](hum-data/), and on the website's walkthrough | the seismic networks each log's JSON file lists (the walkthrough names its own at the end), through EarthScope, SCEDC and NCEDC | credit [those networks](https://www.fdsn.org/networks/) when you publish a result |
| The website's coastline | OpenStreetMap contributors, through [geo-maps](https://github.com/simonepri/geo-maps) | ODbL 1.0 |
| The state outlines, on the website and in [`flyby/states-10m.json`](flyby/states-10m.json) | US Census Bureau, through [us-atlas](https://github.com/topojson/us-atlas) 3.0.1 | public domain; us-atlas is ISC, copyright 2013-2019 Michael Bostock: its [notice](flyby/states-10m.LICENSE) stays with the file |
| Towns, counties and states beside a visitor's answer | US Census Bureau, [cartographic boundary files](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html), downloaded when used | public domain |
| The nearest street beside a visitor's answer | OpenStreetMap contributors, through [Nominatim](https://operations.osmfoundation.org/policies/nominatim/), when the visitor asks for it | ODbL 1.0 |
| Reading sound files piece by piece on the upload page, [`site/locate/vendor/`](site/locate/vendor/) | [Mediabunny](https://github.com/Vanilagy/mediabunny), Vanilagy and contributors | MPL 2.0 |
| The website's fonts | [Jost](https://fonts.google.com/specimen/Jost), [B612](https://fonts.google.com/specimen/B612), [Fira Math](https://github.com/firamath/firamath) | SIL Open Font License |
| Bird names and ranges in [`bird-locate/`](bird-locate/) | [BirdNET](https://github.com/birdnet-team) models, downloaded when used, not stored here | Apache 2.0, with an [acceptable use policy](https://github.com/birdnet-team/geomodel/blob/v3.0.4/ACCEPTABLE_USE.md) |
| Bird checklists in [`bird-locate/`](bird-locate/) | [eBird Observation Dataset](https://doi.org/10.15468/aomfnb), Cornell Lab of Ornithology, through GBIF | CC BY 4.0 |
| Map pictures | Esri World Imagery; OpenStreetMap contributors | Esri's terms, attribution required; ODbL |
| The recordings for the blind tests, TS01 to TS71 (not in the public copy) | Henry Winter, MaryKay Severino and volunteers of [Eclipse Soundscapes](https://eclipsesoundscapes.org/) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

[`third_party.json`](third_party.json) lists the outside projects we tested against. None of their code is in this
repository; read each project's licence before you run it.
