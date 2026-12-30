# Sources

Every outside page and data feed HOOP points to or reads, in one place. This file is written by
`tools/make_sources.py` from the site itself after each change, so do not edit it by hand.

HOOP is a signpost, not an authority: each of these is the authority for what it covers.

## Data the site reads

Feeds fetched by the scheduled jobs or by a visitor's browser. The README says how often each refreshes.

- <https://analyzer.nashme.sh> (read by `tools/meshnet_log.py`, `tools/update_observers.py`)
- <https://api.meshcore.nz/api/v1/config> (read by `assets/home.js`)
- <https://api.open-meteo.com/v1/forecast> (read by `assets/home.js`, `tools/update_mesh_weather.py`)
- <https://api.weather.gov/zones> (read by `tools/update_zones.py`)
- <https://api.weather.gov/zones/forecast/> (read by `tools/update_zones.py`)
- <https://api.weather.gov/alerts/active> (read by `assets/home.js`)
- <https://corescope.chicagolandmesh.org> (read by `tools/meshnet_log.py`, `tools/update_observers.py`)
- <https://corescope.nwimesh.net> (read by `tools/meshnet_log.py`, `tools/update_observers.py`)
- <https://indianahamradio.com/data/nets.json> (read by `tools/update_ham_nets.py`)
- <https://indianahamradio.com/nets/schedule/> (read by `tools/update_ham_nets.py`)
- <https://map.fwamesh.net> (read by `tools/meshnet_log.py`, `tools/update_observers.py`)
- <https://map.meshcore.io/api/v1/nodes> (read by `tools/update_nodes.py`)
- <https://map.okimesh.org> (read by `tools/meshnet_log.py`, `tools/update_observers.py`)
- <https://scope.evvmesh.org> (read by `tools/meshnet_log.py`, `tools/update_observers.py`)
- <https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/1/query> (read by `tools/update_reference.py`)
- <https://www.weather.gov/source/nwr/JS/CCL.js> (read by `tools/update_nwr.py`)
- <https://www2.census.gov/programs-surveys/popest/datasets/2020-%d/counties/totals/co-est%d-alldata.csv> (read by `tools/update_reference.py`)

## Linked from the pages

### Home

- [APRS live map](https://aprs.fi/#!lat=39.8&lng=-86.2&z=8)
- [ARRL Indiana Section](https://www.arrl.org/sections/view/indiana)
- [ARRL: getting licensed](https://www.arrl.org/getting-licensed)
- [Find an Indiana club](https://www.arrl.org/find-a-club)
- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [All their guides](https://docs.indianamesh.org/)
- [Radio standards](https://docs.indianamesh.org/books/network-standards/page/ima-radio-standards)
- [Add yours](https://docs.meshcore.io/faq/#512-q-how-do-i-add-a-node-to-the-meshcore-map)
- <https://docs.meshcore.io/faq/>
- [Official docs and FAQ](https://docs.meshcore.io/)
- [Hepburn tropo maps](https://www.dxinfocentre.com/tropo.html)
- [The rules](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-95/subpart-E)
- [FCC: GMRS and licensing](https://www.fcc.gov/general-mobile-radio-service-gmrs)
- [Web flasher](https://flasher.meshcore.io/)
- <https://forecast.weather.gov/showsigwx.php?warnzone=>
- [Sideband app](https://github.com/markqvist/Sideband)
- [Source](https://github.com/meshtastic)
- [Source](https://github.com/markqvist/Reticulum)
- [Indiana Ham Radio](https://indianahamradio.com/)
- <https://indianamesh.org/>
- [MeshCore Map](https://map.meshcore.io)
- <https://meshed.kiwi/>
- [Official site and docs](https://meshtastic.org)
- [Repeater directory](https://mygmrs.com)
- <https://open-meteo.com/>
- [Project LongHaul](https://projectlonghaul.com/)
- [Repeater directory](https://www.repeaterbook.com)
- [Official site and manual](https://reticulum.network)
- <https://rflab.io>
- [VHF propagation map](https://vhf.dxview.org/map?center=39.8,-86.2,6)
- [Live traffic on Waev](https://waev.app/#/live-map/@39.85,-86.30,7.00z)
- <https://www.weather.gov/>

### MeshCore start page

- [Btown Mesh](https://btownmesh.org)
- [Chicagoland Mesh](https://chicagolandmesh.org)
- [Central Indiana Mesh Network](https://www.cimesh.net)
- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [choosing a radio](https://docs.indianamesh.org/books/hardware/page/choosing-your-first-radio)
- [hosting one](https://docs.indianamesh.org/books/repeater-hosting)
- [how to get involved](https://docs.indianamesh.org/books/about-ima/page/get-involved)
- [its mission](https://docs.indianamesh.org/books/about-ima/page/about-the-alliance)
- [Join the mesh in 5 steps](https://docs.indianamesh.org/books/getting-started/page/join-the-mesh-in-5-steps)
- [setting up a repeater](https://docs.indianamesh.org/books/getting-started/page/setting-up-your-repeater-for-the-first-time)
- [setting up your companion](https://docs.indianamesh.org/books/getting-started/page/setting-up-your-companion-for-the-first-time)
- [the radio settings to match](https://docs.indianamesh.org/books/network-standards/page/ima-radio-standards)
- [troubleshooting guides](https://docs.indianamesh.org/books/troubleshooting)
- [Its FAQ](https://docs.meshcore.io/faq/)
- [EVVmesh](https://evvmesh.org)
- [Indiana Mesh Alliance](https://indianamesh.org)
- [Indiana Mesh Alliance](https://indianamesh.org/)
- [MeshCore NZ](https://meshed.kiwi/)
- [MichMesh](https://michmesh.com)
- [NashMesh](https://nashme.sh)
- [NEIMesh](https://neimesh.net)
- [NEO Mesh](https://neome.sh)
- [NWI Mesh Net](https://nwimesh.net)
- [NWO Mesh](https://nwomesh.com)
- [OKI Mesh](https://okimesh.org)
- [TennMesh](https://tennmesh.carrd.co)
- [Southern Indiana Network (SIN)](https://w9win.org)

### #meshnet

- [Find yours](https://www.airnav.com/airports/us/IN)
- [NashMesh](https://analyzer.nashme.sh)
- [Chicagoland Mesh](https://corescope.chicagolandmesh.org)
- [NWI Mesh Net](https://corescope.nwimesh.net)
- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [repeater hosting](https://docs.indianamesh.org/books/repeater-hosting)
- [troubleshooting](https://docs.indianamesh.org/books/troubleshooting)
- [FWA Mesh](https://map.fwamesh.net)
- [OKI Mesh](https://map.okimesh.org)
- [EVVmesh](https://scope.evvmesh.org)

### #meshnetload

- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)

### Channels and nets

- [ARRL band plan](https://www.arrl.org/band-plan)
- [CHIRP](https://chirpmyradio.com/)
- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [Indiana Mesh Alliance's radio standards](https://docs.indianamesh.org/books/network-standards/page/ima-radio-standards)
- [47 CFR Part 95](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-95)
- [no exam](https://www.fcc.gov/general/general-mobile-radio-service-gmrs)
- [Indiana Ham Radio](https://indianahamradio.com/repeaters/directory)
- [Indiana Ham Radio's open data](https://indianahamradio.com/nets/schedule/)
- [Indiana Repeater Council](https://www.ircinc.org/)
- [NewChirp](https://newchirp.net/)
- [RadioReference](https://www.radioreference.com/)
- [RepeaterBook](https://www.repeaterbook.com/)

### Live

- [LetsMesh](https://analyzer.letsmesh.net/observer/onboard)
- [Open the analyzer](https://analyzer.letsmesh.net)
- [Chicagoland Mesh](https://chicagolandmesh.org/guides/meshcore/mqtt/)
- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [Guide](https://docs.indianamesh.org/books/maps-tools/page/corescope-reading-the-mesh-in-real-time)
- [Guide](https://docs.indianamesh.org/books/maps-tools/page/getting-started-with-meshmapper)
- [Indiana Mesh Alliance's observer guide](https://docs.indianamesh.org/books/getting-started/page/setting-up-an-observer)
- [Broker settings](https://docs.okimesh.org/books/meshcore-I9o/page/mqtt-broker-settings)
- [Node map](https://evvmesh.org/map)
- [Open live traffic](https://evvmesh.org/live)
- [Open the Fort Wayne map](https://fwa.meshmapper.net)
- [Become an observer](https://fwamesh.net/join.html)
- [Open the Indianapolis map](https://ind.meshmapper.net)
- [Open the live map](https://map.fwamesh.net)
- [Open the MeshCore Map](https://map.meshcore.io/?lat=39.85&lon=-86.3&zoom=7&nodes=2)
- [Open CoreScope](https://map.okimesh.org)
- [Connect an observer](https://waev.app/#/connect)
- [Open the Waev live map](https://waev.app/#/live-map/@39.85,-86.30,7.00z)

### Projects

- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [awesome-meshcore list](https://github.com/samuk/awesome-meshcore)

### Gift guide

- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)
- [first-radio page](https://docs.indianamesh.org/books/hardware/page/choosing-your-first-radio)

### Mesh dashboard

- [Indiana Mesh Discord](https://discord.gg/2uwyceSF37)

## Held in the data files

Links the pages draw from data, such as each net's own site and each project.

### MeshCore settings (`data/settings/meshcore.json`)

- <https://api.meshcore.nz/api/v1/config (official MeshCore radio presets, read live by the site)>
- <https://docs.meshcore.io/radio_presets/>

### Reticulum settings (`data/settings/reticulum.json`)

- <https://markqvist.github.io/Reticulum/manual/hardware.html>

### Nets (`data/nets.json`)

- [Blue River Valley ARC / ARES](https://www.brvars.com/)
- [OKI Mesh community meeting and net](https://docs.okimesh.org/books/oki-mesh-alliance/chapter/community-meetings)
- [AUXCOMM HF pre-net](https://www.in.gov/dhs/emergency-management-and-preparedness/eoc-operations/communications-and-dispatch/radio-amateur-civil-emergency-service)
- [IN Section ARES HF Net](https://inarrl.org/index.php/emcomm/indiana-section-ares-hf-net)
- [Indiana Traffic Net](https://inarrl.org/index.php/traffic)
- [Tipton County Net](https://www.k9trc.org/)
- [Marion County ARES](https://www.mcinares.org/)
- [Johnson ARES / Mid-State ARC](https://www.midstatehams.org/)
- [Hamilton Co ARES / CIARA](https://n9eoc.org/)
- [Hancock County](https://www.w9atg.org/)
- [Newsline bulletin](https://www.w9ira.org/)
- [Madison Co ARC](https://www.w9vcf.org/)

### Projects (`data/projects.json`)

- [Blackout Comms](https://chatters.io/)
- [CHIRP](https://github.com/kk7ds/chirp)
- [CoreScope](https://github.com/Kpa-clawbot/CoreScope)
- [DigiShack](https://github.com/W9MDM/DigiShack)
- [FWA Mesh](https://github.com/Bgilsing/fwamesh)
- [HopWatch](https://github.com/W9MDM/HopWatch)
- [Kerchunk](https://github.com/W9MDM/Kerchunk)
- [Meshage](https://github.com/meshage-me/meshage-community)
- [MeshCore](https://github.com/meshcore-dev/MeshCore)
- [meshcoretomqtt](https://github.com/Cisien/meshcoretomqtt)
- [Meshtastic firmware](https://github.com/meshtastic/firmware)
- [NWI Mesh for Home Assistant](https://github.com/W9MDM/nwimesh-ha)
- [Offband](https://github.com/OffbandMesh/meshcore-firmware)
- [Offband MeshCore](https://github.com/OffbandMesh/meshcore-client)
- [OKI Mesh CoreScope](https://github.com/OKI-Mesh/CoreScope)
- [Porchlight](https://github.com/mutiny19/porchlight-openhop-plugin)
- [SARMesh](https://github.com/W9MDM/SARMesh)
- [BIRDHOUSE.DRZ](https://makerworld.com/en/models/3635220-birdhouse-drz)
- [Heltec Vision Master e290 Enclosure for Blackout Comms](https://www.printables.com/model/1400710-heltec-vision-master-e290-enclosure-for-blackout-c)
- [T-Deck Encrypted Off-Grid Text & Tracker for Blackout Comms](https://www.printables.com/model/1417431-t-deck-encrypted-off-grid-text-tracker-for-blackou)
- [U.FL/IPEX Clip for Heltec v4 LoRa](https://www.printables.com/model/1979368-uflipex-clip-for-heltec-v4-lora)

### Gift guide (`data/gifts.json`)

- [Alientek T80 soldering iron](https://www.amazon.com/dp/B0D75Y55KS)
- [Soleilwear precision electric screwdriver](https://www.amazon.com/dp/B0FF9VMVQT)
- [Baofeng DM-1701](https://www.baofengradio.com/products/dm-1701)
- [Baofeng MINI-5 (two radios)](https://www.baofengradio.com/products/mini-5-ham)
- [Baofeng UV-5G Plus](https://www.baofengradio.com/products/uv-5g-plus)
- [GMRS](https://www.fcc.gov/wireless/bureau-divisions/mobility-division/general-mobile-radio-service-gmrs)
- [HF Signals sBitx v3](https://www.hfsignals.com/index.php/sbitx-v3/)
- [LilyGO T-Deck Plus](https://lilygo.cc/en-us/collections/lilygo-with-meshcore)
- [muzi works 17 cm whip](https://www.muzi.works/products/whip-antenna-17cm)
- [Radioddity DB20-G](https://www.radioddity.com/products/radioddity-db20g)
- [RTL-SDR Blog V4L with antenna kit](https://www.rtl-sdr.com/buy-rtl-sdr-dvb-t-dongles/)
- [SignalStick](https://signalstuff.com/products/st-sma-f/)
- [Heltec Mesh Node T096](https://store.rokland.com/collections/heltec-products/products/heltec-mesh-node-t096-nrf52840-gps-lora-node-meshtastic-meshcore-and-lorawan)

### Pages watched for changes (`data/sources.json`)

- [FCC: FRS](https://www.fcc.gov/general/family-radio-service-frs)
- [FCC: MURS](https://www.fcc.gov/general/multi-use-radio-service-murs)
- [FWA Mesh](https://fwamesh.net)
