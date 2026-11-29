# CGX benchmark cases

These cases compare equivalent workloads using different C++ implementations. Each `experiments/<variant>/source.cpp` contains exactly one `CGX-MCA-BEGIN` / `CGX-MCA-END` region, so the existing CGX assembly generator and analyzer can treat every variant as an independent experiment.

## Static analysis cases

| Case | Variants | Question |
|---|---|---|
| TC-01: 4x4 matrix multiplication | `tc01-matrix-loop`, `tc01-matrix-unrolled` | Does manual unrolling produce code different from the compiler's optimized loop? |
| TC-02: collider layout | `tc02-collider-aos`, `tc02-collider-soa` | How does AoS vs SoA change loads, vectorization, and instruction scheduling for the same sphere test? |
| TC-03: sequential access | `tc03-span-range-for`, `tc03-span-index`, `tc03-span-pointer`, `tc03-vector-at` | Which abstractions survive optimization, and does `vector::at()` retain a bounds check? |
| TC-05: runtime dispatch | `tc05-virtual`, `tc05-switch`, `tc05-variant` | How do virtual dispatch, a tag switch, and `std::visit` lower? |

The variants preserve the same logical calculations within each case. TC-05 deliberately compares realistic representations: the virtual form uses a pointer list to separately stored derived objects, while the switch and variant forms store tagged values inline. Therefore its result is a comparison of the complete representation-plus-dispatch choices, not an isolated measurement of the call instruction alone. For TC-05, the MCA marker surrounds the dispatch loop; the virtual callee bodies are outside that region, but the indirect call instruction remains inside it. CGX invokes LLVM-MCA with `--call-latency=0` because LLVM-MCA's default 100-cycle call latency is an arbitrary fallback, not a model of a real function call. This removes that artificial dependency delay, but the callee body and real call/return cost are still not modeled. The resulting TC-05 MCA data is an optimistic caller-side estimate, not an end-to-end virtual-call estimate; use the native benchmark for the latter. The same override applies to calls that might appear in checked-access code such as `std::vector::at()`. LLVM-MCA still treats the marked instruction sequence as a straight microbenchmark rather than following branch paths, so any cold exception-path instructions that remain inside a marked region can still affect its static result.

## Native runtime measurement

`python3 benchmarks/run.py` builds each suite with the native compiler, then runs the benchmark executable on the same machine. It defaults to both `g++` and `clang++`. Native target flags are used only when the selected compiler accepts them (`-march=native` on x86-64/RISC-V and `-mcpu=native` on AArch64); otherwise the compiler default target is retained and the selected flags are recorded. These host-specific runtime binaries are distinct from the fixed CPU-tier assembly/MCA targets, so do not compare their wall-clock numbers directly with llvm-mca cycle estimates.

Each executable:

- creates deterministic runtime input data;
- checks that all variants produce equivalent results before timing;
- performs warm-up batches;
- takes nine 60 ms samples per variant, rotating variant order between rounds;
- reports median, minimum, median absolute deviation (MAD), and individual samples in ns per kernel call.

The Python runner records the CPU model exposed by the OS, architecture, virtualization indicator, OS/kernel, CPU affinity, compiler version, and compile flags. On Linux it pins the process to one CPU from the runner's allowed affinity set when `taskset` is available.

### Interpreting the results

Pull requests targeting `develop` run the x86-64 and ARM64 matrix with read-only repository permissions; pushes to `develop` run the same matrix. Each job uploads its JSON output as a 90-day Actions artifact. Assembly and MCA JSON are generated separately and committed back to the same branch that triggered the regeneration workflow. The workflow ignores commits containing only generated `asm/` and `mca/` files, and it also skips bot-authored runs, preventing a generation loop.

The GitHub-hosted x86-64 and ARM64 jobs execute native binaries on architecture-matched GitHub-hosted virtual machines. They are useful for repeatable *native execution* and correctness checks, but they are not isolated bare-metal benchmark labs: VM scheduling, host contention, frequency behavior, and runner-image/hardware changes can affect wall-clock measurements. Treat the artifact as a sample with environment metadata, not as a permanent CPU ranking or a merge gate. Compare variants on the same runner job and use the spread (MAD and sample values) when interpreting a small difference.

The optional RISC-V job uses the third-party RISE RISC-V runner service. For this personal-account repository, install the [RISE RISC-V Runners (Personal) GitHub App](https://github.com/apps/rise-risc-v-runners-personal), then set the repository variable `CGX_RISCV_RUNNER_ENABLED` to `true`. The job only runs on pushes to `develop`, never on pull-request code. RISE is not a GitHub-hosted runner; review its separate service/security model before enabling it.

Native wall-clock benchmark JSON files are retained as 90-day Actions artifacts and are not committed to the experiment tree. Generated compiler assembly and MCA JSON are committed alongside the corresponding experiment sources on the same branch that triggered regeneration.


## Excel CSV exports

The GitHub Actions workflows also export native benchmark and LLVM-MCA results to Excel-friendly CSV files. See [CSV-EXPORTS.md](CSV-EXPORTS.md) for the file schemas, normalization baselines, and local commands.
