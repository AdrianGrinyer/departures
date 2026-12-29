#!/usr/bin/env python3
"""Check each data source for one stop, and how well live buses match the timetable.

Run it with no options and it asks for what it needs:

    python3 tools/check_sources.py

The stop, keys and contact are only held in memory. They are never written to
disk. Only the national data downloads are cached, in the system temp folder.
"""
import argparse
import collections
import csv
import datetime as dt
import getpass
import io
import json
import math
import pathlib
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

UTC = dt.timezone.utc
BODS = "https://data.bus-data.dft.gov.uk"
TIMETABLE_URL = BODS + "/timetable/download/gtfs-file/{region}/"
POSITIONS_URL = BODS + "/avl/download/bulk_archive"
AREA_URL = BODS + "/api/v1/datafeed/"
RAIL_URL = "https://api1.raildata.org.uk/1010-live-departure-board-dep1_2/LDBWS/api/20220120/GetDepBoardWithDetails/"
PLAN_URL = "https://api.transitous.org/api/v6/plan"
USER_AGENT = "Departures-source-check/0.1"
SIRI = "{http://www.siri.org.uk/siri}"

LIVE_SECONDS = 90          # "Live" in the app means seen this recently
IGNORE_AFTER_SECONDS = 900  # older reports say nothing useful about now
MAX_OFF_ROUTE_M = 1500
EARLIEST, LATEST = dt.timedelta(minutes=-10), dt.timedelta(minutes=60)

Call = collections.namedtuple("Call", "stop when lat lon")
Trip = collections.namedtuple("Trip", "id operator line calls")
Vehicle = collections.namedtuple("Vehicle", "ref operator line origin starts seen lat lon")
Match = collections.namedtuple("Match", "vehicle late passed exact")


# --- Time -----------------------------------------------------------------

def uk_offset(moment_utc):
    """UK clock offset. Written out because Windows Python has no time zone data."""
    def last_sunday(month):
        last = dt.datetime(moment_utc.year, month, 31, 1, tzinfo=UTC)
        return last - dt.timedelta(days=(last.weekday() + 1) % 7)
    summer = last_sunday(3) <= moment_utc < last_sunday(10)
    return dt.timedelta(hours=1 if summer else 0)


def service_time(day, text):
    """GTFS times count from midnight and can pass 24:00 for late night trips."""
    hours, minutes, seconds = map(int, text.split(":"))
    local = dt.datetime(day.year, day.month, day.day, tzinfo=UTC) + dt.timedelta(
        hours=hours, minutes=minutes, seconds=seconds)
    return local - uk_offset(local)


def parse_time(text):
    if not text:
        return None
    try:
        value = dt.datetime.fromisoformat(re.sub(r"\.\d+", "", text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


# --- Matching (pure functions, covered by test_check_sources.py) -----------

def place_on_route(calls, lat, lon):
    """Nearest point on the straight lines between stops.

    Returns (metres away, scheduled time there, index of the stop just passed).
    """
    scale = math.cos(math.radians(lat))

    def flat(call):
        return (call.lon - lon) * 111_320 * scale, (call.lat - lat) * 111_320

    best = None
    for i in range(len(calls) - 1):
        (ax, ay), (bx, by) = flat(calls[i]), flat(calls[i + 1])
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        along = min(1, max(0, -(ax * dx + ay * dy) / length)) if length else 0
        away = math.hypot(ax + along * dx, ay + along * dy)
        if best is None or away < best[0]:
            best = away, calls[i].when + (calls[i + 1].when - calls[i].when) * along, i, along
    if best is None:
        return math.inf, None, 0
    away, when, index, along = best
    return away, when, index + (1 if along >= 1 else 0)


def try_match(trip, stop_index, vehicle, exact):
    away, scheduled, passed_index = place_on_route(trip.calls, vehicle.lat, vehicle.lon)
    if away > MAX_OFF_ROUTE_M:
        return None
    late = vehicle.seen - scheduled
    # A bus waiting at its first stop looks "early" until it leaves. That is normal.
    if exact and passed_index == 0 and late < dt.timedelta(0):
        late = dt.timedelta(0)
    if not EARLIEST <= late <= LATEST:
        return None
    return Match(vehicle, late, passed_index >= stop_index, exact)


def same_start(trip, vehicle):
    first = trip.calls[0]
    return vehicle.starts == first.when and vehicle.origin in (None, first.stop)


def match_departures(departures, all_trips, vehicles):
    """Match each (trip, stop index) to at most one vehicle, exact matches first.

    all_trips must include trips on the same lines that skip this stop, so a bus
    on one of those is not mistaken for ours.
    """
    by_line = collections.defaultdict(list)
    for vehicle in vehicles:
        by_line[vehicle.operator, vehicle.line].append(vehicle)

    results, used = {}, set()
    for trip in all_trips:
        for vehicle in by_line[trip.operator, trip.line]:
            if same_start(trip, vehicle):
                used.add(vehicle.ref)
    for trip, index in departures:
        for vehicle in by_line[trip.operator, trip.line]:
            if same_start(trip, vehicle):
                match = try_match(trip, index, vehicle, True)
                if match and (trip.id not in results or vehicle.seen > results[trip.id].vehicle.seen):
                    results[trip.id] = match

    loose = []
    for trip, index in departures:
        if trip.id in results:
            continue
        for vehicle in by_line[trip.operator, trip.line]:
            if vehicle.ref not in used:
                match = try_match(trip, index, vehicle, False)
                if match and match.late <= dt.timedelta(minutes=30):
                    loose.append((abs(match.late), trip.id, match))
    for _, trip_id, match in sorted(loose, key=lambda item: item[:2]):
        if trip_id not in results and match.vehicle.ref not in used:
            results[trip_id] = match
            used.add(match.vehicle.ref)
    return results


def without_duplicates(trips):
    """Operators sometimes publish the same journey twice under different IDs."""
    return list({(t.operator, t.line, t.calls): t for t in trips}.values())


def label(match, now):
    if match is None:
        return "Timetable"
    fresh = (now - match.vehicle.seen).total_seconds() <= LIVE_SECONDS
    return "Live" if match.exact and fresh else "Estimated"


# --- Reading the feeds ------------------------------------------------------

def rows(archive, name):
    return csv.DictReader(io.TextIOWrapper(archive.open(name), "utf-8-sig"))


def active_services(archive, day):
    column, stamp = day.strftime("%A").lower(), day.strftime("%Y%m%d")
    active = {r["service_id"] for r in rows(archive, "calendar.txt")
              if r[column] == "1" and r["start_date"] <= stamp <= r["end_date"]}
    for r in rows(archive, "calendar_dates.txt"):
        if r["date"] == stamp:
            (active.add if r["exception_type"] == "1" else active.discard)(r["service_id"])
    return active


class Timetable:
    """Everything today's and last night's trips need, for the lines at one stop."""

    def __init__(self, path, stop, wanted_lines, today):
        archive = zipfile.ZipFile(path)
        self.stops = {r["stop_id"]: r for r in rows(archive, "stops.txt")}
        self.version = next(rows(archive, "feed_info.txt"))["feed_version"]
        self.trips = []
        if stop not in self.stops:
            return
        operators = {r["agency_id"]: r["agency_noc"] for r in rows(archive, "agency.txt")}
        self.names = {r["agency_noc"]: r["agency_name"] for r in rows(archive, "agency.txt")}
        routes = {r["route_id"]: (operators.get(r["agency_id"], ""), r["route_short_name"])
                  for r in rows(archive, "routes.txt")}

        needle = b"," + stop.encode() + b","
        calling = {line.split(b",", 1)[0].decode()
                   for line in archive.open("stop_times.txt") if needle in line}
        trips = {r["trip_id"]: r for r in rows(archive, "trips.txt")}
        lines = {routes[trips[t]["route_id"]] for t in calling if t in trips}
        if wanted_lines:
            lines = {key for key in lines if key[1].upper() in wanted_lines}

        days = {day: active_services(archive, day) for day in (today, today - dt.timedelta(days=1))}
        running = {t: r for t, r in trips.items() if routes[r["route_id"]] in lines
                   and any(r["service_id"] in active for active in days.values())}

        times = collections.defaultdict(list)
        for line in archive.open("stop_times.txt"):
            trip_id = line.split(b",", 1)[0].decode()
            if trip_id in running:
                _, _, departs, stop_id, sequence = line.decode().split(",")[:5]
                times[trip_id].append((int(sequence), departs, stop_id))
        for trip_id, calls in times.items():
            calls.sort()
            if not all(c[1] and c[2] in self.stops for c in calls):
                continue
            for day, active in days.items():
                if running[trip_id]["service_id"] in active:
                    self.trips.append(Trip(f"{trip_id}/{day}", *routes[running[trip_id]["route_id"]], tuple(
                        Call(s, service_time(day, when), float(self.stops[s]["stop_lat"]),
                             float(self.stops[s]["stop_lon"])) for _, when, s in calls)))
        self.trips = without_duplicates(self.trips)


def read_vehicles(xml_bytes):
    """Returns (time of the feed, vehicles seen recently)."""
    root = ET.fromstring(xml_bytes)
    now = parse_time(root.findtext(f".//{SIRI}ResponseTimestamp"))
    found = {}
    for activity in root.iter(SIRI + "VehicleActivity"):
        journey = activity.find(SIRI + "MonitoredVehicleJourney")
        seen = parse_time(activity.findtext(SIRI + "RecordedAtTime"))
        place = journey.find(SIRI + "VehicleLocation") if journey is not None else None
        if seen is None or place is None or (now - seen).total_seconds() > IGNORE_AFTER_SECONDS:
            continue

        def text(name):
            return journey.findtext(SIRI + name)
        try:
            lat, lon = float(place.findtext(SIRI + "Latitude")), float(place.findtext(SIRI + "Longitude"))
        except (TypeError, ValueError):
            continue
        operator = text("OperatorRef")
        ref = f"{operator}/{text('VehicleRef')}"
        vehicle = Vehicle(ref, operator, text("PublishedLineName") or text("LineRef"), text("OriginRef"),
                          parse_time(text("OriginAimedDepartureTime")), seen, lat, lon)
        if ref not in found or seen > found[ref].seen:
            found[ref] = vehicle
    return now, list(found.values())


def get(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def timetable_file(region):
    folder = pathlib.Path(tempfile.gettempdir()) / "departures-source-check"
    folder.mkdir(exist_ok=True)
    path = folder / f"{region}.zip"
    if not path.exists() or time.time() - path.stat().st_mtime > 20 * 3600:
        print("Downloading today's timetable (about 75 MB)...")
        partial = path.with_suffix(".part")
        request = urllib.request.Request(TIMETABLE_URL.format(region=region), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as out:
            while chunk := response.read(1 << 20):
                out.write(chunk)
        partial.replace(path)
    return path


# --- The checks ---------------------------------------------------------------

def check_buses(timetable, stop, samples, every, show):
    counts = collections.defaultdict(collections.Counter)
    for sample in range(samples):
        if sample:
            time.sleep(every)
        archive = zipfile.ZipFile(io.BytesIO(get(POSITIONS_URL)))
        now, vehicles = read_vehicles(archive.read(archive.namelist()[0]))
        departures = []
        for trip in timetable.trips:
            for index, call in enumerate(trip.calls[:-1]):
                wait = call.when - now
                if call.stop == stop and dt.timedelta(minutes=-30) <= wait <= dt.timedelta(hours=1):
                    departures.append((trip, index))
                    break
        matches = match_departures(departures, timetable.trips, vehicles)
        for trip, index in sorted(departures, key=lambda d: d[0].calls[d[1]].when):
            match, due = matches.get(trip.id), trip.calls[index].when
            if (match and match.passed) or (match is None and due < now):
                continue  # already gone, or no way to tell
            started = trip.calls[0].when <= now
            word = label(match, now)
            tally = counts[trip.line, trip.operator]
            tally[("running " if started else "waiting ") + word] += 1
            if show and sample == samples - 1:
                local = lambda t: (t + uk_offset(t)).strftime("%H:%M")
                expected = f"expected {local(due + match.late)}" if match else ""
                print(f"  {trip.line:>5}  due {local(due)}  {word:<9} {expected}")

    print("\nBuses due in the next hour that have already set off, so should be trackable:")
    print(f"  {'Route':<6}{'Operator':<30}{'Live':>6}{'Estimated':>11}{'Timetable':>11}{'Matched':>9}")
    for (line, operator), tally in sorted(counts.items()):
        live, estimated, none = (tally["running " + w] for w in ("Live", "Estimated", "Timetable"))
        total = live + estimated + none
        share = f"{(live + estimated) / total:.0%}" if total else "none due"
        print(f"  {line:<6}{timetable.names.get(operator, operator)[:29]:<30}{live:>6}{estimated:>11}{none:>11}{share:>9}")
    waiting = sum(n for tally in counts.values() for key, n in tally.items() if key.startswith("waiting"))
    print(f"  Not counted: {waiting} departures whose bus had not set off yet.")
    if not counts:
        print("  No departures found. Check the stop, the routes and the time of day.")


def attempt(name, action):
    """Report failures without printing the address, which can contain a key or place."""
    try:
        print(f"{name}: {action()}")
    except urllib.error.HTTPError as error:
        print(f"{name}: FAILED, the service answered {error.code}")
    except (urllib.error.URLError, TimeoutError):
        print(f"{name}: FAILED, could not connect")
    except (KeyError, ValueError, ET.ParseError):
        print(f"{name}: FAILED, the answer was not in the expected format")


def check_area(key, place):
    # Rounded to about a kilometre and widened, so the exact stop is not sent.
    lat, lon = round(place[0], 2), round(place[1], 2)
    box = f"{lon - 0.05:.2f},{lat - 0.03:.2f},{lon + 0.05:.2f},{lat + 0.03:.2f}"
    query = urllib.parse.urlencode({"api_key": key, "boundingBox": box})
    return f"worked, {len(read_vehicles(get(AREA_URL + '?' + query))[1])} buses nearby"


def check_rail(key, origin, destination):
    query = urllib.parse.urlencode({"numRows": 5, "filterCrs": destination, "filterType": "to"})
    board = json.loads(get(f"{RAIL_URL}{urllib.parse.quote(origin)}?{query}", {"x-apikey": key}))
    return f"worked, {len(board.get('trainServices') or [])} trains from {origin} to {destination}"


def check_planner(contact):
    # Two public landmarks, never the stop being checked.
    query = urllib.parse.urlencode({"fromPlace": "54.7753,-1.5849", "toPlace": "54.9684,-1.6171"})
    plan = json.loads(get(f"{PLAN_URL}?{query}", {"User-Agent": f"{USER_AGENT} ({contact})"}))
    return f"worked, {len(plan['itineraries'])} journeys from Durham to Newcastle"


def choose_stop(stops, text):
    text = text.strip()
    if text in stops:
        return text
    words = text.lower().split()
    found = [s for s in stops.values() if words and all(w in s["stop_name"].lower() for w in words)][:30]
    if not found:
        sys.exit("No stop found with that name or code.")
    for number, s in enumerate(found, 1):
        print(f"  {number}. {s['stop_name']} ({s['stop_id']})")
    answer = input("Which number? ").strip()
    if not answer.isdigit() or not 1 <= int(answer) <= len(found):
        sys.exit("That was not one of the numbers.")
    return found[int(answer) - 1]["stop_id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--region", default="north_east")
    parser.add_argument("--samples", type=int, default=1, help="how many times to look at live positions")
    parser.add_argument("--every", type=int, default=300, help="seconds between looks")
    parser.add_argument("--show", action="store_true", help="also list each departure")
    options = parser.parse_args()

    path = timetable_file(options.region)
    print("Reading stops...")
    stops = {r["stop_id"]: r for r in rows(zipfile.ZipFile(path), "stops.txt")}
    stop = choose_stop(stops, input("Stop name or code: "))
    lines = {x.upper() for x in re.split(r"[\s,]+", input("Routes, or Enter for all: ").strip()) if x}
    print("Press Enter to skip any of these.")
    bods = getpass.getpass("BODS key (hidden): ").strip()
    rail = getpass.getpass("Rail Data Marketplace key (hidden): ").strip()
    contact = input("Public contact for the journey planner: ").strip()

    print("Reading the timetable, this takes a minute...")
    now = dt.datetime.now(UTC)
    timetable = Timetable(path, stop, lines, (now + uk_offset(now)).date())
    print(f"\nBus timetable: worked, version {timetable.version}")
    attempt("Live bus positions", lambda: check_buses(
        timetable, stop, options.samples, options.every, options.show) or "worked, see above")
    place = float(stops[stop]["stop_lat"]), float(stops[stop]["stop_lon"])
    skipped = "not checked"
    attempt("Bus positions by area", lambda: check_area(bods, place) if bods else skipped)
    attempt("Trains", lambda: check_rail(rail, "CLS", "NCL") if rail else skipped)
    attempt("Journey planner", lambda: check_planner(contact) if contact else skipped)
    attempt("London", lambda: f"worked, {len(json.loads(get('https://api.tfl.gov.uk/Line/victoria/Status')))} line read")
    print("NextBuses: not checked, its current address has to be confirmed after you sign up")


if __name__ == "__main__":
    main()
