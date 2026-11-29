#!/usr/bin/env python3
"""Export CGX native benchmark and LLVM-MCA JSON results to Excel-friendly CSV."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any


NATIVE_BASELINES = {
	"tc01-matrix": "loop",
	"tc02-collider": "aos",
	"tc03-access": "range-for",
	"tc05-dispatch": "switch",
}

MCA_BASELINES = {
	"TC01": "loop",
	"TC02": "aos",
	"TC03": "span-range-for",
	"TC05": "switch",
}

NATIVE_SUITES = {
	"tc01-matrix": ("TC01", "4x4 matrix multiplication"),
	"tc02-collider": ("TC02", "AoS vs SoA collider scan"),
	"tc03-access": ("TC03", "sequential container access"),
	"tc05-dispatch": ("TC05", "runtime type dispatch"),
}

MCA_EXPERIMENT_PREFIXES = (
	("tc01-matrix-", "TC01"),
	("tc02-collider-", "TC02"),
	("tc03-span-", "TC03"),
	("tc03-vector-", "TC03"),
	("tc05-", "TC05"),
)

MCA_FILENAME = re.compile(r"^(gcc|clang)-(X86_64|ARM|RISCV)-O(0|2|3)\.json$")
MCA_ARCHITECTURES = {
	"X86_64": "x86_64",
	"ARM": "aarch64",
	"RISCV": "riscv64",
}

NATIVE_SUMMARY_FIELDS = [
	"source_json", "timestamp_utc", "run_id", "run_attempt", "git_sha", "git_ref",
	"runner_name", "runner_os", "runner_arch", "architecture", "cpu_model",
	"logical_cpu_count", "virtualization", "os", "kernel", "affinity_cpus", "pinned_cpu",
	"compiler", "compiler_version", "compiler_flags", "suite", "test_case",
	"test_description", "variant", "unit", "median_ns", "min_ns", "mad_ns",
	"sample_count", "warmup_batches_per_variant", "sample_duration_ms",
]

NATIVE_SAMPLE_FIELDS = [
	"source_json", "run_id", "git_sha", "architecture", "cpu_model", "compiler",
	"compiler_version", "suite", "test_case", "variant", "sample_index", "ns_per_kernel_call",
]

NATIVE_RELATIVE_FIELDS = [
	"source_json", "run_id", "architecture", "cpu_model", "compiler", "compiler_version",
	"suite", "test_case", "baseline_variant", "variant", "baseline_median_ns",
	"median_ns", "relative_time_percent", "time_reduction_percent", "speedup_vs_baseline",
]

MCA_FIELDS = [
	"source_json", "experiment", "test_case", "variant", "compiler", "architecture",
	"optimization", "cpu_model", "march", "mcpu", "mtriple", "call_latency_override_cycles",
	"code_region_index", "code_region_name", "iterations", "total_cycles", "cycles_per_iteration",
	"instructions_total", "instructions_per_iteration", "total_uops", "uops_per_iteration",
	"ipc", "uops_per_cycle", "block_rthroughput", "dispatch_width",
]


def read_json(path: Path) -> dict[str, Any]:
	try:
		with path.open("r", encoding="utf-8-sig") as stream:
			value = json.load(stream)
	except (OSError, json.JSONDecodeError) as error:
		raise RuntimeError(f"Could not read JSON file {path}: {error}") from error

	if not isinstance(value, dict):
		raise RuntimeError(f"Expected a JSON object in {path}")
	return value


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	with path.open("w", encoding="utf-8-sig", newline="") as stream:
		writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
		writer.writeheader()
		writer.writerows(rows)


def native_suite_info(name: str) -> tuple[str, str]:
	if name in NATIVE_SUITES:
		return NATIVE_SUITES[name]
	return "OTHER", name


def export_native(input_paths: list[Path], output_dir: Path) -> tuple[int, int, int]:
	summary_rows: list[dict[str, Any]] = []
	sample_rows: list[dict[str, Any]] = []

	for input_path in sorted(input_paths):
		payload = read_json(input_path)
		host = payload.get("host")
		compiler_runs = payload.get("compiler_runs")
		if not isinstance(host, dict) or not isinstance(compiler_runs, list):
			raise RuntimeError(f"Unexpected native benchmark schema in {input_path}")

		ci = payload.get("ci") or {}
		if not isinstance(ci, dict):
			ci = {}

		for compiler_run in compiler_runs:
			if not isinstance(compiler_run, dict):
				raise RuntimeError(f"Invalid compiler run in {input_path}")
			compiler = str(compiler_run.get("compiler", ""))
			compiler_version = str(compiler_run.get("version", ""))
			flags = compiler_run.get("flags", [])
			suites = compiler_run.get("suites", [])
			if not compiler or not isinstance(suites, list):
				raise RuntimeError(f"Compiler run is missing required fields in {input_path}")

			for suite_result in suites:
				if not isinstance(suite_result, dict):
					raise RuntimeError(f"Invalid suite result in {input_path}")
				suite = str(suite_result.get("suite", ""))
				unit = str(suite_result.get("unit", ""))
				results = suite_result.get("results", [])
				if not suite or not isinstance(results, list):
					raise RuntimeError(f"Suite result is missing required fields in {input_path}")
				test_case, description = native_suite_info(suite)

				for result in results:
					if not isinstance(result, dict):
						raise RuntimeError(f"Invalid variant result in {input_path}")
					samples = result.get("samples_ns", [])
					if not isinstance(samples, list) or not samples:
						raise RuntimeError(f"Missing samples_ns for {suite}/{result.get('variant')} in {input_path}")
					variant = str(result.get("variant", ""))
					if not variant:
						raise RuntimeError(f"Missing variant name in {input_path}")

					common = {
						"source_json": input_path.name,
						"timestamp_utc": payload.get("timestamp_utc", ""),
						"run_id": ci.get("GITHUB_RUN_ID", ""),
						"run_attempt": ci.get("GITHUB_RUN_ATTEMPT", ""),
						"git_sha": ci.get("GITHUB_SHA", ""),
						"git_ref": ci.get("GITHUB_REF", ""),
						"runner_name": ci.get("RUNNER_NAME", ""),
						"runner_os": ci.get("RUNNER_OS", ""),
						"runner_arch": ci.get("RUNNER_ARCH", ""),
						"architecture": host.get("architecture", ""),
						"cpu_model": host.get("cpu_model", ""),
						"logical_cpu_count": host.get("logical_cpu_count", ""),
						"virtualization": host.get("virtualization", ""),
						"os": host.get("os", ""),
						"kernel": host.get("kernel", ""),
						"affinity_cpus": ";".join(map(str, host.get("affinity_cpus", []))),
						"pinned_cpu": host.get("pinned_cpu", ""),
						"compiler": compiler,
						"compiler_version": compiler_version,
						"compiler_flags": " ".join(map(str, flags)),
						"suite": suite,
						"test_case": test_case,
						"test_description": description,
						"variant": variant,
						"unit": unit,
						"median_ns": result.get("median_ns", ""),
						"min_ns": result.get("min_ns", ""),
						"mad_ns": result.get("mad_ns", ""),
						"sample_count": suite_result.get("sample_count", len(samples)),
						"warmup_batches_per_variant": suite_result.get("warmup_batches_per_variant", ""),
						"sample_duration_ms": suite_result.get("sample_duration_ms", ""),
					}
					summary_rows.append(common)

					for sample_index, sample_value in enumerate(samples, start=1):
						sample_rows.append({
							"source_json": common["source_json"],
							"run_id": common["run_id"],
							"git_sha": common["git_sha"],
							"architecture": common["architecture"],
							"cpu_model": common["cpu_model"],
							"compiler": compiler,
							"compiler_version": compiler_version,
							"suite": suite,
							"test_case": test_case,
							"variant": variant,
							"sample_index": sample_index,
							"ns_per_kernel_call": sample_value,
						})

	if not summary_rows:
		raise RuntimeError("No native benchmark result rows were found")

	relative_rows: list[dict[str, Any]] = []
	groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
	for row in summary_rows:
		key = (row["source_json"], row["architecture"], row["compiler"], row["suite"])
		groups.setdefault(key, []).append(row)

	for group in groups.values():
		suite = group[0]["suite"]
		baseline_variant = NATIVE_BASELINES.get(suite)
		if baseline_variant is None:
			continue
		baseline_rows = [row for row in group if row["variant"] == baseline_variant]
		if len(baseline_rows) != 1:
			raise RuntimeError(
				f"Expected one {baseline_variant} baseline for {suite}, found {len(baseline_rows)}"
			)
		baseline = float(baseline_rows[0]["median_ns"])
		if baseline <= 0.0:
			raise RuntimeError(f"Baseline median must be positive for {suite}")

		for row in group:
			median_value = float(row["median_ns"])
			relative_time = median_value / baseline * 100.0
			relative_rows.append({
				"source_json": row["source_json"],
				"run_id": row["run_id"],
				"architecture": row["architecture"],
				"cpu_model": row["cpu_model"],
				"compiler": row["compiler"],
				"compiler_version": row["compiler_version"],
				"suite": suite,
				"test_case": row["test_case"],
				"baseline_variant": baseline_variant,
				"variant": row["variant"],
				"baseline_median_ns": baseline,
				"median_ns": median_value,
				"relative_time_percent": relative_time,
				"time_reduction_percent": 100.0 - relative_time,
				"speedup_vs_baseline": baseline / median_value if median_value > 0.0 else "",
			})

	write_csv(output_dir / "native-summary.csv", NATIVE_SUMMARY_FIELDS, summary_rows)
	write_csv(output_dir / "native-samples.csv", NATIVE_SAMPLE_FIELDS, sample_rows)
	write_csv(output_dir / "native-relative.csv", NATIVE_RELATIVE_FIELDS, relative_rows)
	return len(summary_rows), len(sample_rows), len(relative_rows)


def mca_experiment_info(name: str) -> tuple[str, str]:
	for prefix, test_case in MCA_EXPERIMENT_PREFIXES:
		if name.startswith(prefix):
			return test_case, name[len(prefix):]
	return "OTHER", name


def export_mca(experiments_dir: Path, output_dir: Path) -> tuple[int, int]:
	rows: list[dict[str, Any]] = []
	json_paths = sorted(experiments_dir.glob("*/mca/json/*.json"))
	if not json_paths:
		raise RuntimeError(f"No MCA JSON files found below {experiments_dir}")

	for json_path in json_paths:
		match = MCA_FILENAME.match(json_path.name)
		if not match:
			continue

		compiler, arch_file, optimization = match.groups()
		experiment = json_path.parents[2].name
		test_case, variant = mca_experiment_info(experiment)
		payload = read_json(json_path)
		target = payload.get("TargetInfo") or {}
		simulation = payload.get("SimulationParameters") or {}
		regions = payload.get("CodeRegions")
		if not isinstance(regions, list) or not regions:
			raise RuntimeError(f"No CodeRegions in MCA JSON: {json_path}")

		for region_index, region in enumerate(regions):
			if not isinstance(region, dict):
				raise RuntimeError(f"Invalid code region in {json_path}")
			summary = region.get("SummaryView") or {}
			iterations = summary.get("Iterations", 0)
			total_cycles = summary.get("TotalCycles", 0)
			instructions = summary.get("Instructions", 0)
			total_uops = summary.get("TotaluOps", 0)
			if not iterations:
				raise RuntimeError(f"MCA region has no iterations in {json_path}")

			rows.append({
				"source_json": json_path.as_posix(),
				"experiment": experiment,
				"test_case": test_case,
				"variant": variant,
				"compiler": compiler,
				"architecture": MCA_ARCHITECTURES[arch_file],
				"optimization": f"O{optimization}",
				"cpu_model": target.get("CPUName", ""),
				"march": simulation.get("-march", ""),
				"mcpu": simulation.get("-mcpu", ""),
				"mtriple": simulation.get("-mtriple", ""),
				"call_latency_override_cycles": 0,
				"code_region_index": region_index,
				"code_region_name": region.get("Name", ""),
				"iterations": iterations,
				"total_cycles": total_cycles,
				"cycles_per_iteration": total_cycles / iterations,
				"instructions_total": instructions,
				"instructions_per_iteration": instructions / iterations,
				"total_uops": total_uops,
				"uops_per_iteration": total_uops / iterations,
				"ipc": summary.get("IPC", ""),
				"uops_per_cycle": summary.get("uOpsPerCycle", ""),
				"block_rthroughput": summary.get("BlockRThroughput", ""),
				"dispatch_width": summary.get("DispatchWidth", ""),
			})

	if not rows:
		raise RuntimeError(f"No supported MCA JSON filenames found below {experiments_dir}")

	relative_rows: list[dict[str, Any]] = []
	groups: dict[tuple[str, str, str, str, str, int], list[dict[str, Any]]] = {}
	for row in rows:
		key = (row["test_case"], row["compiler"], row["architecture"], row["optimization"], row["cpu_model"], row["code_region_index"])
		groups.setdefault(key, []).append(row)

	for group in groups.values():
		test_case = group[0]["test_case"]
		baseline_variant = MCA_BASELINES.get(test_case)
		if baseline_variant is None:
			continue
		baseline_rows = [row for row in group if row["variant"] == baseline_variant]
		if len(baseline_rows) != 1:
			raise RuntimeError(
				f"Expected one {baseline_variant} baseline for {test_case}, found {len(baseline_rows)}"
			)
		baseline = float(baseline_rows[0]["cycles_per_iteration"])
		if baseline <= 0.0:
			raise RuntimeError(f"Baseline cycles must be positive for {test_case}")

		for row in group:
			cycles = float(row["cycles_per_iteration"])
			relative_cycles = cycles / baseline * 100.0
			relative_rows.append({
				"source_json": row["source_json"],
				"experiment": row["experiment"],
				"test_case": test_case,
				"compiler": row["compiler"],
				"architecture": row["architecture"],
				"optimization": row["optimization"],
				"cpu_model": row["cpu_model"],
				"baseline_variant": baseline_variant,
				"variant": row["variant"],
				"baseline_cycles_per_iteration": baseline,
				"cycles_per_iteration": cycles,
				"relative_cycles_percent": relative_cycles,
				"cycle_reduction_percent": 100.0 - relative_cycles,
			})

	write_csv(output_dir / "mca-summary.csv", MCA_FIELDS, rows)
	mca_relative_fields = [
		"source_json", "experiment", "test_case", "compiler", "architecture", "optimization",
		"cpu_model", "baseline_variant", "variant", "baseline_cycles_per_iteration",
		"cycles_per_iteration", "relative_cycles_percent", "cycle_reduction_percent",
	]
	write_csv(output_dir / "mca-relative.csv", mca_relative_fields, relative_rows)
	return len(rows), len(relative_rows)


def main() -> int:
	parser = argparse.ArgumentParser(description="Export CGX benchmark data as Excel-friendly CSV.")
	subparsers = parser.add_subparsers(dest="mode", required=True)

	native_parser = subparsers.add_parser("native", help="Export native benchmark JSON")
	native_parser.add_argument("--input", action="append", required=True, type=Path,
		help="Native benchmark JSON file; may be supplied more than once")
	native_parser.add_argument("--output-dir", required=True, type=Path)

	mca_parser = subparsers.add_parser("mca", help="Export LLVM-MCA JSON files")
	mca_parser.add_argument("--experiments-dir", required=True, type=Path)
	mca_parser.add_argument("--output-dir", required=True, type=Path)

	args = parser.parse_args()
	try:
		if args.mode == "native":
			summary_count, sample_count, relative_count = export_native(args.input, args.output_dir)
			print(
				f"Exported {summary_count} native summary rows, {sample_count} raw sample rows, "
				f"and {relative_count} relative comparison rows."
			)
		else:
			row_count, relative_count = export_mca(args.experiments_dir, args.output_dir)
			print(f"Exported {row_count} MCA code-region rows and {relative_count} relative comparison rows.")
	except (OSError, RuntimeError, ValueError, TypeError) as error:
		print(f"error: {error}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	sys.exit(main())
