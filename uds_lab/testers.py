"""Four ways to test the ECU. None of them knows which bug is planted.

Each returns the number of steps it took to see a wrong reply, or None if it saw none.
A step is one request or one wait.
"""
import random
from collections import Counter, deque

from uds_lab.checker import ACTIONS, Checker

EXTENDED = ["extended session"]
UNLOCK = ["ask for seed", "right key"]
WRONG_TRY = ["ask for seed", "wrong key"]

# What an engineer might write from the requirements: each rule checked once.
HAND_WRITTEN_TESTS = [
    ["read limit"],
    ["ask for seed"],                                              # refused in the default session
    ["write 80"],                                                  # refused in the default session
    EXTENDED + ["tester present", "default session"],
    EXTENDED + ["write 80"],                                       # refused while locked
    EXTENDED + UNLOCK + ["write 80", "read limit"],
    EXTENDED + UNLOCK + ["write 120"],                             # highest allowed value
    EXTENDED + UNLOCK + ["write 121"],                             # just above it
    EXTENDED + ["right key"],                                      # key without a seed
    EXTENDED + WRONG_TRY,
    EXTENDED + WRONG_TRY * 3 + ["ask for seed"],                   # lockout
    EXTENDED + WRONG_TRY * 3 + ["wait 10 s"] + EXTENDED + UNLOCK,  # lockout ends
    EXTENDED + ["wait 5 s", "ask for seed"],                       # session timeout
    EXTENDED + UNLOCK + ["default session"] + EXTENDED + ["write 80"],  # locked again
]


def hand_written(ecu_class, max_steps=None, rng=None):
    """Runs a fixed list of tests, each on a freshly started ECU."""
    steps = 0
    for test in HAND_WRITTEN_TESTS:
        checker = Checker(ecu_class)
        for action in test:
            steps += 1
            checker.do(action)
            if checker.problem:
                return steps
    return None


def random_actions(ecu_class, max_steps, rng):
    """Picks any action, every time."""
    checker = Checker(ecu_class)
    for step in range(1, max_steps + 1):
        checker.do(rng.choice(ACTIONS))
        if checker.problem:
            return step
    return None


def state_tracking(ecu_class, max_steps, rng):
    """Picks the action it has tried least often in the current state."""
    checker = Checker(ecu_class)
    tried = Counter()
    for step in range(1, max_steps + 1):
        state = checker.expected_state()
        fewest = min(tried[state, action] for action in ACTIONS)
        action = rng.choice([a for a in ACTIONS if tried[state, a] == fewest])
        tried[state, action] += 1
        checker.do(action)
        if checker.problem:
            return step
    return None


def planning(ecu_class, max_steps, rng):
    """Remembers where each action leads, then heads for the nearest thing it has tried least."""
    checker = Checker(ecu_class)
    tried = Counter()
    leads_to = {}  # (state, action) -> the state it led to last time
    state = checker.expected_state()
    for step in range(1, max_steps + 1):
        action = _next_action(state, tried, leads_to, rng)
        tried[state, action] += 1
        checker.do(action)
        if checker.problem:
            return step
        new_state = checker.expected_state()
        leads_to[state, action] = new_state
        state = new_state
    return None


def _next_action(start, tried, leads_to, rng):
    """Searches outward from the current state, nearest first."""
    first_steps = {start: None}  # state -> the first action on the way there
    queue = deque([start])
    while queue:
        state = queue.popleft()
        for action in ACTIONS:
            following = leads_to.get((state, action))
            if following is not None and following not in first_steps:
                first_steps[following] = first_steps[state] or action
                queue.append(following)

    fewest = min(tried[state, action] for state in first_steps for action in ACTIONS)
    for state, first_step in first_steps.items():  # already in order of distance
        choices = [action for action in ACTIONS if tried[state, action] == fewest]
        if choices:
            return first_step or rng.choice(choices)
