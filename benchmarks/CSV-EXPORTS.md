# Excel CSV exports

The export_csv.py script converts native benchmark JSON and LLVM-MCA JSON into CSV files that can be opened in Excel. It uses only the Python standard library and writes UTF-8 with a BOM so Excel can recognize the text encoding.

## Native benchmark CSVs

The native benchmark workflow exports three files in the same Actions artifact as the source JSON:

- **native-summary.csv**: one row per architecture, compiler, test case, and implementation. It includes the median, minimum, median absolute deviation (MAD), sample count, compiler flags, and runner/host metadata.
- **native-samples.csv**: one row per individual timed sample. Use this to inspect variation or build error bars.
- **native-relative.csv**: normalized median time for charting. The baseline is 100%; a value below 100% is faster than the baseline, while a value above 100% is slower.

The relative-time baselines are TC01 loop, TC02 aos, TC03 range-for, and TC05 switch. The time_reduction_percent column is 100 - relative_time_percent; positive means a reduction in time.

Native CSVs are uploaded with the original architecture-specific JSON and retained for 90 days. They are not committed because their values depend on the runner and the particular execution.

## LLVM-MCA CSVs

The assembly/MCA regeneration workflow produces:

- **mca-summary.csv**: one row per experiment, compiler, architecture, optimization level, and code region. It includes the target CPU model, total cycles, iterations, cycles per iteration, instruction/uOp counts, IPC, and dispatch width.
- **mca-relative.csv**: cycles-per-iteration normalized against the corresponding baseline implementation (100%). It is grouped separately by compiler, architecture, optimization level, and CPU model.

MCA relative-time baselines use the same logical choices as the native export: TC01 loop, TC02 aos, TC03 range-for, and TC05 switch. The TC03 experiment directory is named `tc03-span-range-for`; the exporter removes the `tc03-span-` prefix for the `variant` column, so its baseline label is `range-for`, matching the native export.

MCA outputs are derived from the committed experiments/*/mca/json/*.json files and are committed under exports/ when the regeneration workflow completes.

## Commands

Export native benchmark results (repeat --input to combine architecture JSON files):

    python3 benchmarks/export_csv.py native \
      --input benchmark-results/x86_64.json \
      --input benchmark-results/aarch64.json \
      --output-dir benchmark-results/csv

Export all generated MCA JSON files:

    python3 benchmarks/export_csv.py mca \
      --experiments-dir experiments \
      --output-dir exports

Run exporter tests:

    python3 -m unittest discover -s benchmarks -p 'test_export_csv.py' -v
