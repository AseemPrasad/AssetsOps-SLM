import argparse
import asyncio
import json
import os
import sys

from packages.evaluation.dataset import save_golden_dataset
from packages.evaluation.eval_runner import EvaluationRunner


def run_cmd(args):
    print("Initializing SLM Golden Vector Evaluation Run...")
    if not os.path.exists(args.dataset):
        print(f"Dataset '{args.dataset}' not found. Generating golden dataset...")
        save_golden_dataset(args.dataset)

    runner = EvaluationRunner()
    report = asyncio.run(runner.run_evaluation(dataset_path=args.dataset))

    out_file = args.output or f"packages/evaluation/reports/{report.report_id}.json"
    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report.model_dump(), f, indent=2)

    print("\n================ EVALUATION SUMMARY ================")
    print(f"Report ID               : {report.report_id}")
    print(f"Model Name              : {report.model_name}")
    print(f"Total Test Vectors      : {report.total_vectors}")
    print(f"Tool Selection Accuracy : {report.tool_selection_accuracy * 100:.2f}%")
    print(f"Tool Argument Accuracy  : {report.tool_argument_accuracy * 100:.2f}%")
    print(f"Invalid Tool Call Rate  : {report.invalid_tool_call_rate * 100:.2f}%")
    print(f"Hallucination Rate      : {report.hallucinated_fact_rate * 100:.2f}%")
    print(f"Average Latency         : {report.avg_latency_ms:.2f} ms")
    print(f"P95 Latency             : {report.p95_latency_ms:.2f} ms")
    print(f"Quality Gates Passed    : {report.gates_passed}")
    if report.gate_failures:
        print(f"Gate Failures           : {report.gate_failures}")
    print(f"Report Saved To         : {out_file}")
    print("====================================================\n")

    if not report.gates_passed and args.fail_on_gate:
        sys.exit(1)


def compare_cmd(args):
    print(f"Comparing Baseline Report ({args.baseline}) vs Candidate Report ({args.candidate})...")
    with open(args.baseline, "r", encoding="utf-8") as f1:
        base = json.load(f1)
    with open(args.candidate, "r", encoding="utf-8") as f2:
        cand = json.load(f2)

    diff_tool_acc = cand["tool_selection_accuracy"] - base["tool_selection_accuracy"]
    diff_invalid_rate = cand["invalid_tool_call_rate"] - base["invalid_tool_call_rate"]
    diff_latency = cand["avg_latency_ms"] - base["avg_latency_ms"]

    print("\n================ REGRESSION DIFFERENTIAL REPORT ================")
    print(f"Baseline Report        : {base['report_id']} ({base['model_name']})")
    print(f"Candidate Report       : {cand['report_id']} ({cand['model_name']})")
    print(f"Tool Selection Acc     : {base['tool_selection_accuracy']*100:.2f}% -> {cand['tool_selection_accuracy']*100:.2f}% (Delta: {diff_tool_acc*100:+.2f}%)")
    print(f"Invalid Tool Call Rate : {base['invalid_tool_call_rate']*100:.2f}% -> {cand['invalid_tool_call_rate']*100:.2f}% (Delta: {diff_invalid_rate*100:+.2f}%)")
    print(f"Avg Latency            : {base['avg_latency_ms']:.2f}ms -> {cand['avg_latency_ms']:.2f}ms (Delta: {diff_latency:+.2f}ms)")
    
    regression_detected = diff_tool_acc < 0 or diff_invalid_rate > 0
    print(f"Regression Detected    : {regression_detected}")
    print("=================================================================\n")

    if regression_detected and args.fail_on_regression:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(prog="assetops-eval", description="AssetOps-SLM Evaluation & Regression CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # run command
    run_parser = subparsers.add_parser("run", help="Run golden test vector evaluation")
    run_parser.add_argument("--dataset", default="packages/evaluation/golden_dataset.json", help="Path to golden dataset JSON")
    run_parser.add_argument("--output", default=None, help="Output report JSON file path")
    run_parser.add_argument("--fail-on-gate", action="store_true", help="Exit with code 1 if quality gates fail")
    run_parser.set_defaults(func=run_cmd)

    # compare command
    compare_parser = subparsers.add_parser("compare", help="Compare baseline and candidate evaluation reports for regression detection")
    compare_parser.add_argument("baseline", help="Path to baseline report JSON")
    compare_parser.add_argument("candidate", help="Path to candidate report JSON")
    compare_parser.add_argument("--fail-on-regression", action="store_true", help="Exit with code 1 if regression is detected")
    compare_parser.set_defaults(func=compare_cmd)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
