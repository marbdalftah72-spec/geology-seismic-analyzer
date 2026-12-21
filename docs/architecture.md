# Architecture

## Design goals

1. **Zero dependencies.** Everything runs on the Python standard library,
   so the toolkit works in restricted environments and never breaks because
   an upstream package changed.
2. **Subsystem modules with narrow contracts.** Each module owns one concern
   and exposes plain functions or small classes; cross-module calls go
   through documented helpers, never through shared mutable state.
3. **Validation at the boundary.** Models validate on construction, file
   parsers raise `FormatError`, and numeric helpers validate ranges. Bad
   data fails loudly at entry instead of corrupting later analysis.
4. **Deterministic simulation.** All synthetic data comes from seeded
   `random.Random` instances, so demos and tests are reproducible.

## Layers

```
            CLI (cli.py)          API facade (api.py)
                  \                    /
                   v                  v
   reporting   visualization   alerts   hazard   simulation
        \           |            |        |         /
         v          v            v        v        v
   catalog  io_formats  persistence  location  detection
        \        |           |          |        /
         v       v           v          v       v
     models  validation  geo  magnitude  waveform  geology
                          \      |       /
                           errors.py
```

- **Foundation:** `errors`, `validation`, `models`, `geo`, `magnitude`,
  `waveform`, `geology` — no dependencies on higher layers.
- **Domain services:** `catalog`, `detection`, `location`, `hazard`,
  `alerts`, `simulation`.
- **Adapters:** `io_formats` (JSON/CSV/GeoJSON/XML), `persistence` (SQLite),
  `reporting`, `visualization`.
- **Interfaces:** `api.SeismicAPI` (in-process, JSON-friendly dicts) and
  `cli.main` (argparse subcommands). Both are thin: they translate input,
  call services, and format output.

## Data flow examples

**Catalog analysis:** file → `io_formats.load_events` → `EventCatalog` →
`statistics()` / `b_value()` → `reporting.catalog_report_markdown`.

**Waveform picking:** samples → `Waveform` → `detection.detect_onsets`
(STA/LTA over `waveform.sta_lta`) → `PhasePick` records →
`location.locate_event` grid search → `LocationResult` + residuals.

**Hazard screening:** `SeismicEvent` + site coordinates →
`hazard.assess_site` (distance via `geo`, PGA/PGV, MMI via `magnitude`,
risk scoring) → `reporting.hazard_report_markdown`.

**Persistence:** `SeismicAPI(store_path=...)` mirrors every create/delete
into SQLite and reloads events and stations on startup, so the in-memory
catalog and the durable store stay in sync.

## Error handling

All domain errors derive from `SeismicError`: `ValidationError`,
`NotFoundError`, `DuplicateError`, `LocationError`, `FormatError`,
`StoreError`. The CLI catches these (plus `ValueError`/`OSError`), prints
`error: ...` to stderr and exits with status 2.

## Performance notes

- Spectra use an iterative radix-2 FFT when the window length is a power of
  two; arbitrary lengths fall back to a direct DFT capped at 16,384 samples.
- Hypocenter location solves origin time analytically at each grid node and
  refines the grid three times, so a few thousand node evaluations suffice.
- Catalog operations are linear scans with sorting where needed — appropriate
  for catalogs up to roughly 100k events in memory; SQLite handles durable
  storage and indexed magnitude/time queries.
