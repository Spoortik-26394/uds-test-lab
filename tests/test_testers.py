import random

import pytest

from uds_lab.bugs import SeedWorksTwice, SessionNeverEnds
from uds_lab.ecu import VirtualEcu
from uds_lab.testers import hand_written, planning, random_actions, state_tracking


@pytest.mark.parametrize("tester", [hand_written, random_actions, state_tracking, planning])
def test_no_false_alarms(tester):
    assert tester(VirtualEcu, 2000, random.Random(1)) is None


@pytest.mark.parametrize("tester", [hand_written, random_actions, state_tracking, planning])
def test_finds_an_easy_bug(tester):
    assert tester(SessionNeverEnds, 2000, random.Random(1)) is not None


def test_hand_written_tests_miss_a_reused_seed():
    assert hand_written(SeedWorksTwice) is None
