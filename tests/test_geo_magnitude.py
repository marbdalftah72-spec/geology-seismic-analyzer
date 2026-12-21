import math
import unittest

from geology_seismic_analyzer.geo import (
    bearing_deg, bounding_box, centroid, compass_direction, destination_point,
    grid_points, haversine_km, in_bounding_box, midpoint,
)
from geology_seismic_analyzer.magnitude import (
    amplitude_ratio, average_slip_m, body_wave_magnitude, energy_joules,
    energy_ratio, equivalent_magnitude, local_magnitude, magnitude_class,
    mmi_from_magnitude_distance, mmi_label, moment_magnitude, rupture_length_km,
    seismic_moment_nm, surface_wave_magnitude,
)
from geology_seismic_analyzer.validation import parse_datetime, require_range
from geology_seismic_analyzer.errors import ValidationError


class TestGeo(unittest.TestCase):
    def test_haversine_known(self):
        # One degree of latitude is about 111.19 km.
        self.assertAlmostEqual(haversine_km(0, 0, 1, 0), 111.195, delta=0.05)

    def test_haversine_zero_and_antipode(self):
        self.assertEqual(haversine_km(10, 20, 10, 20), 0.0)
        self.assertAlmostEqual(haversine_km(0, 0, 0, 180), math.pi * 6371.0088, delta=1)

    def test_bearing_cardinal(self):
        self.assertAlmostEqual(bearing_deg(0, 0, 1, 0), 0, delta=0.01)
        self.assertAlmostEqual(bearing_deg(0, 0, 0, 1), 90, delta=0.01)
        self.assertEqual(compass_direction(90), "E")
        self.assertEqual(compass_direction(359), "N")

    def test_destination_round_trip(self):
        lat, lon = destination_point(35, 140, 45, 100)
        self.assertAlmostEqual(haversine_km(35, 140, lat, lon), 100, delta=0.5)

    def test_midpoint(self):
        self.assertEqual(midpoint(0, 0, 0, 2), (0.0, 1.0))

    def test_bounding_box(self):
        box = bounding_box(35, 140, 100)
        self.assertTrue(in_bounding_box(35, 140, box))
        self.assertFalse(in_bounding_box(40, 140, box))

    def test_centroid_antimeridian(self):
        lat, lon = centroid([(0, 179), (0, -179)])
        self.assertAlmostEqual(abs(lon), 180, delta=0.01)

    def test_grid_points(self):
        pts = grid_points(0, 1, 0, 1, 0.5)
        self.assertEqual(len(pts), 9)

    def test_invalid_latitude(self):
        with self.assertRaises(ValidationError):
            haversine_km(91, 0, 0, 0)


class TestMagnitude(unittest.TestCase):
    def test_moment_round_trip(self):
        self.assertAlmostEqual(moment_magnitude(seismic_moment_nm(6.5)), 6.5, places=9)

    def test_energy_increases(self):
        self.assertGreater(energy_joules(6), energy_joules(5))
        self.assertAlmostEqual(energy_ratio(6, 5), 31.62, delta=0.1)
        self.assertAlmostEqual(amplitude_ratio(6, 5), 10)

    def test_local_magnitude(self):
        self.assertGreater(local_magnitude(10, 100), local_magnitude(1, 100))

    def test_body_and_surface_wave(self):
        self.assertIsInstance(body_wave_magnitude(10, 1.0, 30), float)
        self.assertGreater(surface_wave_magnitude(100, 30), surface_wave_magnitude(10, 30))

    def test_classes(self):
        self.assertEqual(magnitude_class(1.5), "micro")
        self.assertEqual(magnitude_class(5.5), "moderate")
        self.assertEqual(magnitude_class(7.5), "major")
        self.assertEqual(magnitude_class(9.2), "great")

    def test_mmi_decays_with_distance(self):
        self.assertGreater(mmi_from_magnitude_distance(7, 10),
                           mmi_from_magnitude_distance(7, 500))
        self.assertIn("strong", mmi_label(6))

    def test_rupture_and_slip(self):
        self.assertGreater(rupture_length_km(8), rupture_length_km(6))
        self.assertGreater(average_slip_m(7), 0)

    def test_equivalent_magnitude(self):
        self.assertAlmostEqual(equivalent_magnitude([5.0]), 5.0, places=6)
        self.assertGreater(equivalent_magnitude([5.0, 5.0]), 5.0)

    def test_validation_helpers(self):
        self.assertEqual(parse_datetime("2026-01-01T00:00:00Z").year, 2026)
        with self.assertRaises(ValidationError):
            require_range(5, "x", 0, 4)


if __name__ == "__main__":
    unittest.main()
