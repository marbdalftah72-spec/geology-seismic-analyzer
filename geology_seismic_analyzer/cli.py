"""Command-line interface: python -m geology_seismic_analyzer <command>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import SeismicAPI
from .detection import detect_onsets
from .errors import SeismicError
from .hazard import assess_site
from .io_formats import dump_events, load_events
from .magnitude import energy_joules, magnitude_class, seismic_moment_nm
from .reporting import catalog_report_markdown, hazard_report_markdown
from .simulation import generate_catalog
from .visualization import ascii_histogram, ascii_map, ascii_waveform, svg_event_map
from .waveform import generate_synthetic, waveform_summary


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="geology-seismic-analyzer",
                                     description="Geology Seismic Analyzer")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    demo = sub.add_parser("demo", help="run an end-to-end synthetic demo")
    demo.add_argument("--events", type=int, default=120)
    demo.add_argument("--seed", type=int, default=42)

    mag = sub.add_parser("magnitude", help="magnitude / energy / moment info")
    mag.add_argument("value", type=float)

    dist = sub.add_parser("distance", help="distance and bearing between two points")
    for name in ("lat1", "lon1", "lat2", "lon2"):
        dist.add_argument(name, type=float)

    gen = sub.add_parser("generate", help="generate a synthetic catalog file")
    gen.add_argument("--events", type=int, default=100)
    gen.add_argument("--seed", type=int, default=42)
    gen.add_argument("--format", choices=["json", "csv", "geojson", "xml"], default="json")
    gen.add_argument("--output", required=True)

    stats = sub.add_parser("stats", help="statistics for a catalog file")
    stats.add_argument("file")
    stats.add_argument("--format", choices=["json", "csv", "geojson", "xml"], default=None)

    report = sub.add_parser("report", help="Markdown report for a catalog file")
    report.add_argument("file")
    report.add_argument("--format", choices=["json", "csv", "geojson", "xml"], default=None)
    report.add_argument("--output", default=None)

    wave = sub.add_parser("waveform", help="synthetic waveform analysis")
    wave.add_argument("--magnitude", type=float, default=5.5)
    wave.add_argument("--seed", type=int, default=42)
    wave.add_argument("--ascii", action="store_true", help="also draw the waveform")

    hazard = sub.add_parser("hazard", help="hazard at a site for a synthetic scenario event")
    hazard.add_argument("--magnitude", type=float, default=6.5)
    hazard.add_argument("--depth-km", type=float, default=15.0)
    hazard.add_argument("--event-lat", type=float, default=35.0)
    hazard.add_argument("--event-lon", type=float, default=140.0)
    hazard.add_argument("--site-lat", type=float, default=35.5)
    hazard.add_argument("--site-lon", type=float, default=140.5)
    hazard.add_argument("--vs30", type=float, default=360.0)
    hazard.add_argument("--population-density", type=float, default=500.0)

    bval = sub.add_parser("bvalue", help="Gutenberg-Richter b-value of a synthetic catalog")
    bval.add_argument("--events", type=int, default=500)
    bval.add_argument("--seed", type=int, default=42)
    bval.add_argument("--completeness", type=float, default=3.0)

    svg = sub.add_parser("map-svg", help="write an SVG event map from a synthetic catalog")
    svg.add_argument("--events", type=int, default=100)
    svg.add_argument("--seed", type=int, default=42)
    svg.add_argument("--output", required=True)
    return parser


def _load_catalog(path: str, fmt: str | None):
    p = Path(path)
    return load_events(p.read_text(encoding="utf-8"),
                       fmt or p.suffix.lstrip(".").lower() or "json")


def main(argv: list[str] | None = None) -> int:
    from . import __version__
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        print(__version__); return 0
    if not args.command:
        parser.print_help(); return 0
    try:
        if args.command == "demo":
            api = SeismicAPI()
            stats = api.load_synthetic_catalog(n=args.events, seed=args.seed)
            largest = api.catalog.largest(1)[0]
            print(catalog_report_markdown(api.catalog))
            print("Largest-event alert:", json.dumps(api.alert_for(largest.event_id), indent=2))
            print("Catalog size:", stats["count"])
        elif args.command == "magnitude":
            _print_json({"magnitude": args.value, "class": magnitude_class(args.value),
                         "energy_joules": energy_joules(args.value),
                         "seismic_moment_nm": seismic_moment_nm(args.value)})
        elif args.command == "distance":
            _print_json(SeismicAPI().distance(args.lat1, args.lon1, args.lat2, args.lon2))
        elif args.command == "generate":
            catalog = generate_catalog(n=args.events, seed=args.seed)
            out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(dump_events(catalog.all(), args.format), encoding="utf-8")
            print(f"Wrote {len(catalog)} events to {out}")
        elif args.command == "stats":
            _print_json(_load_catalog(args.file, args.format).statistics())
        elif args.command == "report":
            text = catalog_report_markdown(_load_catalog(args.file, args.format))
            if args.output:
                Path(args.output).write_text(text, encoding="utf-8")
                print(f"Wrote report to {args.output}")
            else:
                print(text)
        elif args.command == "waveform":
            wave = generate_synthetic(magnitude=args.magnitude, seed=args.seed)
            detections = detect_onsets(wave)
            _print_json({"summary": waveform_summary(wave),
                         "detections": [{"time_s": d.time_s, "ratio": d.ratio}
                                        for d in detections]})
            if args.ascii:
                print(ascii_waveform(wave))
        elif args.command == "hazard":
            from .models import SeismicEvent
            event = SeismicEvent("SCENARIO", "2026-01-01T00:00:00Z", args.event_lat,
                                 args.event_lon, args.depth_km, args.magnitude,
                                 region="Scenario region")
            assessment = assess_site(event, args.site_lat, args.site_lon,
                                     vs30_m_s=args.vs30,
                                     population_density=args.population_density)
            print(hazard_report_markdown(assessment))
        elif args.command == "bvalue":
            catalog = generate_catalog(n=args.events, seed=args.seed)
            _print_json(catalog.b_value(args.completeness))
            print(ascii_histogram([e.magnitude for e in catalog.all()]))
            print(ascii_map(catalog.all()))
        elif args.command == "map-svg":
            catalog = generate_catalog(n=args.events, seed=args.seed)
            out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(svg_event_map(catalog.all()), encoding="utf-8")
            print(f"Wrote SVG map of {len(catalog)} events to {out}")
    except (SeismicError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
