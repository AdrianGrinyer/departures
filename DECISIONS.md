# Decisions

Newest phase last. Each entry says what was chosen and why.

## Phase 0 (December 2026)

**Placeholder signature instead of a fully unsigned .ipa.** The sideloading tool reads the App Group request from the app's signature. A completely unsigned build has none, so sharing would always fail. The build adds an anonymous signature with no Apple account, and the tool replaces it.

**Find the App Group name at runtime.** AltStore adds the team ID to the name and records it in `Info.plist` under `ALTAppGroups`. The app tries that, then the signing profile, then the original name, and keeps the first that iOS will open.

**Continuous Core Location for the Live Activity.** The older `CLLocationManager` can be told not to pause when the phone is still. A `CLBackgroundActivitySession` is held as well, as Apple advises. There is an Apple forum report of iOS 27 stopping background location after 2 to 5 minutes, so this is the riskiest feature until it is tested on the phone.

**A gap over 90 seconds counts as a failure.** Updates are sent every 15 seconds. The time since the last update counts too, so a test that died cannot look healthy.

**Sideloadly recommended.** It can renew the 7 day signature over Wi-Fi. AltStore should also work.

**Matching buses to trips.** A match is exact when operator, route, first stop and scheduled start time agree and the bus is near the route. Otherwise the closest unclaimed trip is used and labelled Estimated. The feed's journey reference is not used, because it did not match the timetable's.

**Duplicate journeys are removed.** The timetable sometimes lists the same journey twice.

**Data checker in plain Python.** It needs no packages. It downloads national bus positions, which need no key and reveal nothing about the stop.

**MIT licence.** Transitous needs an open source licence. MIT is the simplest.

## Corrections to the original plan

- BODS timetables and a national snapshot of bus positions can be downloaded without a key. The app still needs the free key, because the snapshot is about 2 MB each time and an area request is far smaller.
- BODS already publishes regional timetables. The North East file is 75 MB zipped and 485 MB open, so the nightly shrinking job is still needed.
- NextBuses is now run by TransportAPI. Its current address has to be confirmed after sign up.
- Transitous asks to be contacted above roughly 720 journey requests a day. This app will stay far below that.
