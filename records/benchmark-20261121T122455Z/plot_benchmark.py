import argparse
import json
from pathlib import Path


def plot(root):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot

    summary = json.loads((root / "summary.json").read_text())
    suites = summary["main_suites"]
    controls = summary["sensitivity"]
    figure, axes = pyplot.subplots(1, 2, figsize=(11, 4.5), constrained_layout=True)
    groups = [
        (axes[0], [(name.replace("libero_", ""), values) for name, values in suites.items()],
         "Main evaluation: 40 tasks, 5 initial states each"),
        (axes[1], [("replan=5", controls["matched_replan5"]), ("replan=1", controls["replan1"])],
         "Matched Spatial states: same-model sensitivity"),
    ]
    for axis, entries, title in groups:
        heights = [values["success_rate"] * 100 if values["success_rate"] is not None else 0 for _, values in entries]
        bars = axis.bar([name for name, _ in entries], heights, color=["#2678b2", "#40a582", "#a17ac7", "#e79835"][:len(entries)])
        for bar, (_, values), height in zip(bars, entries, heights):
            axis.text(bar.get_x() + bar.get_width() / 2, height + 2,
                      f"{values['successes']}/{values['episodes']}\n{height:.1f}%", ha="center", fontsize=10)
        axis.set_ylim(0, 115)
        axis.set_ylabel("Success rate (%)")
        axis.set_title(title, fontsize=11)
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=0.2)
    figure.suptitle("pi0.5 LIBERO pilot - not a 50-trial/task leaderboard reproduction", fontsize=13)
    figure.savefig(root / "success_rates.png", dpi=160)
    pyplot.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Plot the completed benchmark summary")
    parser.add_argument("output", type=Path)
    plot(parser.parse_args().output)
