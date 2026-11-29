# Excel CSV exports

\`export_csv.py\` converts the benchmark JSON files and LLVM-MCA JSON files into CSV files that can be opened in Excel. It uses only the Python standard library and writes UTF-8 with a BOM so Excel can recognize the text encoding.

## Native benchmark CSVs

The native benchmark workflow exports three files beside the JSON artifact:

- \`native-summary.csv\`: one row per architecture, compiler, test case, and implementation. It includes the median, minimum, median absolute deviation (MAD), sample count, compiler flags, and runner/host metadata.
- \`native-samples.csv\`: one row per individual timed sample. Use this to inspect variation or build error bars.
- \`native-relative.csv\`: normalized median time for charting. The baseline is 100%; a value below 100% is faster than the baseline, while a value above 100% is slower.

The relative-time baselines are TC01 \`loop\`, TC02 \`aos\`, TC03 \`range-for\`, and TC05 \`switch\`. The \`time_reduction_percent\` column is \`100 - relative_time_percent\`; positive means a reduction in time.

Native CSVs are uploaded in the same 90-day Actions artifact as the original architecture-specific JSON. They are not committed because their values depend on the runner and the particular execution.

## LLVM-MCA CSVs

The assembly/MCA regeneration workflow produces:

- \`mca-summary.csv\`: one row per experiment, compiler, architecture, optimization level, and code region. It includes the target CPU model, total cycles, iterations, cycles per iteration, instruction/uOp counts, IPC, and dispatch width.
- \`mca-relative.csv\`: cycles-per-iteration normalized against the corresponding baseline implementation (100%). It is grouped separately by compiler, architecture, optimization level, and CPU model.

MCA relative-time baselines use the same logical choices as the native export: TC01 \`loop\`, TC02 \`aos\`, TC03 \`span-range-for\`, and TC05 \`switch\`. Note that the MCA TC03 variant's experiment name is \`span-range-for\`, whereas the native suite label is \`range-for\`.

MCA outputs are derived from the committed \`experiments/*/mca/json/*.json\` files and are committed under \`exports/\` when the regeneration workflow completes.

## Commands

Export native benchmark results (repeat \`--input\` to combine architecture JSON files):

\`\`\`sh
python3 benchmarks/export_csv.py native \\
  --input benchmark-results/x86_64.json \\
  --input benchmark-results/aarch64.json \\
  --output-dir benchmark-results/csv
\`\`\`

Export all generated MCA JSON files:

\`\`\`sh
python3 benchmarks/export_csv.py mca \\
  --experiments-dir experiments \\
  --output-dir exports
\`\`\`

Run exporter tests:

\`\`\`sh
python3 -m unittest discover -s benchmarks -p 'test_export_csv.py' -v
\`\`\`
