# π0.5: Closed-loop Simulation and Evaluation on LIBERO

Evaluation code and complete recorded rollouts for the official OpenPI `pi05_libero` checkpoint in LIBERO / MuJoCo. This project integrates the pretrained policy with a closed-loop simulator, evaluates task completion and examines replanning frequency. It does not introduce a new model or training method.

**Main evaluation: 40 tasks · 200 episodes · 190 successes (95%)**  
**Control-parameter comparison: 20 matched initial states · replan every 5 steps vs. every step**

## Demo

[Watch the original dual-view pick-and-place video](records/benchmark-20261121T122455Z/pi05-实际抓放演示.mp4)

![Dual-view simulation recording](assets/real-demo-contact-sheet.png)

The left view is the external camera and the right view is the wrist camera. Videos show simulator rollouts, not physical-robot execution. Playback speed is not a measurement of inference throughput.

## What is implemented

- **Closed-loop integration:** official OpenPI policy inference, dual-view image preprocessing, robot-state and language inputs, action-chunk execution, and repeated observation / replanning in LIBERO.
- **Recorded evaluation:** four suites, ten tasks per suite and five fixed initial states per task. Every episode includes a video, executed actions and a JSON result with the task, initial-state index, steps, inference timings and outcome.
- **Replanning-frequency comparison:** the same policy and 20 matched Spatial initial states, comparing replanning every five actions against replanning after each action.
- **Reporting and inspection:** per-task / per-suite summaries, a failure list, descriptive intervals, timing statistics and plots. Failed episodes are retained alongside successful episodes.

## Recorded results

| Suite | Successes / episodes | Success rate |
| --- | ---: | ---: |
| LIBERO-Spatial | 47 / 50 | 94% |
| LIBERO-Object | 49 / 50 | 98% |
| LIBERO-Goal | 48 / 50 | 96% |
| LIBERO-10 | 46 / 50 | 92% |
| **Total** | **190 / 200** | **95%** |

For the 20 matched Spatial initial states, replanning every five steps succeeded in 18 cases, while replanning every step succeeded in 20 cases. These are small-sample descriptive results, not evidence of a statistically significant or causal improvement: execution order was fixed and the policy-server action-sampling random state was not reset between variants.

![Evaluation summary](records/benchmark-20261121T122455Z/success_rates.png)

## Complete experiment records

The archived run was recorded on **November 21, 2026 (UTC)**. The repository includes all 220 benchmark episodes, including failures, plus the separate three-episode pick-and-place demonstration.

| Record | Location |
| --- | --- |
| Human-readable report and task results | [`REPORT.md`](records/benchmark-20261121T122455Z/REPORT.md) |
| Machine-readable summary and failure list | [`summary.json`](records/benchmark-20261121T122455Z/summary.json) |
| Task-level CSV | [`task_results.csv`](records/benchmark-20261121T122455Z/task_results.csv) |
| Evaluation protocol | [`protocol.json`](records/benchmark-20261121T122455Z/protocol.json) |
| Main episodes | `records/benchmark-20261121T122455Z/main_libero_*/task_*/<run>/` |
| Per-step replanning episodes | `records/benchmark-20261121T122455Z/sensitivity_replan1/task_*/<run>/` |
| Separate pick-and-place demo | `records/benchmark-20261121T122455Z/pi05-pick-place-20261121T120238.990392Z/` |
| Exact code snapshots and dependency inventories from the run | `records/benchmark-20261121T122455Z/` |
| File-integrity manifest | [`RECORDS_SHA256.json`](RECORDS_SHA256.json) |

Each benchmark episode has `episode_NNN.mp4`, `episode_NNN_actions.jsonl` and an entry in its task's `results.json`. Original records and run-time code snapshots are preserved; the root-level scripts are the publication / rerun entry points. Historical absolute paths in dependency inventories describe the original cloud machine and are not portable install requirements.

## Verify the archive locally

No model download or GPU is needed for these checks:

```bash
python3 scripts/verify_records.py
python3 -m unittest discover -s . -p 'test_*.py' -v
bash -n bootstrap.sh serve.sh run_demo.sh run_benchmark.sh cloud_pipeline.sh status.sh
```

The archive checker validates file hashes, episode counts, success totals, per-episode video / action files and executed-action counts. Passing these checks verifies the stored records; it does not rerun the policy or independently establish the authenticity of the original experiment.

To recompute a report without modifying the preserved archive, first copy the recorded run:

```bash
cp -R records/benchmark-20261121T122455Z /tmp/pi05-records-review
python3 benchmark.py /tmp/pi05-records-review --summarize-only
```

## Run new simulations

The full installation and cloud-deployment notes are in [`docs/SETUP.zh-CN.md`](docs/SETUP.zh-CN.md). Run all commands below from the repository root, not from `docs/`.

Requirements: Linux, NVIDIA GPU / working drivers, EGL rendering libraries, Git, `uv`, and access to the official OpenPI checkpoint. OpenPI inference and the legacy LIBERO simulator use separate Python environments. Model weights, third-party source checkouts and virtual environments are intentionally not included.

```bash
bash bootstrap.sh
bash run_demo.sh --smoke-test --episodes 1
```

Start the policy in one terminal:

```bash
bash serve.sh
```

Run the demonstration in a second terminal:

```bash
bash run_demo.sh --task-id 0 --episodes 3
```

To run the benchmark, start a dedicated policy server, record its PID, then invoke the benchmark wrapper:

```bash
mkdir -p logs
bash serve.sh > logs/benchmark-policy.log 2>&1 &
echo $! > benchmark-policy.pid
bash run_benchmark.sh "outputs/benchmark-$(date -u +%Y%m%dT%H%M%SZ)"
```

The wrapper stops only the policy process whose PID is in `benchmark-policy.pid`. It does not shut down a cloud instance or stop billing. Keep the unauthenticated policy server restricted to localhost / a trusted network; do not expose port 8000 to the public internet.

## Scope and attribution

- This is an evaluation of the official **LIBERO-finetuned** checkpoint, not open-world zero-shot generalization or a reproduction of the complete household mobile-manipulation system.
- Five episodes per task is a small-sample evaluation, below the official example's default of 50. The 95% result is specific to the recorded protocol, not a claimed official leaderboard result.
- No second policy was evaluated, and no new training method or method ablation is claimed. Failure mechanisms require visual inspection; a timeout alone does not establish that a grasp slipped or an object was dropped.
- Model / simulator implementations and assets remain upstream: [OpenPI](https://github.com/Physical-Intelligence/openpi), [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO), and [MuJoCo](https://github.com/google-deepmind/mujoco). Their respective licenses and model terms apply. This repository does not redistribute model weights or simulator assets.
- OpenPI commit used in the recorded experiment: `215abfb217dbac7d5f1273282331b9b1866c0479`. The LIBERO commit and exact environment inventories are recorded beside the results.

## 中文简介

基于官方 OpenPI `pi05_libero` 检查点搭建 LIBERO / MuJoCo 闭环仿真流程，接入双视角图像、机器人状态和语言指令。四个套件共 40 个任务、每任务 5 次，主评估成功 190 / 200 次；另外在 20 个匹配初始状态上对比两种重规划频率。仓库保留成功与失败回合的视频、实际执行动作、原始结果、逐任务报告、运行协议和环境版本，便于核查和继续实验。
