import math
import unittest

from geology_seismic_analyzer.detection import (
    associate_detections, detect_onsets, first_onset, make_pick,
    quality_grade, refine_pick_aic, threshold_pick,
)
from geology_seismic_analyzer.waveform import (
    Waveform, band_energy_ratio, detrend, dominant_frequency, envelope,
    generate_synthetic, moving_average, normalize, peak, remove_mean, rms,
    signal_to_noise, spectrogram, sta_lta, taper, waveform_summary,
    zero_crossing_rate,
)


class TestWaveform(unittest.TestCase):
    def test_basic_stats(self):
        self.assertAlmostEqual(rms([3, 4]), math.sqrt(12.5))
        self.assertEqual(peak([-2, 1]), 2)
        self.assertEqual(remove_mean([1, 2, 3]), [-1.0, 0.0, 1.0])

    def test_detrend_removes_line(self):
        out = detrend([1, 3, 5, 7, 9])
        self.assertTrue(all(abs(x) < 1e-9 for x in out))

    def test_moving_average_and_normalize(self):
        self.assertEqual(moving_average([1, 2, 3], 3), [1.0, 1.5, 2.0])
        self.assertEqual(max(normalize([2, -4])), 0.5)

    def test_taper_ends(self):
        out = taper([1.0] * 100, 0.1)
        self.assertEqual(out[0], 0.0)
        self.assertAlmostEqual(out[50], 1.0)

    def test_envelope_positive(self):
        self.assertTrue(all(x >= 0 for x in envelope([1, -2, 3, -4])))

    def test_sta_lta_shape_and_validation(self):
        self.assertEqual(len(sta_lta([0.1] * 100, 5, 20)), 100)
        with self.assertRaises(ValueError):
            sta_lta([1, 2, 3], 5, 5)

    def test_dominant_frequency_sine(self):
        sr = 100
        samples = [math.sin(2 * math.pi * 5 * i / sr) for i in range(200)]
        freq, _ = dominant_frequency(samples, sr)
        self.assertAlmostEqual(freq, 5.0, delta=0.6)

    def test_band_energy_and_zcr(self):
        sr = 100
        samples = [math.sin(2 * math.pi * 5 * i / sr) for i in range(200)]
        self.assertGreater(band_energy_ratio(samples, sr, 4, 6), 0.8)
        self.assertGreater(zero_crossing_rate(samples), 0)

    def test_snr_and_spectrogram(self):
        self.assertAlmostEqual(signal_to_noise([2, -2], [1, -1]), 2.0)
        frames = spectrogram([0.1] * 512, 100, window=128, hop=64)
        self.assertGreater(len(frames), 3)

    def test_synthetic_waveform(self):
        wave = generate_synthetic(magnitude=6.0, seed=1)
        self.assertEqual(len(wave.samples), 3000)
        self.assertGreater(peak(wave.samples[900:]), peak(wave.samples[:400]))
        summary = waveform_summary(wave)
        self.assertEqual(summary["samples"], 3000)

    def test_slice(self):
        wave = Waveform([0.0] * 1000, 100.0)
        self.assertEqual(len(wave.slice_seconds(1, 3).samples), 200)


class TestDetection(unittest.TestCase):
    def test_detect_onset_near_p(self):
        wave = generate_synthetic(p_arrival_s=5.0, s_arrival_s=9.0, magnitude=6.0, seed=5)
        det = first_onset(wave, threshold=3.0)
        self.assertIsNotNone(det)
        self.assertGreaterEqual(det.time_s, 4.0)
        self.assertLess(det.time_s, 10.0)

    def test_threshold_pick(self):
        wave = generate_synthetic(seed=5)
        self.assertIsNotNone(threshold_pick(wave, 0.5))

    def test_refine_pick_within_window(self):
        wave = generate_synthetic(seed=5)
        idx = refine_pick_aic(wave, 500, window=100)
        self.assertTrue(400 <= idx <= 600)

    def test_make_pick_and_quality(self):
        wave = generate_synthetic(magnitude=6.0, seed=5)
        det = detect_onsets(wave, threshold=3.0)[0]
        pick = make_pick(wave, det)
        self.assertEqual(pick.phase, "P")
        self.assertEqual(quality_grade(20, 8), "A")
        self.assertEqual(quality_grade(0.5, 1), "D")

    def test_associate(self):
        wave = generate_synthetic(magnitude=6.0, seed=5)
        dets = detect_onsets(wave, threshold=3.0)
        groups = associate_detections({"A": dets, "B": dets}, max_spread_s=30)
        self.assertGreaterEqual(groups[0]["count"], 1)


if __name__ == "__main__":
    unittest.main()
