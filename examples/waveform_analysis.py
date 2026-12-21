"""Synthetic waveform generation, picking and ASCII rendering.

Run from the project root:  python3 examples/waveform_analysis.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geology_seismic_analyzer.detection import detect_onsets
from geology_seismic_analyzer.visualization import ascii_waveform
from geology_seismic_analyzer.waveform import generate_synthetic, waveform_summary


def main() -> None:
    wave = generate_synthetic(duration_s=30, p_arrival_s=5.0, s_arrival_s=9.0,
                              magnitude=6.0, seed=5)
    print(json.dumps(waveform_summary(wave), indent=2))
    print("STA/LTA detections:")
    for det in detect_onsets(wave, threshold=3.0):
        print(f"  t={det.time_s:.2f}s ratio={det.ratio:.1f} amplitude={det.amplitude:.3f}")
    print(ascii_waveform(wave))


if __name__ == "__main__":
    main()
