import base64
import hashlib
import math
import tempfile
from pathlib import Path
import unittest

import demo
import download_checkpoint


class DemoTests(unittest.TestCase):
    def test_identity_quaternion(self):
        self.assertEqual(demo.quaternion_to_axis_angle([0, 0, 0, 1]), [0, 0, 0])

    def test_axis_angle(self):
        result = demo.quaternion_to_axis_angle([0, 0, math.sqrt(0.5), math.sqrt(0.5)])
        self.assertAlmostEqual(result[2], math.pi / 2)

    def test_quaternion_clipping(self):
        self.assertEqual(demo.quaternion_to_axis_angle([0, 0, 0, 1.000001]), [0, 0, 0])

    def test_bad_quaternion(self):
        with self.assertRaises(ValueError):
            demo.quaternion_to_axis_angle([0, 0, 0, math.nan])

    def test_action_chunk(self):
        self.assertEqual(demo.checked_actions([[0] * 7] * 50, 5), [[0.0] * 7] * 5)

    def test_bad_actions(self):
        for actions, interval in [([[0] * 7], 5), ([[0] * 6], 1), ([[math.nan] * 7], 1), ([[0] * 7], 0)]:
            with self.subTest(actions=actions, interval=interval), self.assertRaises(ValueError):
                demo.checked_actions(actions, interval)

    def test_defaults(self):
        self.assertFalse(demo.parse_args([]).smoke_test)
        self.assertEqual(demo.parse_args([]).host, "127.0.0.1")

    def test_json_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.json"
            demo.write_json(path, {"status": "running"})
            demo.write_json(path, {"status": "completed"})
            self.assertIn("completed", path.read_text())
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_official_checkpoint_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory)
            (destination / "params").mkdir()
            content = b"test weights"
            (destination / "params" / "weights").write_bytes(content)
            item = {
                "name": download_checkpoint.PREFIX + "params/weights",
                "size": str(len(content)),
                "md5Hash": base64.b64encode(hashlib.md5(content).digest()).decode(),
            }
            download_checkpoint.download_file(item, destination)
            item["md5Hash"] = "incorrect"
            with self.assertRaisesRegex(ValueError, "MD5 mismatch"):
                download_checkpoint.download_file(item, destination)

    def test_unsafe_checkpoint_path(self):
        with self.assertRaisesRegex(ValueError, "Unsafe object path"):
            download_checkpoint.download_file({"name": download_checkpoint.PREFIX + "../escape"}, Path("unused"))


if __name__ == "__main__":
    unittest.main()
