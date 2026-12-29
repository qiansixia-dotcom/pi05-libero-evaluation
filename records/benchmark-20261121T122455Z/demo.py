import argparse
from collections import deque
from datetime import datetime, timezone
import json
import logging
import math
import os
from pathlib import Path
import time


OPENPI_COMMIT = "215abfb217dbac7d5f1273282331b9b1866c0479"
CHECKPOINT = "gs://openpi-assets/checkpoints/pi05_libero"
DUMMY_ACTION = [0.0] * 6 + [-1.0]


def quaternion_to_axis_angle(quaternion):
    if len(quaternion) != 4 or not all(math.isfinite(float(value)) for value in quaternion):
        raise ValueError("Expected a finite xyzw quaternion")
    scalar = min(1.0, max(-1.0, float(quaternion[3])))
    denominator = math.sqrt(1.0 - scalar * scalar)
    if math.isclose(denominator, 0.0):
        return [0.0] * 3
    scale = 2.0 * math.acos(scalar) / denominator
    return [float(value) * scale for value in quaternion[:3]]


def checked_actions(chunk, replan_steps):
    if replan_steps < 1 or len(chunk) < replan_steps:
        raise ValueError("Action chunk is shorter than the positive replan interval")
    actions = [[float(value) for value in action] for action in chunk[:replan_steps]]
    if any(len(action) != 7 or not all(math.isfinite(value) for value in action) for action in actions):
        raise ValueError("LIBERO expects finite 7-dimensional actions")
    return actions


def write_json(path, payload):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Single-task pi0.5 LIBERO pick-and-place demo")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--suite", default="libero_spatial", choices=["libero_spatial", "libero_object", "libero_goal", "libero_10"])
    parser.add_argument("--task-id", type=int, default=0)
    parser.add_argument("--episodes", type=int, default=3)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--replan-steps", type=int, default=5)
    parser.add_argument("--max-steps", type=int, default=300)
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--list-tasks", action="store_true")
    parser.add_argument("--smoke-test", action="store_true", help="Render only; never counts as model evaluation")
    args = parser.parse_args(argv)
    if min(args.episodes, args.replan_steps, args.max_steps) < 1 or args.task_id < 0:
        parser.error("Episode, step and replan counts must be positive; task-id must be non-negative")
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    return args


def run(args):
    import imageio
    from libero.libero import benchmark, get_libero_path
    from libero.libero.envs import OffScreenRenderEnv
    import numpy as np
    from openpi_client import image_tools
    from openpi_client.websocket_client_policy import WebsocketClientPolicy

    np.random.seed(args.seed)
    suite = benchmark.get_benchmark_dict()[args.suite]()
    if args.list_tasks:
        for task_id in range(suite.n_tasks):
            print(f"{task_id}: {suite.get_task(task_id).language}")
        return 0
    if args.task_id >= suite.n_tasks:
        raise ValueError(f"Task ID must be below {suite.n_tasks}")
    task = suite.get_task(args.task_id)
    initial_states = suite.get_task_init_states(args.task_id)
    if args.episodes > len(initial_states):
        raise ValueError("Requested more episodes than available benchmark initial states")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    output = args.output.resolve() / run_id
    output.mkdir(parents=True)
    report = {
        "task": task.language, "suite": args.suite, "task_id": args.task_id,
        "seed": args.seed, "replan_steps": args.replan_steps,
        "max_steps": args.max_steps, "requested_episodes": args.episodes,
        "checkpoint": CHECKPOINT, "openpi_commit": OPENPI_COMMIT,
        "mode": "render_smoke_test" if args.smoke_test else "pi05_policy",
        "episodes": [], "status": "running",
    }
    report_path = output / "results.json"
    write_json(report_path, report)
    logging.info("Task: %s; artifacts: %s", task.language, output)
    env = None
    try:
        client = None if args.smoke_test else WebsocketClientPolicy(args.host, args.port)
        env = OffScreenRenderEnv(
            bddl_file_name=str(Path(get_libero_path("bddl_files")) / task.problem_folder / task.bddl_file),
            camera_heights=256, camera_widths=256,
        )
        env.seed(args.seed)
        for episode_idx in range(args.episodes):
            env.reset()
            observation = env.set_init_state(initial_states[episode_idx])
            for _ in range(10):
                observation, _, _, _ = env.step(DUMMY_ACTION)
            if client is not None:
                client.reset()
            action_plan = deque()
            latencies = []
            steps = 0
            success = False
            error = None
            video = output / f"episode_{episode_idx:03d}.mp4"
            trajectory = output / f"episode_{episode_idx:03d}_actions.jsonl"
            started = time.perf_counter()
            try:
                with imageio.get_writer(str(video), fps=20) as writer, trajectory.open("w") as action_file:
                    for step_idx in range(30 if args.smoke_test else args.max_steps):
                        image = np.ascontiguousarray(observation["agentview_image"][::-1, ::-1])
                        wrist = np.ascontiguousarray(observation["robot0_eye_in_hand_image"][::-1, ::-1])
                        writer.append_data(np.concatenate([image, wrist], axis=1))
                        if not action_plan:
                            if args.smoke_test:
                                action_plan.append(DUMMY_ACTION)
                            else:
                                state = np.concatenate([
                                    observation["robot0_eef_pos"],
                                    quaternion_to_axis_angle(observation["robot0_eef_quat"]),
                                    observation["robot0_gripper_qpos"],
                                ])
                                request = {
                                    "observation/image": image_tools.convert_to_uint8(image_tools.resize_with_pad(image, 224, 224)),
                                    "observation/wrist_image": image_tools.convert_to_uint8(image_tools.resize_with_pad(wrist, 224, 224)),
                                    "observation/state": state,
                                    "prompt": str(task.language),
                                }
                                inference_started = time.perf_counter()
                                response = client.infer(request)
                                latencies.append(time.perf_counter() - inference_started)
                                action_plan.extend(checked_actions(response["actions"], args.replan_steps))
                        action = action_plan.popleft()
                        action_file.write(json.dumps({"step": step_idx, "action": action}) + "\n")
                        observation, _, done, _ = env.step(action)
                        steps = step_idx + 1
                        if done:
                            success = not args.smoke_test
                            break
                    writer.append_data(np.concatenate([
                        observation["agentview_image"][::-1, ::-1],
                        observation["robot0_eye_in_hand_image"][::-1, ::-1],
                    ], axis=1))
            except Exception as exception:
                error = f"{type(exception).__name__}: {exception}"
                logging.exception("Episode failed")
            episode = {
                "episode": episode_idx, "initial_state_index": episode_idx,
                "success": success if not args.smoke_test else None,
                "steps": steps, "wall_seconds": time.perf_counter() - started,
                "inference_calls": len(latencies), "inference_seconds": latencies,
                "video": video.name, "actions": trajectory.name, "error": error,
            }
            report["episodes"].append(episode)
            write_json(report_path, report)
            logging.info("Episode %d: success=%s steps=%d error=%s", episode_idx, episode["success"], steps, error)
            if error:
                raise RuntimeError(error)
        report["status"] = "completed"
        if not args.smoke_test:
            report["success_rate"] = sum(episode["success"] for episode in report["episodes"]) / args.episodes
    except Exception as exception:
        report["status"] = "error"
        report["error"] = f"{type(exception).__name__}: {exception}"
        raise
    finally:
        write_json(report_path, report)
        if env is not None:
            env.close()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    os.environ.setdefault("MUJOCO_GL", "egl")
    raise SystemExit(run(parse_args()))
