"""Compares the four testers on every planted bug. Run: python experiment.py"""
import random
from statistics import median

from uds_lab.bugs import ALL_BUGS
from uds_lab.ecu import VirtualEcu
from uds_lab.testers import hand_written, planning, random_actions, state_tracking

RUNS = 200
MAX_STEPS = 1000


def measure(tester, ecu_class):
    """Runs a tester many times, because luck changes the result each time."""
    return [tester(ecu_class, MAX_STEPS, random.Random(run)) for run in range(RUNS)]


def cell(results):
    found = [steps for steps in results if steps is not None]
    if not found:
        return "missed"
    # A run that found nothing counts as slower than any run that did.
    middle = median(steps if steps is not None else float("inf") for steps in results)
    typical = f"{middle:.0f}" if middle != float("inf") else f">{MAX_STEPS}"
    share = 100 * len(found) // RUNS  # rounded down, so 100% means every run
    return f"{share}%, {typical}"


def main():
    print(f"{RUNS} runs for each bug, up to {MAX_STEPS} steps in each run.")
    print("Each cell: share of runs that found the bug, then the typical (median) steps needed.\n")
    print(f"{'Planted bug':<28}{'Hand-written':>14}{'Random':>14}{'State-tracking':>17}{'Planning':>14}")
    for bug in ALL_BUGS:
        by_hand = hand_written(bug)
        first = f"step {by_hand}" if by_hand else "missed"
        print(f"{bug.__name__:<28}{first:>14}{cell(measure(random_actions, bug)):>14}{cell(measure(state_tracking, bug)):>17}"
              f"{cell(measure(planning, bug)):>14}")

    false_alarms = [r for t in (hand_written, random_actions, state_tracking, planning) for r in measure(t, VirtualEcu) if r]
    print(f"\nFalse alarms on the correct ECU: {len(false_alarms)}")


if __name__ == "__main__":
    main()
