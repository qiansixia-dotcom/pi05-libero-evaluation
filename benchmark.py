import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import subprocess
import time

from demo import write_json


SUITE_STEPS = {"libero_spatial": 220, "libero_object": 280, "libero_goal": 300, "libero_10": 520}


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def wilson_interval(successes, trials):
    if not trials:
        return None
    quantile = 1.959963984540054
    proportion = successes / trials
    denominator = 1 + quantile * quantile / trials
    center = (proportion + quantile * quantile / (2 * trials)) / denominator
    radius = quantile * math.sqrt(proportion * (1 - proportion) / trials + quantile * quantile / (4 * trials * trials)) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def metrics(episodes):
    successes = sum(episode["success"] is True for episode in episodes)
    latencies = [latency for episode in episodes for latency in episode["inference_seconds"]]
    warmed = [latency for episode in episodes for latency in episode["inference_seconds"][1:]]
    success_steps = [episode["steps"] for episode in episodes if episode["success"] is True]
    return {
        "episodes": len(episodes), "successes": successes,
        "success_rate": successes / len(episodes) if episodes else None,
        "wilson_95_interval_descriptive": wilson_interval(successes, len(episodes)),
        "errors": sum(bool(episode.get("error")) for episode in episodes),
        "mean_success_steps": statistics.mean(success_steps) if success_steps else None,
        "wall_seconds": sum(episode["wall_seconds"] for episode in episodes),
        "inference_calls": len(latencies),
        "inference_median_seconds": percentile(latencies, 0.5),
        "inference_p95_seconds": percentile(latencies, 0.95),
        "inference_first_calls_seconds": [episode["inference_seconds"][0] for episode in episodes if episode["inference_seconds"]],
        "inference_excluding_each_episode_first_median_seconds": percentile(warmed, 0.5),
        "inference_excluding_each_episode_first_p95_seconds": percentile(warmed, 0.95),
    }


def aggregate(root):
    reports = []
    for report_path in sorted(root.glob("*/task_*/*/results.json")):
        report = json.loads(report_path.read_text())
        if report.get("mode") != "pi05_policy":
            raise ValueError("Cannot include a smoke test in model evaluation")
        reports.append((report_path, report))
    result = {
        "protocol": "pi05_libero; five fixed benchmark initial states per task; seed 7; no retraining",
        "limitations": [
            "Five trials per task is a small-sample pilot, not the official 50-trial protocol.",
            "Wilson intervals are descriptive; trials share tasks and a model, and are not independent task samples.",
            "The first two sensitivity states overlap the main evaluation; sensitivity is not independent evaluation.",
            "Replan interval comparison uses the same model; it is not a different-model baseline or a training ablation.",
            "Sensitivity used fixed execution order and did not reset server-side sampling RNG; it does not isolate a causal replan benefit.",
            "Wall time is simulation compute time, not real robot task duration. Video is fixed-rate playback.",
        ],
        "tasks": [], "main_suites": {}, "sensitivity": {}, "failures": [],
        "different_model_comparison": "not_run_no_second_model_installed",
        "method_ablation": "not_applicable_no_new_training_method",
    }
    main_episodes = []
    sensitivity_episodes = []
    matched_baseline = []
    pair_outcomes = {"both_success": 0, "only_replan5_success": 0, "only_replan1_success": 0, "both_failure": 0}
    baselines = {}
    for report_path, report in reports:
        variant = report_path.relative_to(root).parts[0]
        row = {"variant": variant, "suite": report["suite"], "task_id": report["task_id"],
               "task": report["task"], "status": report["status"], "max_steps": report["max_steps"],
               "replan_steps": report["replan_steps"], "report": str(report_path.relative_to(root)),
               **metrics(report["episodes"])}
        result["tasks"].append(row)
        if variant.startswith("main_"):
            main_episodes.extend(report["episodes"])
            result["main_suites"].setdefault(report["suite"], []).extend(report["episodes"])
            if report["suite"] == "libero_spatial":
                for episode in report["episodes"][:2]:
                    baselines[(report["task_id"], episode["initial_state_index"])] = episode
        else:
            sensitivity_episodes.extend(report["episodes"])
        for episode in report["episodes"]:
            if episode["success"] is not True:
                result["failures"].append({"variant": variant, "suite": report["suite"], "task_id": report["task_id"],
                    "episode": episode["episode"], "error": episode.get("error"),
                    "failure_type": "execution_error" if episode.get("error") else "step_limit_without_task_success",
                    "video": str(report_path.parent.relative_to(root) / episode["video"])})
    for _, report in reports:
        if report["replan_steps"] != 1:
            continue
        for episode in report["episodes"]:
            baseline = baselines.get((report["task_id"], episode["initial_state_index"]))
            if baseline is None:
                continue
            matched_baseline.append(baseline)
            if baseline["success"] and episode["success"]:
                pair_outcomes["both_success"] += 1
            elif baseline["success"]:
                pair_outcomes["only_replan5_success"] += 1
            elif episode["success"]:
                pair_outcomes["only_replan1_success"] += 1
            else:
                pair_outcomes["both_failure"] += 1
    result["main_suites"] = {suite: metrics(episodes) for suite, episodes in result["main_suites"].items()}
    result["main_overall"] = metrics(main_episodes)
    result["sensitivity"] = {"replan1": metrics(sensitivity_episodes), "matched_replan5": metrics(matched_baseline),
                             "paired_outcomes": pair_outcomes}
    write_json(root / "summary.json", result)
    columns = ["variant", "suite", "task_id", "task", "status", "max_steps", "replan_steps", "successes", "episodes",
               "success_rate", "mean_success_steps", "inference_median_seconds", "inference_p95_seconds", "errors", "report"]
    with (root / "task_results.csv").open("w", newline="", encoding="utf-8-sig") as table:
        writer = csv.DictWriter(table, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result["tasks"])
    lines = ["# π0.5 LIBERO 多任务小样本评估", "", "## 主实验", "",
             "| 套件 | 成功 / 次数 | 成功率 |", "|---|---:|---:|"]
    for suite, values in result["main_suites"].items():
        lines.append(f"| {suite} | {values['successes']} / {values['episodes']} | {values['success_rate']:.1%} |")
    overall = result["main_overall"]
    if overall["episodes"]:
        lines.extend([f"| 合计 | {overall['successes']} / {overall['episodes']} | {overall['success_rate']:.1%} |", "",
            f"推理中位数：{overall['inference_median_seconds'] * 1000:.2f} ms；P95：{overall['inference_p95_seconds'] * 1000:.2f} ms（包含首轮调用）。"])
    if matched_baseline:
        control = result["sensitivity"]
        lines.extend(["", "## 控制参数敏感性（同模型，不是方法消融）", "",
            f"匹配初始状态 {len(matched_baseline)} 个：replan=5 成功 {control['matched_replan5']['successes']} 次；replan=1 成功 {control['replan1']['successes']} 次。",
            f"配对结果：{pair_outcomes}"])
    lines.extend(["", "## 逐任务结果", "", "| 套件 | 任务ID | 成功 / 次数 | 任务 |", "|---|---:|---:|---|"])
    for task in result["tasks"]:
        if task["variant"].startswith("main_"):
            lines.append(f"| {task['suite']} | {task['task_id']} | {task['successes']} / {task['episodes']} | {task['task']} |")
    lines.extend(["", "## 解释边界", "", "每任务仅5次，远少于官方示例默认50次；不能作为正式榜单复现，也不能证明开放世界泛化。",
        "没有运行第二种模型；没有自研训练方法，未做方法消融。控制频率对照不是不同模型比较。",
        "参数对照采用固定先后顺序，服务端动作采样随机状态未重置；20个配对样本的差异不能据此认定为显著或因果提升。",
        "失败清单和视频路径见 summary.json；具体抓空、掉落、放错等原因需要逐段人工核验，不能根据超时自动断言。",
        "推理延迟包含客户端通信；仿真计算耗时不是实机任务时间；首轮调用耗时在JSON中单独保存。"])
    (root / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def run(root):
    directory = Path(__file__).resolve().parent
    root.mkdir(parents=True, exist_ok=False)
    jobs = [(f"main_{suite}", suite, task_id, 5, 5) for suite in SUITE_STEPS for task_id in range(10)]
    jobs.extend(("sensitivity_replan1", "libero_spatial", task_id, 2, 1) for task_id in range(10))
    write_json(root / "protocol.json", {"main_episodes": 200, "sensitivity_episodes": 20, "seed": 7,
        "suite_step_limits": SUITE_STEPS, "main_states_per_task": list(range(5)),
        "sensitivity_states_per_task": [0, 1], "main_replan_steps": 5, "sensitivity_replan_steps": 1,
        "task_ids": list(range(10)), "model_comparison": False, "training_ablation": False})
    for index, (variant, suite, task_id, episodes, interval) in enumerate(jobs):
        task_output = root / variant / f"task_{task_id:02d}"
        task_output.mkdir(parents=True)
        progress = {"status": "running", "job": index + 1, "total_jobs": len(jobs), "variant": variant,
                    "suite": suite, "task_id": task_id, "started_utc": datetime.now(timezone.utc).isoformat()}
        write_json(root / "progress.json", progress)
        print(json.dumps(progress), flush=True)
        command = ["bash", str(directory / "run_demo.sh"), "--suite", suite, "--task-id", str(task_id),
            "--episodes", str(episodes), "--replan-steps", str(interval), "--max-steps", str(SUITE_STEPS[suite]),
            "--output", str(task_output)]
        started = time.perf_counter()
        try:
            with (task_output / "execution.log").open("w") as logfile:
                process = subprocess.run(command, stdout=logfile, stderr=subprocess.STDOUT, timeout=1200)
        except (OSError, subprocess.TimeoutExpired) as exception:
            progress.update(status="error", error=f"{type(exception).__name__}: {exception}")
            write_json(root / "progress.json", progress)
            aggregate(root)
            raise
        aggregate(root)
        if process.returncode:
            progress.update(status="error", returncode=process.returncode)
            write_json(root / "progress.json", progress)
            raise RuntimeError(f"Job failed: {variant} task {task_id}; inspect {task_output / 'execution.log'}")
        print(f"Finished job {index + 1}/{len(jobs)} in {time.perf_counter() - started:.1f}s", flush=True)
    write_json(root / "progress.json", {"status": "completed", "jobs": len(jobs)})
    aggregate(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="200 main trials and 20 same-model sensitivity trials")
    parser.add_argument("output", type=Path)
    parser.add_argument("--summarize-only", action="store_true")
    arguments = parser.parse_args()
    if arguments.summarize_only:
        aggregate(arguments.output.resolve())
    else:
        run(arguments.output.resolve())
