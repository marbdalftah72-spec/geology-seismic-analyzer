# Science notes: formulas, assumptions and limits

This project implements standard textbook relations. They are suitable for
analysis, teaching and screening — not for operational warning or
site-specific engineering design.

## Magnitude, moment and energy

- Seismic moment: `log10 M0 (N·m) = 1.5 Mw + 9.1`; inverted for Mw.
- Radiated energy: `log10 E (J) = 1.5 M + 4.8`. One magnitude unit is
  ~31.6× the energy and 10× the amplitude.
- Local magnitude uses a Richter-style amplitude/distance correction;
  body- and surface-wave magnitudes use simplified distance terms.
- Rupture length/area use Wells & Coppersmith-style scaling; average slip
  follows from `M0 = rigidity × area × slip` with rigidity 30 GPa.

## Catalog statistics

- The Gutenberg–Richter law `log10 N = a - bM` is fit with the Aki
  maximum-likelihood estimator `b = log10(e) / (mean(M) - Mc)` for events at
  or above the completeness magnitude `Mc`. Synthetic catalogs are sampled
  with b = 1.0, so recovered values near 1.0 validate the estimator.
- Aftershock timing in simulations follows an Omori–Utsu decay
  `n(t) = K / (t + c)^p`; Bath's law places the largest aftershock about
  1.2 magnitude units below the mainshock.

## Waveforms and picking

- STA/LTA compares short- and long-window mean-square amplitudes; onsets are
  declared above a configurable ratio after the LTA warm-up window.
- AIC refinement relocates a pick to the minimum of the Akaike Information
  Criterion of the surrounding variance split.
- Synthetic seismograms combine Gaussian noise with exponentially decaying
  sinusoidal P (6 Hz, smaller) and S (2.5 Hz, larger) wave trains.
- Spectra use a radix-2 FFT for power-of-two windows and a direct DFT
  otherwise.

## Location

- Spherical Earth (R = 6371.0088 km), constant P velocity (default 6 km/s),
  straight-ray hypocentral distance `sqrt(epicentral² + depth²)`.
- Grid search over latitude/longitude/depth with the origin time solved
  analytically as the mean of `arrival - travel time`; three refinement
  rounds narrow the grid. Residual RMS and azimuthal gap report quality.
- Real location needs a 3-D velocity model, station corrections and phase
  weighting; treat results as first-order estimates.

## Geology and site response

- Rock Vp/Vs/density values are representative textbook ranges.
- Vs30 is the travel-time average shear velocity over the top 30 m;
  site classes follow the NEHRP A–E thresholds (A > 1500 m/s … E < 180 m/s).
- Liquefaction screening combines soil type, water-table depth and PGA into
  a 0–1 heuristic score.

## Hazard screening

- PGA follows an illustrative ground-motion model: magnitude growth,
  logarithmic distance decay, and Vs30 site amplification, clipped to
  [0.0001, 2.5] g. PGV is derived proportionally.
- MMI is estimated from magnitude and hypocentral distance with saturation
  at I and XII.
- Damage probability is logistic in log-PGA and building vulnerability;
  risk combines damage with a logarithmic population-exposure factor.
- Exceedance probability assumes a Poisson process:
  `P = 1 - exp(-rate × years)`; return period is `1 / rate`.
- Tsunami screening only flags combinations of offshore location, large
  magnitude and shallow depth. Real assessment requires fault mechanism,
  bathymetry and sea-level observations.
