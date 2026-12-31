"""For each planted bug, a short list of actions that reveals it."""
from uds_lab.bugs import (
    CounterResetsOnNewSeed, CounterSurvivesRightKey, LimitOffByOne, SameSeedEveryTime, SeedIsEnoughToWrite,
    SeedSurvivesSessionChange, SeedWorksTwice, SessionChangeClearsLockout, SessionNeverEnds, StaysUnlocked,
)

EXTENDED = ["extended session"]
UNLOCK = ["ask for seed", "right key"]
WRONG_TRY = ["ask for seed", "wrong key"]

EXAMPLES = {
    SameSeedEveryTime: EXTENDED + ["ask for seed", "ask for seed"],
    SeedWorksTwice: EXTENDED + UNLOCK + ["right key"],
    StaysUnlocked: EXTENDED + UNLOCK + EXTENDED + ["write 80"],
    SessionNeverEnds: EXTENDED + ["wait 5 s", "ask for seed"],
    SeedSurvivesSessionChange: EXTENDED + ["ask for seed"] + EXTENDED + ["right key"],
    CounterResetsOnNewSeed: EXTENDED + WRONG_TRY * 3,
    SessionChangeClearsLockout: EXTENDED + WRONG_TRY * 3 + EXTENDED + ["ask for seed"],
    SeedIsEnoughToWrite: EXTENDED + ["ask for seed", "write 80"],
    CounterSurvivesRightKey: EXTENDED + WRONG_TRY * 2 + UNLOCK + EXTENDED + WRONG_TRY,
    LimitOffByOne: EXTENDED + UNLOCK + ["write 121"],
}
