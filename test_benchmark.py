import json
from pathlib import Path
import tempfile
import unittest

import benchmark


class BenchmarkTests(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(benchmark.percentile([1, 3, 2], 0.5), 2)
        self.assertAlmostEqual(benchmark.percentile([0, 10], 0.95), 9.5)
        self.assertIsNone(benchmark.percentile([], 0.5))

    def test_wilson_interval(self):
        lower, upper = benchmark.wilson_interval(3, 3)
        self.assertLess(lower, 0.5)
        self.assertAlmostEqual(upper, 1)
        self.assertIsNone(benchmark.wilson_interval(0, 0))

    def test_metrics(self):
        episodes = [{"success": True, "steps": 10, "inference_seconds": [10, 0.05], "wall_seconds": 11},
                    {"success": False, "steps": 20, "inference_seconds": [0.1], "wall_seconds": 2}]
        result = benchmark.metrics(episodes)
        self.assertEqual(result["success_rate"], 0.5)
        self.assertEqual(result["mean_success_steps"], 10)
        self.assertEqual(result["inference_excluding_each_episode_first_median_seconds"], 0.05)

    def test_aggregation_and_pairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for variant, success, interval in [("main_libero_spatial", True, 5), ("sensitivity_replan1", False, 1)]:
                target = root / variant / "task_00" / "run"
                target.mkdir(parents=True)
                report = {"mode": "pi05_policy", "suite": "libero_spatial", "task_id": 0, "task": "test",
                    "status": "completed", "max_steps": 220, "replan_steps": interval,
                    "episodes": [{"success": success, "steps": 10, "wall_seconds": 1, "inference_seconds": [0.1, 0.05],
                                  "initial_state_index": 0, "episode": 0, "video": "episode.mp4", "error": None}]}
                (target / "results.json").write_text(json.dumps(report))
            result = benchmark.aggregate(root)
            self.assertEqual(result["main_overall"]["episodes"], 1)
            self.assertEqual(result["sensitivity"]["paired_outcomes"]["only_replan5_success"], 1)
            self.assertEqual(len(result["failures"]), 1)
            self.assertTrue((root / "REPORT.md").exists())
            self.assertTrue((root / "task_results.csv").exists())


if __name__ == "__main__":
    unittest.main()
