import unittest
from datetime import datetime, timedelta, timezone

from geology_seismic_analyzer.catalog import EventCatalog, bath_largest_aftershock_magnitude, omori_rate
from geology_seismic_analyzer.errors import DuplicateError, NotFoundError
from geology_seismic_analyzer.geology import (
    classify_fault_regime, continental_crust_model, fault_moment_rate,
    liquefaction_susceptibility, oceanic_crust_model, recurrence_interval_years,
    rock_info, rocks_by_type, site_class, vs30,
)
from geology_seismic_analyzer.location import azimuthal_gap, locate_event, sp_distance_km, travel_time_s
from geology_seismic_analyzer.models import Fault, PhasePick, SeismicEvent, Station
from geology_seismic_analyzer.simulation import generate_aftershocks, generate_catalog, generate_network


def ev(eid, mag=5.0, lat=35.0, lon=140.0, depth=20.0, days=0, region="Honshu"):
    return SeismicEvent(eid, datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=days),
                        lat, lon, depth, mag, region=region)


class TestModelsCatalog(unittest.TestCase):
    def test_event_validation(self):
        with self.assertRaises(ValueError):
            ev("BAD", lat=100)
        with self.assertRaises(ValueError):
            SeismicEvent("E1", "2026-01-01T00:00:00Z", 0, 0, 10, 5, event_type="nope")

    def test_depth_class_and_major(self):
        self.assertEqual(ev("A", depth=10).depth_class, "shallow")
        self.assertEqual(ev("B", depth=400).depth_class, "deep")
        self.assertTrue(ev("C", mag=7.2).is_major)

    def test_catalog_crud(self):
        cat = EventCatalog([ev("A"), ev("B", mag=6)])
        self.assertEqual(len(cat), 2)
        with self.assertRaises(DuplicateError):
            cat.add(ev("A"))
        with self.assertRaises(NotFoundError):
            cat.get("ZZZ")
        cat.remove("A")
        self.assertNotIn("A", cat)

    def test_filter_and_largest(self):
        cat = EventCatalog([ev("A", mag=4), ev("B", mag=6.5, region="Chile"),
                            ev("C", mag=5.5, depth=400)])
        self.assertEqual([e.event_id for e in cat.filter(min_magnitude=5)], ["B", "C"])
        self.assertEqual(cat.largest(1)[0].event_id, "B")
        self.assertEqual(len(cat.filter(region_contains="chil")), 1)
        self.assertEqual(len(cat.filter(centre=(35, 140), radius_km=10)), 3)

    def test_statistics(self):
        stats = generate_catalog(50, seed=2).statistics()
        self.assertEqual(stats["count"], 50)
        self.assertGreaterEqual(stats["magnitude_max"], stats["magnitude_min"])
        self.assertIn("by_class", stats)

    def test_b_value(self):
        result = generate_catalog(800, seed=4).b_value(3.0)
        self.assertTrue(0.5 < result["b_value"] < 1.8)
        self.assertEqual(result["n"], 800)

    def test_magnitude_frequency(self):
        rows = generate_catalog(100, seed=2).magnitude_frequency(0.5)
        self.assertEqual(sum(r["count"] for r in rows), 100)

    def test_aftershock_windows(self):
        cat = EventCatalog([ev("MAIN", mag=7, days=10), ev("AFTER", mag=5, days=12),
                            ev("FORE", mag=4, days=9), ev("FAR", mag=5, lat=0, lon=0, days=12)])
        self.assertEqual([e.event_id for e in cat.aftershocks("MAIN")], ["AFTER"])
        self.assertEqual([e.event_id for e in cat.foreshocks("MAIN")], ["FORE"])

    def test_decluster_and_monthly(self):
        cat = EventCatalog([ev("MAIN", mag=7, days=0), ev("AFTER", mag=5, days=1)])
        self.assertEqual([e.event_id for e in cat.decluster()], ["MAIN"])
        self.assertEqual(cat.monthly_counts(), {"2026-01": 2})

    def test_omori_and_bath(self):
        self.assertGreater(omori_rate(0.1), omori_rate(10))
        self.assertEqual(bath_largest_aftershock_magnitude(7.0), 5.8)

    def test_simulation_reproducible(self):
        a = generate_catalog(20, seed=9).all()
        b = generate_catalog(20, seed=9).all()
        self.assertEqual([e.magnitude for e in a], [e.magnitude for e in b])
        shocks = generate_aftershocks(ev("M", mag=7), n=10, seed=1)
        self.assertEqual(len(shocks), 10)
        self.assertTrue(all(s.origin_time > ev("M").origin_time for s in shocks))


class TestLocationGeology(unittest.TestCase):
    def test_sp_distance(self):
        self.assertGreater(sp_distance_km(10), sp_distance_km(5))
        self.assertAlmostEqual(sp_distance_km(0), 0)

    def test_locate_recovers_event(self):
        stations = generate_network(8, seed=3, centre=(35, 140), radius_km=150)
        origin = datetime(2026, 1, 1, tzinfo=timezone.utc)
        from geology_seismic_analyzer.geo import haversine_km
        import math
        picks = []
        for s in stations:
            epi = haversine_km(35.2, 140.1, s.latitude, s.longitude)
            travel = math.hypot(epi, 10) / 6.0
            picks.append(PhasePick(s.code, "P", origin + timedelta(seconds=travel)))
        result = locate_event(stations, picks)
        self.assertAlmostEqual(result.latitude, 35.2, delta=0.15)
        self.assertAlmostEqual(result.longitude, 140.1, delta=0.15)
        self.assertLess(result.rms_residual_s, 1.0)
        self.assertLess(result.azimuthal_gap_deg, 180)

    def test_azimuthal_gap_and_travel(self):
        stations = generate_network(4, centre=(35, 140))
        self.assertLessEqual(azimuthal_gap(35, 140, stations), 360)
        self.assertAlmostEqual(travel_time_s(60, 0, 6.0), 10.0)

    def test_rocks(self):
        self.assertEqual(rock_info("Granite")["type"], "igneous")
        self.assertIn("sandstone", rocks_by_type("sedimentary"))
        with self.assertRaises(KeyError):
            rock_info("unobtainium")

    def test_velocity_models(self):
        model = continental_crust_model()
        self.assertEqual(model.layer_at_depth(1).name, "sediments")
        self.assertGreater(model.vertical_travel_time_s(35, "S"),
                           model.vertical_travel_time_s(35, "P"))
        self.assertLess(oceanic_crust_model().total_thickness_km, 200)

    def test_vs30_and_site_class(self):
        self.assertAlmostEqual(vs30([30], [760]), 760)
        self.assertEqual(site_class(2000)["class"], "A")
        self.assertEqual(site_class(100)["class"], "E")

    def test_liquefaction(self):
        high = liquefaction_susceptibility("sand", 1, 0.4)
        low = liquefaction_susceptibility("rock", 20, 0.05)
        self.assertGreater(high["score"], low["score"])

    def test_fault(self):
        fault = Fault("F1", "Test fault", "strike-slip", 90, 85, length_km=100,
                      slip_rate_mm_yr=10)
        self.assertGreater(fault.max_magnitude_estimate(), 7)
        self.assertGreater(fault_moment_rate(fault), 0)
        self.assertGreater(recurrence_interval_years(fault, 7.0), 0)
        self.assertIn("strike-slip", classify_fault_regime(0))
        self.assertIn("normal", classify_fault_regime(-90))


if __name__ == "__main__":
    unittest.main()
