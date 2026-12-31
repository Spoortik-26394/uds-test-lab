"""Shows each planted bug being caught."""
from uds_lab.checker import Checker
from uds_lab.examples import EXAMPLES

for number, (bug, actions) in enumerate(EXAMPLES.items(), start=1):
    checker = Checker(bug)
    for action in actions:
        checker.do(action)
    print(f"\n{number}. {bug.__name__}: {bug.__doc__}")
    print(f"   Steps:  {' > '.join(actions)}")
    print(f"   Caught: {checker.problem}")
