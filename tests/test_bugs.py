import random

import pytest

from uds_lab.bugs import ALL_BUGS
from uds_lab.checker import ACTIONS, Checker
from uds_lab.ecu import VirtualEcu
from uds_lab.examples import EXAMPLES


def run(ecu_class, actions):
    checker = Checker(ecu_class)
    for action in actions:
        checker.do(action)
    return checker.problem


def test_every_bug_has_an_example():
    assert set(EXAMPLES) == set(ALL_BUGS)


@pytest.mark.parametrize("bug", ALL_BUGS)
def test_checker_catches_the_bug(bug):
    actions = EXAMPLES[bug]
    assert run(bug, actions) is not None
    # The last step is the one that shows it. Before that, the ECU looks fine.
    assert run(bug, actions[:-1]) is None


def test_no_false_alarms_on_the_correct_ecu():
    rng = random.Random(1)
    for _ in range(200):
        assert run(VirtualEcu, rng.choices(ACTIONS, k=50)) is None
