import json
import tempfile
import unittest
from pathlib import Path

from geology_seismic_analyzer import SeismicAPI
from geology_seismic_analyzer.alerts import (
    AlertRule, classify_alert, deduplicate_alerts, evaluate_rules, filter_alerts,
)
from geology_seismic_analyzer.cli import main as cli_main
from geology_seismic_analyzer.errors import FormatError
from geology_seismic_analyzer.hazard import (
    annual_rate_from_probability, assess_site, hazard_zone, pga_g,
    poisson_probability, return_period_years, risk_score, site_amplification,
    tsunami_potential,
)
from geology_seismic_analyzer.io_formats import (
    dump_events, load_events, stations_from_csv, stations_to_csv,
    waveform_from_csv, waveform_to_csv,
)
from geology_seismic_analyzer.models import SeismicEvent, Station
from geology_seismic_analyzer.persistence import SeismicStore
from geology_seismic_analyzer.reporting import (
    catalog_report_html, catalog_report_markdown, event_report_markdown, report_json,
)
from geology_seismic_analyzer.simulation import generate_catalog
from geology_seismic_analyzer.visualization import (
    ascii_histogram, ascii_map, ascii_waveform, svg_event_map, svg_line_chart,
)
from geology_seismic_analyzer.waveform import generate_synthetic


def sample_event(mag=6.5, depth=15):
    return SeismicEvent("EV1", "2026-01-01T00:00:00Z", 35.0, 140.0, depth, mag,
                        region="Honshu", tags=("test",))


class TestHazardAlerts(unittest.TestCase):
    def test_pga_decay_and_soil(self):
        self.assertGreater(pga_g(7, 20), pga_g(7, 200))
        self.assertGreater(pga_g(6, 50, vs30_m_s=180), pga_g(6, 50, vs30_m_s=1500))
        self.assertGreater(site_amplification(180), site_amplification(1500))

    def test_hazard_zone_and_risk(self):
        self.assertEqual(hazard_zone(0.01)["zone"], "I")
        self.assertEqual(hazard_zone(0.5)["zone"], "V")
        self.assertGreater(risk_score(0.4, 5000)["score"], risk_score(0.01, 10)["score"])

    def test_assess_site(self):
        result = assess_site(sample_event(), 35.5, 140.5)
        self.assertGreater(result["pga_g"], 0)
        self.assertGreater(result["hypocentral_km"], result["epicentral_km"])

    def test_probability(self):
        p = poisson_probability(0.01, 50)
        self.assertTrue(0 < p < 1)
        self.assertAlmostEqual(return_period_years(0.01), 100)
        self.assertAlmostEqual(annual_rate_from_probability(p, 50), 0.01, places=6)

    def test_tsunami_screening(self):
        self.assertEqual(tsunami_potential(sample_event(7.5, 20), True)["level"], "high")
        self.assertEqual(tsunami_potential(sample_event(5.0, 200), False)["level"], "low")

    def test_alert_levels_and_rules(self):
        self.assertEqual(classify_alert(sample_event(7.5, 10), 5000).level, "red")
        self.assertEqual(classify_alert(sample_event(3.0, 100)).level, "green")
        rules = [AlertRule("big", 6.0), AlertRule("honshu", 5.0, region_contains="hon")]
        self.assertEqual(evaluate_rules(sample_event(), rules), ["big", "honshu"])
        alerts = [classify_alert(sample_event(7.5, 10)), classify_alert(sample_event(3.0, 100))]
        self.assertEqual(len(filter_alerts(alerts, "orange")), 1)
        self.assertEqual(len(deduplicate_alerts(alerts)), 1)  # same event id


class TestIOAndPersistence(unittest.TestCase):
    def test_round_trips_all_formats(self):
        events = generate_catalog(12, seed=6).all()
        for fmt in ("json", "csv", "geojson", "xml"):
            loaded = load_events(dump_events(events, fmt), fmt)
            self.assertEqual(len(loaded), 12, fmt)
            self.assertEqual(loaded.all()[0].event_id, events[0].event_id, fmt)

    def test_bad_format(self):
        with self.assertRaises(FormatError):
            load_events("{not json", "json")
        with self.assertRaises(FormatError):
            dump_events([], "yaml")

    def test_station_and_waveform_csv(self):
        stations = [Station("AAA", "Alpha", 35, 140)]
        self.assertEqual(stations_from_csv(stations_to_csv(stations))[0].code, "AAA")
        wave = generate_synthetic(duration_s=2, p_arrival_s=0.5, s_arrival_s=1.0)
        restored = waveform_from_csv(waveform_to_csv(wave))
        self.assertEqual(len(restored.samples), len(wave.samples))
        self.assertAlmostEqual(restored.sampling_rate_hz, 100, delta=1)

    def test_sqlite_store(self):
        with SeismicStore(":memory:") as store:
            store.add_event(sample_event())
            store.add_station(Station("AAA", "Alpha", 35, 140))
            self.assertEqual(store.count_events(), 1)
            self.assertEqual(store.get_event("EV1").magnitude, 6.5)
            self.assertEqual(len(store.query_events(min_magnitude=6)), 1)
            self.assertEqual(store.summary()["stations"], 1)
            store.delete_event("EV1")
            self.assertEqual(store.count_events(), 0)


class TestReportsVizApiCli(unittest.TestCase):
    def test_reports(self):
        catalog = generate_catalog(30, seed=8)
        md = catalog_report_markdown(catalog)
        self.assertIn("Seismic Catalog Report", md)
        self.assertIn("<html", catalog_report_html(catalog))
        self.assertIn("EV1", event_report_markdown(sample_event()))
        self.assertEqual(json.loads(report_json(catalog))["statistics"]["count"], 30)

    def test_visualization(self):
        wave = generate_synthetic(seed=2)
        self.assertIn("*", ascii_waveform(wave))
        self.assertIn("#", ascii_histogram([1, 2, 2, 3, 5, 8]))
        self.assertIn("o", ascii_map(generate_catalog(20, seed=2).all()).lower())
        self.assertIn("<svg", svg_line_chart([1, 3, 2, 5], title="Demo"))
        self.assertIn("<circle", svg_event_map(generate_catalog(5, seed=2).all()))

    def test_api_workflow(self):
        api = SeismicAPI()
        created = api.create_event(event_id="A1", origin_time="2026-01-01T00:00:00Z",
                                   latitude=35, longitude=140, depth_km=20,
                                   magnitude=6.2, region="Honshu")
        self.assertEqual(created["magnitude_class"], "strong")
        api.register_station(code="AAA", name="Alpha", latitude=35.2, longitude=140.2)
        self.assertEqual(api.health()["events"], 1)
        self.assertEqual(len(api.search_region(35, 140, 100)), 1)
        self.assertGreater(api.hazard_assessment("A1", 35.5, 140.5)["pga_g"], 0)
        self.assertIn(api.alert_for("A1")["level"], ("yellow", "orange", "red"))
        self.assertIn("A1", api.export_events("json"))
        self.assertIn("#", api.report("markdown"))
        api.delete_event("A1")
        self.assertEqual(api.health()["events"], 0)

    def test_api_synthetic_and_waveform(self):
        api = SeismicAPI()
        stats = api.load_synthetic_catalog(n=40, seed=3)
        self.assertEqual(stats["count"], 40)
        result = api.analyze_waveform(generate_synthetic(magnitude=6, seed=4).samples)
        self.assertIn("summary", result)
        self.assertEqual(api.site_info([30], [760])["class"], "B")
        self.assertEqual(api.rock("basalt")["type"], "igneous")
        self.assertGreater(api.sp_distance(8)["distance_km"], 0)

    def test_api_persistence_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "seismic.db")
            api = SeismicAPI(store_path=path)
            api.create_event(event_id="P1", origin_time="2026-01-01T00:00:00Z",
                             latitude=0, longitude=0, depth_km=10, magnitude=5,
                             region="Test region")
            api.close()
            reopened = SeismicAPI(store_path=path)
            self.assertEqual(reopened.health()["events"], 1)
            reopened.close()

    def test_cli_commands(self):
        self.assertEqual(cli_main(["--version"]), 0)
        self.assertEqual(cli_main(["magnitude", "6.5"]), 0)
        self.assertEqual(cli_main(["distance", "35", "140", "36", "141"]), 0)
        self.assertEqual(cli_main(["waveform", "--magnitude", "6"]), 0)
        self.assertEqual(cli_main(["hazard"]), 0)
        self.assertEqual(cli_main(["magnitude", "99"]), 2)
        with tempfile.TemporaryDirectory() as tmp:
            out = str(Path(tmp) / "catalog.json")
            self.assertEqual(cli_main(["generate", "--events", "10", "--output", out]), 0)
            self.assertEqual(cli_main(["stats", out]), 0)
            self.assertEqual(cli_main(["report", out]), 0)


if __name__ == "__main__":
    unittest.main()
