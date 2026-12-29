# Departures

A personal iPhone app for UK bus and train departures. It is in Phase 0, which only checks that the risky parts work on a real phone.

- [Install it from Windows](docs/SIDELOADING.md)
- [Why things are the way they are](DECISIONS.md)

## Check the data sources

Needs Python 3.9 or newer and nothing else. It asks for a stop and any keys you have, and saves neither.

```
python3 tools/check_sources.py
```

Many stops share a name. To pick the exact one, find it on bustimes.org and paste the code from the end of the page address. Add `--show` to list each departure, or `--samples 6` to look six times, five minutes apart.

## Tests

```
python3 -m unittest discover -s tools
swift test --package-path Packages/TransitCore
```

The Swift tests and the iPhone build run in GitHub Actions.

## Data

Bus data: Bus Open Data Service, Department for Transport. London: powered by TfL Open Data. Journey planning, from Phase 3: [Transitous](https://transitous.org/sources/), which uses © OpenStreetMap contributors.

MIT licence.
