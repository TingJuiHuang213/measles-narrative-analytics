# Past-only retrospective signal diagnostics

Exploratory weekly threshold comparison, causal trailing smoothing, robust rolling baseline, OR/AND combination, outcome censoring, and sensitivity analysis. The code is not an operational or prospectively validated early-warning system. It assumes a fixed 101-week aligned input and CDC-defined historical wave basins; retrospective input availability and revisions must be independently addressed.

Run from this directory with Python and numpy/pandas, supplying approved `inputs/extended_weekly_aligned.csv` and `inputs/cdc_wave_basins.csv` from the internal research package. `python analyze_signals.py` generates derived diagnostics in `results/`; `python -m unittest -v test_signals.py` checks both synthetic and supplied data. Input data required for data-dependent tests are deliberately not published here pending redistribution authorization. No private post data, credentials, report or unpublished numerical output is included.
