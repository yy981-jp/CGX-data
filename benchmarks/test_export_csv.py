import csv
import json
from pathlib import Path
import tempfile
import unittest

from export_csv import export_mca, export_native


class ExportCsvTests(unittest.TestCase):
	def test_native_export_contains_summary_samples_and_relative_data(self):
		with tempfile.TemporaryDirectory() as temporary:
			root = Path(temporary)
			input_path = root / "x86_64.json"
			payload = {
				"timestamp_utc": "2026-11-29T00:00:00+00:00",
				"host": {
					"architecture": "x86_64",
					"cpu_model": "Example CPU",
					"affinity_cpus": [0, 1],
				},
				"ci": {"GITHUB_RUN_ID": "123", "GITHUB_SHA": "abc"},
				"compiler_runs": [{
					"compiler": "g++",
					"version": "g++ test",
					"flags": ["-O3"],
					"suites": [{
						"suite": "tc01-matrix",
						"unit": "ns_per_kernel_call",
						"sample_count": 3,
						"warmup_batches_per_variant": 3,
						"sample_duration_ms": 60,
						"results": [
							{
								"variant": "loop",
								"median_ns": 4.0,
								"min_ns": 3.8,
								"mad_ns": 0.1,
								"samples_ns": [3.8, 4.0, 4.2],
							},
							{
								"variant": "unrolled",
								"median_ns": 3.8,
								"min_ns": 3.7,
								"mad_ns": 0.1,
								"samples_ns": [3.7, 3.8, 3.9],
							},
						],
					}],
				}],
			}
			input_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

			out = root / "csv"
			summary_count, sample_count, relative_count = export_native([input_path], out)
			self.assertEqual(summary_count, 2)
			self.assertEqual(sample_count, 6)
			self.assertEqual(relative_count, 2)

			with (out / "native-summary.csv").open(encoding="utf-8-sig", newline="") as stream:
				rows = list(csv.DictReader(stream))
			self.assertEqual(rows[0]["test_case"], "TC01")
			self.assertEqual(rows[0]["variant"], "loop")
			self.assertEqual(rows[0]["compiler_flags"], "-O3")

			with (out / "native-relative.csv").open(encoding="utf-8-sig", newline="") as stream:
				relative = list(csv.DictReader(stream))
			by_variant = {row["variant"]: row for row in relative}
			self.assertEqual(float(by_variant["loop"]["relative_time_percent"]), 100.0)
			self.assertLess(float(by_variant["unrolled"]["relative_time_percent"]), 100.0)

			with (out / "native-samples.csv").open(encoding="utf-8-sig", newline="") as stream:
				samples = list(csv.DictReader(stream))
			self.assertEqual([row["sample_index"] for row in samples[:3]], ["1", "2", "3"])

	def test_mca_export_normalizes_per_iteration_metrics(self):
		with tempfile.TemporaryDirectory() as temporary:
			root = Path(temporary)
			payload = {
				"TargetInfo": {"CPUName": "skylake"},
				"SimulationParameters": {
					"-march": "x86_64",
					"-mcpu": "skylake",
					"-mtriple": "x86_64-unknown-linux-gnu",
				},
				"CodeRegions": [{
					"Name": "",
					"SummaryView": {
						"Iterations": 10,
						"TotalCycles": 75,
						"Instructions": 120,
						"TotaluOps": 150,
						"IPC": 1.6,
						"uOpsPerCycle": 2.0,
						"BlockRThroughput": 3.0,
						"DispatchWidth": 6,
					},
				}],
			}

			for name in ("tc05-virtual", "tc05-switch"):
				experiment = root / "experiments" / name / "mca" / "json"
				experiment.mkdir(parents=True)
				input_path = experiment / "gcc-X86_64-O3.json"
				input_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

			out = root / "exports"
			row_count, relative_count = export_mca(root / "experiments", out)
			self.assertEqual(row_count, 2)
			self.assertEqual(relative_count, 2)

			with (out / "mca-summary.csv").open(encoding="utf-8-sig", newline="") as stream:
				rows = list(csv.DictReader(stream))
			self.assertEqual(rows[0]["test_case"], "TC05")
			self.assertEqual(rows[0]["architecture"], "x86_64")
			self.assertEqual(float(rows[0]["cycles_per_iteration"]), 7.5)
			self.assertEqual(float(rows[0]["instructions_per_iteration"]), 12.0)

			with (out / "mca-relative.csv").open(encoding="utf-8-sig", newline="") as stream:
				relative = list(csv.DictReader(stream))
			self.assertEqual(float(relative[0]["relative_cycles_percent"]), 100.0)


	def test_mca_tc03_uses_exported_variant_name_as_baseline(self):
		with tempfile.TemporaryDirectory() as temporary:
			root = Path(temporary)
			payload = {
				"TargetInfo": {"CPUName": "skylake"},
				"SimulationParameters": {
					"-march": "x86_64",
					"-mcpu": "skylake",
					"-mtriple": "x86_64-unknown-linux-gnu",
				},
				"CodeRegions": [{
					"Name": "",
					"SummaryView": {
						"Iterations": 10,
						"TotalCycles": 100,
						"Instructions": 120,
						"TotaluOps": 150,
						"IPC": 1.6,
						"uOpsPerCycle": 2.0,
						"BlockRThroughput": 3.0,
						"DispatchWidth": 6,
					},
				}],
			}

			for name, total_cycles in (
				("tc03-span-range-for", 100),
				("tc03-span-index", 80),
			):
				experiment = root / "experiments" / name / "mca" / "json"
				experiment.mkdir(parents=True)
				case_payload = json.loads(json.dumps(payload))
				case_payload["CodeRegions"][0]["SummaryView"]["TotalCycles"] = total_cycles
				input_path = experiment / "gcc-X86_64-O3.json"
				input_path.write_text(json.dumps(case_payload, indent=2), encoding="utf-8")

			out = root / "exports"
			row_count, relative_count = export_mca(root / "experiments", out)
			self.assertEqual(row_count, 2)
			self.assertEqual(relative_count, 2)

			with (out / "mca-relative.csv").open(encoding="utf-8-sig", newline="") as stream:
				rows = list(csv.DictReader(stream))
			by_variant = {row["variant"]: row for row in rows}
			self.assertEqual(by_variant["range-for"]["baseline_variant"], "range-for")
			self.assertEqual(float(by_variant["range-for"]["relative_cycles_percent"]), 100.0)
			self.assertEqual(float(by_variant["index"]["relative_cycles_percent"]), 80.0)


if __name__ == "__main__":
	unittest.main()
