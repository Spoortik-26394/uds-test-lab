# UDS Test Lab

[![Tests](https://github.com/Spoortik-26394/uds-test-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/Spoortik-26394/uds-test-lab/actions/workflows/tests.yml)

**Which way of testing finds the most diagnostic bugs, and how many steps does it need?**

To measure this, I used a small virtual ECU that speaks UDS (ISO 14229), planted 10 bugs in it one at a time, and let four testers look for them.

![Average bugs found against steps, for four testers](docs/results.png)

## What I found

- **14 hand-written tests found 5 of the 10 bugs in 54 steps.** They were the quickest, but missed bugs that need an unusual order, such as sending a used key again.
- **A tester that plans its way through the ECU's states found all 10 in every run.** It needed about 300 steps for the hardest ones.
- **Random requests, and simply tracking the state, often missed the lockout bugs.** Three wrong keys in a row rarely happen by chance.
- **No tester raised a false alarm** on the correct ECU.

So the two approaches work best together: hand-written tests for quick feedback, and planning for sequences people don't think of.

| Planted bug | Hand-written | Random | State-tracking | Planning |
|---|---|---|---|---|
| The seed never changes | step 30 | 100%, 100 | 100%, 83 | 100%, 36 |
| A used seed works twice | missed | 87%, 395 | 95%, 276 | 100%, 91 |
| Stays unlocked after a session change | step 54 | 93%, 254 | 100%, 198 | 100%, 68 |
| The session never times out | step 48 | 100%, 23 | 100%, 19 | 100%, 19 |
| An old seed survives a session change | missed | 100%, 105 | 100%, 68 | 100%, 59 |
| A new seed resets the wrong-key count | step 33 | 30%, >1000 | 46%, >1000 | 100%, 304 |
| A session change clears the lockout | missed | 30%, >1000 | 46%, >1000 | 100%, 304 |
| Asking for a seed is enough to write | missed | 99%, 143 | 100%, 101 | 100%, 38 |
| A right key doesn't reset the wrong-key count | missed | 37%, >1000 | 73%, 812 | 100%, 263 |
| 121 km/h accepted, maximum is 120 | step 21 | 44%, >1000 | 65%, 786 | 100%, 158 |

Percentages are the share of 200 runs that found the bug within 1000 steps. The number after it is the typical (median) steps needed. A step is one request or one wait.

## How it works

1. `ecu.py`: the correct virtual ECU, with services `0x10`, `0x22`, `0x27`, `0x2E` and `0x3E`
2. `bugs.py`: ten versions of it, each with one bug
3. `checker.py`: sends every request to the ECU under test and to a correct one, and compares the replies
4. `testers.py`: the four testers. None of them knows which bug is planted

| Tester | How it chooses the next step |
|---|---|
| Hand-written | Follows 14 fixed tests, one for each rule |
| Random | Picks any action |
| State-tracking | Picks what it has tried least in the current state |
| Planning | Finds the nearest thing it has tried least, in any state it knows how to reach |

## Run it

Needs Python 3.9 or newer. On Windows:

```
python -m venv .venv
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest
.venv\Scripts\python demo.py
.venv\Scripts\python show_bugs.py
.venv\Scripts\python experiment.py
```

On Mac or Linux, use `.venv/bin/python` instead. To redraw the chart, install `matplotlib` and run `make_chart.py`.

## Limitations

- There are only 10 bugs, and they were chosen and planted for this study. Real bugs may be different.
- The hand-written tests were written from the ECU's rules by someone who already knew the bugs. Another engineer's list could find more or fewer.
- State-tracking and planning use a correct ECU as their model. A real project has to build that model first.
- Testing from a model is an established idea. What this project adds is a small, repeatable comparison.
- Timing is simulated, and there is no CAN bus or transport layer. Suppressed positive responses aren't supported.
- The secret, the key method, the data and all limits are invented. Nothing here comes from a real ECU.

Built with the help of AI coding tools.
