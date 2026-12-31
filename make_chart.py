"""Draws docs/results.png. Needs matplotlib. Run: python make_chart.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from experiment import MAX_STEPS, RUNS, measure
from uds_lab.bugs import ALL_BUGS
from uds_lab.testers import HAND_WRITTEN_TESTS, hand_written, planning, random_actions, state_tracking

INK, QUIET, GRID = "#191919", "#666666", "#e6e6e6"


def average_found(results, last_step):
    """Average number of bugs found by each step, from 0 to last_step."""
    totals = [0] * (last_step + 1)
    for steps in results:
        if steps is not None:
            totals[steps] += 1
    found, line = 0, []
    for total in totals:
        found += total
        line.append(found / RUNS)
    return line


fig, ax = plt.subplots(figsize=(9, 5.2), dpi=160)
for name, tester, color in [
    ("Planning", planning, "#257de0"),
    ("State-tracking", state_tracking, "#f47230"),
    ("Random", random_actions, "#00b894"),
]:
    line = average_found([steps for bug in ALL_BUGS for steps in measure(tester, bug)], MAX_STEPS)
    ax.plot(line, color=color, linewidth=2, solid_capstyle="round")
    ax.plot(MAX_STEPS, line[-1], "o", color=color, markersize=8, markeredgecolor="white", markeredgewidth=2, clip_on=False)
    ax.annotate(f"{name}: {line[-1]:.1f}", (MAX_STEPS, line[-1]), xytext=(10, 0), textcoords="offset points",
                va="center", color=INK, fontsize=11)

last = sum(len(test) for test in HAND_WRITTEN_TESTS)
line = average_found([hand_written(bug) for bug in ALL_BUGS] * RUNS, last)
ax.plot(line, color="#f2a600", linewidth=2)
ax.plot(last, line[-1], "o", color="#f2a600", markersize=8, markeredgecolor="white", markeredgewidth=2)
ax.annotate(f"Hand-written: {line[-1]:.0f}\n(done at step {last})", (last, line[-1]), xytext=(8, 9),
            color=INK, fontsize=11, va="center",
            arrowprops={"arrowstyle": "-", "color": QUIET, "linewidth": 1, "shrinkB": 6, "relpos": (0.32, 0)})

ax.set_xlim(0, MAX_STEPS)
ax.set_ylim(0, 10.3)
ax.set_yticks(range(0, 11, 2))
ax.set_xlabel("Steps (requests and waits)", color=QUIET)
ax.set_ylabel("Average bugs found, out of 10", color=QUIET)
ax.grid(axis="y", color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.tick_params(colors=QUIET, length=0)
for side, spine in ax.spines.items():
    spine.set_visible(side == "bottom")
    spine.set_color(GRID)
fig.suptitle("Planning found every bug; hand-written tests found half, but fastest", x=0.07, ha="left",
             color=INK, fontsize=14, fontweight="bold")
fig.text(0.07, 0.905, f"Average of {RUNS} runs for each of 10 planted bugs", color=QUIET, fontsize=11)
fig.subplots_adjust(left=0.07, right=0.82, top=0.86, bottom=0.11)
fig.savefig("docs/results.png", facecolor="white")
