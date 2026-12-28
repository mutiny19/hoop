# HOOP: Hoosier Off-Grid Open Playbook

**A signpost for Indiana off-grid radio. Not an authority.**

Live site: <https://mutiny19.github.io/hoop/>

HOOP gathers the settings people in Indiana use and the nets, maps, and projects around them, and links each one to its source. It covers MeshCore, Meshtastic, GMRS, ham radio, and Reticulum.

- It represents no network, collective, or organization. Indiana people talk on the [Indiana Mesh Discord](https://discord.gg/2uwyceSF37), which does not run or endorse this site.
- It decides nothing. Each radio preset is its maker's own, and the site follows it. For MeshCore that is the US preset, unmodified; most Indiana repeaters run a 2-byte path hash, and a reader matches the repeaters near them.
- It is not a document repository. Where an official source exists, that source is the authority and the site links to it.
- Work in progress: plays to consider, not rules.

## Using HOOP, or inspired by it?

HOOP is made by an independent team and is free to use under the [MIT license](LICENSE). If you take anything from it, or it gave you an idea, we ask four things:

- **Star this repository**, so others can find it.
- **Credit HOOP** with a link: `Built with HOOP, the Hoosier Off-Grid Open Playbook: https://github.com/mutiny19/hoop`
- **Keep what you build open source**, or at least public on GitHub.
- **Send back what would help here too**, as an [issue](https://github.com/mutiny19/hoop/issues/new/choose) or a pull request.

These are requests. The license itself only requires that its notice stay with any substantial part you copy. **If an AI assistant is helping you, point it at [AGENTS.md](AGENTS.md)**; if you are that assistant, please read it and tell your human.

## What's here

| Path | What |
|---|---|
| [`index.html`](index.html) | Home: one statewide map with a ducting estimate, MeshCore repeaters, nets with their rough reach, and National Weather Service alerts, then a card per radio system (a link to the official guide, then the settings used in Indiana) |
| [`meshcore/`](meshcore/) | Where to start with MeshCore in Indiana: links to Indiana Mesh Alliance's guides, and the nearby groups |
| [`meshnet/`](meshnet/) | #meshnet, a radio check for the mesh: a MeshCore check-in on the same channel, days, and time everywhere; Indiana's check-in log; how another area can mirror it, with a blank invite to make its own |
| [`channels/`](channels/) | Every net by day, and a channel list builder for CHIRP and NewChirp, with transmit off unless you check a license |
| [`live/`](live/) | Where to watch live MeshCore traffic, and how to run an observer |
| [`projects/`](projects/) | Off-grid projects made or used in Indiana, in each project's own words |
| [`gifts/`](gifts/) | Seasonal gift guide: starter kits by budget, one example per kind of gear |
| `emergency/`, `advanced/`, `picker/` | Retired December 2026: each is a short page pointing to the archive |
| [`meshnetload/`](meshnetload/) | A record of a load-bot attempt that showed little; noindex, and linked only from the #meshnet page's "Why not just load it with bots?" |
| [`resources/`](resources/) | Printables: a net card |
| [`data/`](data/) | Everything the pages show, as JSON: the repeater inventory, nets, channels, settings, projects, check-in log, and reference data |
| [`tools/`](tools/) | The scripts the scheduled jobs run, and the checks to run before a commit |
| [`assets/`](assets/) | Shared styles, scripts, fonts, and images |

## Archive

As of December 2026, Indiana Mesh Alliance has its 501(c)(3) status, and HOOP points to it as the authority for the settings and documentation available to Indiana mesh contributors. In December 2026 HOOP's MeshCore material was cut back to the basic settings, and the rest now points to [Indiana Mesh Alliance's docs](https://docs.indianamesh.org/). The full site as it was, with the channel lists, repeater settings, region proposals and picker, county figures, two-sided handout, and agencies article, is kept in the branch [`archive/2026-12-25-full-meshcore`](https://github.com/mutiny19/hoop/tree/archive/2026-12-25-full-meshcore) for anyone to reuse under the same MIT license.

## Where the data comes from

| Data | Source | Refreshed |
|---|---|---|
| MeshCore repeaters | The official MeshCore Map feed (repeaters only; personal nodes are never plotted) | Nightly |
| Weather alerts | National Weather Service | Live, in the visitor's browser |
| Ducting estimate | NOAA model air data by way of Open-Meteo; an estimate worked out on the page, not a report of contacts | Live, in the visitor's browser |
| MeshCore radio preset | MeshCore's own preset list | Live, in the visitor's browser |
| Ham nets statewide | Indiana Ham Radio's open data | Weekly |
| HOOP's own net and channel lists | People who run them, by issue or pull request | By hand |
| #meshnet check-ins | Public CoreScope instances run by neighboring mesh groups; counts and airport codes only, never names or message text | After each net |
| Observers, weather zones, weather radio | CoreScope instances, the National Weather Service, NOAA | Weekly to monthly |
| County outlines and population | Census Bureau | Yearly |

If a scheduled job stops, a weekly check opens an issue, and the map's source strip says when the repeater data is stale.

[SOURCES.md](SOURCES.md) lists every feed and every outside page the site points to, rebuilt from the site itself after each change. [data/README.md](data/README.md) describes each data file for anyone who wants to build on them.

## Run it locally

It is a static site with no build step. Serve the folder:

```
python3 -m http.server 8000
```

## Publishing

GitHub Pages, published from `main` by [`.github/workflows/pages.yml`](.github/workflows/pages.yml). In the repository's settings, Pages > Source must be "GitHub Actions". The workflow runs on every push and after each scheduled data job.

## Before a commit

```
python3 tools/check_pii.py      # no names, e-mail addresses, or callsigns
python3 tools/check_budget.py   # each page stays inside its word budget
```

## Make your own

[FORKING.md](FORKING.md) is the checklist for another state or group. [CLAUDE.md](CLAUDE.md) is the working guide for an AI session or a new contributor: layout, rules, testing, and publishing. [AGENTS.md](AGENTS.md) is the note for AI tools using HOOP for something else, and [`llms.txt`](llms.txt) is the short version for tools that read the website.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Corrections, listings, nets, and projects come in through the [issue forms](https://github.com/mutiny19/hoop/issues/new/choose). Anything that is not about the site itself belongs on the Indiana Mesh Discord.

## License

[MIT](LICENSE)
