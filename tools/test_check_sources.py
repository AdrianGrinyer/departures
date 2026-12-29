import datetime as dt
import unittest

from check_sources import (UTC, Call, Trip, Vehicle, label, match_departures, place_on_route,
                           read_vehicles, service_time, uk_offset, without_duplicates)

START = dt.datetime(2026, 1, 5, 12, 0, tzinfo=UTC)


def minutes(n):
    return dt.timedelta(minutes=n)


def trip(name="a", start=START, line="1"):
    """Five stops about 1.1 km apart going north through a made up area, 5 minutes each."""
    return Trip(name, "OP", line, tuple(Call(f"s{i}", start + minutes(5 * i), 51 + i / 100, 0.0) for i in range(5)))


def bus(stops_along, seen, ref="v", starts=START, origin="s0", line="1"):
    return Vehicle(ref, "OP", line, origin, starts, seen, 51 + stops_along / 100, 0.0)


class Matching(unittest.TestCase):
    def match(self, vehicle, trips=None, index=3):
        trips = trips or [trip()]
        return match_departures([(t, index) for t in trips], trips, [vehicle])

    def test_position_between_stops(self):
        away, when, index = place_on_route(trip().calls, 51.015, 0.0)
        self.assertLess(away, 1)
        self.assertAlmostEqual((when - START).total_seconds(), 450, delta=2)
        self.assertEqual(index, 1)

    def test_exact_match_measures_lateness(self):
        found = self.match(bus(1, START + minutes(9)))["a"]
        self.assertTrue(found.exact)
        self.assertFalse(found.passed)
        self.assertAlmostEqual(found.late.total_seconds(), 240, delta=2)

    def test_bus_beyond_the_stop_has_passed(self):
        self.assertTrue(self.match(bus(3.5, START + minutes(18)))["a"].passed)

    def test_waiting_at_first_stop_is_on_time(self):
        self.assertEqual(self.match(bus(0, START - minutes(8)))["a"].late, minutes(0))

    def test_far_from_route_is_rejected(self):
        lost = bus(1, START + minutes(5))._replace(lon=0.5)
        self.assertEqual(self.match(lost), {})

    def test_other_line_or_operator_never_matches(self):
        self.assertEqual(self.match(bus(1, START + minutes(5), line="2")), {})
        self.assertEqual(self.match(bus(1, START + minutes(5))._replace(operator="ZZ")), {})

    def test_missing_start_time_falls_back_to_closest_trip(self):
        trips = [trip("a"), trip("b", START + minutes(20))]
        found = self.match(bus(1, START + minutes(6), starts=None, origin=None), trips)
        self.assertEqual(list(found), ["a"])
        self.assertFalse(found["a"].exact)

    def test_bus_on_a_trip_that_skips_the_stop_is_not_borrowed(self):
        ours, other = trip("ours"), trip("other", START + minutes(2))
        vehicle = bus(1, START + minutes(8), starts=START + minutes(2))
        self.assertEqual(match_departures([(ours, 3)], [ours, other], [vehicle]), {})

    def test_journey_published_twice_counts_once(self):
        self.assertEqual(len(without_duplicates([trip("a"), trip("copy"), trip("b", START + minutes(9))])), 2)

    def test_labels(self):
        exact = self.match(bus(1, START + minutes(5)))["a"]
        loose = self.match(bus(1, START + minutes(5), starts=None))["a"]
        self.assertEqual(label(exact, START + minutes(6)), "Live")
        self.assertEqual(label(exact, START + minutes(8)), "Estimated")
        self.assertEqual(label(loose, START + minutes(6)), "Estimated")
        self.assertEqual(label(None, START), "Timetable")


class Reading(unittest.TestCase):
    def test_uk_clock_changes(self):
        self.assertEqual(uk_offset(dt.datetime(2026, 3, 29, 0, 59, tzinfo=UTC)), minutes(0))
        self.assertEqual(uk_offset(dt.datetime(2026, 3, 29, 1, 0, tzinfo=UTC)), minutes(60))
        self.assertEqual(uk_offset(dt.datetime(2026, 10, 25, 1, 0, tzinfo=UTC)), minutes(0))

    def test_times_after_midnight(self):
        self.assertEqual(service_time(dt.date(2026, 1, 5), "24:10:00"), dt.datetime(2026, 1, 6, 0, 10, tzinfo=UTC))
        self.assertEqual(service_time(dt.date(2026, 7, 1), "09:00:00"), dt.datetime(2026, 7, 1, 8, 0, tzinfo=UTC))

    def test_old_and_incomplete_reports_are_dropped(self):
        def activity(ref, seen, place):
            return (f"<VehicleActivity><RecordedAtTime>{seen}</RecordedAtTime><MonitoredVehicleJourney>"
                    f"<PublishedLineName>1</PublishedLineName><OperatorRef>OP</OperatorRef>{place}"
                    f"<VehicleRef>{ref}</VehicleRef></MonitoredVehicleJourney></VehicleActivity>")
        place = "<VehicleLocation><Longitude>0.0</Longitude><Latitude>51.0</Latitude></VehicleLocation>"
        xml = ('<Siri xmlns="http://www.siri.org.uk/siri"><ResponseTimestamp>2026-01-05T12:00:00.123+00:00'
               "</ResponseTimestamp>" + activity("good", "2026-01-05T11:59:30+00:00", place)
               + activity("old", "2026-01-05T10:00:00+00:00", place)
               + activity("nowhere", "2026-01-05T11:59:30+00:00", "") + "</Siri>")
        self.assertEqual([v.ref for v in read_vehicles(xml.encode())[1]], ["OP/good"])


if __name__ == "__main__":
    unittest.main()
