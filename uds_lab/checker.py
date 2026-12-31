"""Finds wrong replies by comparing an ECU with a correct one.

The checker sees only requests and replies. It never looks inside the ECU under test.
"""
from uds_lab.ecu import SEED_LENGTH, SESSION_TIMEOUT_S, VirtualEcu, key_from_seed

SEED_REPLY = bytes.fromhex("6701")
NO_SEED = bytes(SEED_LENGTH)


class FakeClock:
    """Time that moves only when told to, so nothing has to wait for real."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class Checker:
    """Sends each request to both ECUs. `problem` describes the first wrong reply."""

    def __init__(self, ecu_class):
        self.clock = FakeClock()
        self._ecu = ecu_class(self.clock)
        self._correct = VirtualEcu(self.clock)
        self._seen_seeds = set()
        self._seed = NO_SEED
        self.requests = 0
        self.problem = None

    def send(self, request: bytes) -> bytes:
        self.requests += 1
        reply = self._ecu.handle(request)
        expected = self._correct.handle(request)
        if self.problem is None:
            self.problem = self._compare(reply, expected)
        if reply[:2] == SEED_REPLY:
            self._seed = reply[2:]
        return reply

    def _compare(self, reply, expected):
        new_seed = expected[:2] == SEED_REPLY and expected[2:] != NO_SEED
        if not new_seed:
            if reply != expected:
                return f"expected {show(expected)}, got {show(reply)}"
            return None

        # Seeds are random, so the two can't be equal. Check the rules for a seed instead.
        seed = reply[2:]
        if reply[:2] != SEED_REPLY or len(seed) != SEED_LENGTH or seed == NO_SEED:
            return f"expected a new seed, got {show(reply)}"
        if seed in self._seen_seeds:
            return f"seed {show(seed)} was given before"
        self._seen_seeds.add(seed)
        self._correct._seed = seed  # from here on, both ECUs expect the same key
        return None

    def expected_state(self):
        """The state a correct ECU would be in now. It says nothing about the ECU under test."""
        ecu = self._correct
        timed_out = self.clock.now - ecu._last_request >= SESSION_TIMEOUT_S
        locked_out = ecu._locked_until is not None and self.clock.now < ecu._locked_until
        return ecu.session, timed_out, ecu.unlocked, ecu._seed is not None, ecu._wrong_keys, locked_out

    # --- What a tester can do. The three test methods will all use these. ---

    def do(self, action: str) -> bytes:
        if action == "wait 5 s":
            self.clock.now += 5
            return b""
        if action == "wait 10 s":
            self.clock.now += 10
            return b""
        if action == "right key":
            return self.send(bytes.fromhex("2702") + key_from_seed(self._seed))
        if action == "wrong key":
            key = key_from_seed(self._seed)
            return self.send(bytes.fromhex("2702") + bytes([key[0] ^ 0xFF]) + key[1:])
        return self.send(REQUESTS[action])


REQUESTS = {
    "default session": bytes.fromhex("1001"),
    "extended session": bytes.fromhex("1003"),
    "tester present": bytes.fromhex("3E00"),
    "ask for seed": bytes.fromhex("2701"),
    "read limit": bytes.fromhex("220101"),
    "write 80": bytes.fromhex("2E010150"),
    "write 120": bytes.fromhex("2E010178"),
    "write 121": bytes.fromhex("2E010179"),
}
ACTIONS = list(REQUESTS) + ["right key", "wrong key", "wait 5 s", "wait 10 s"]


def show(data: bytes) -> str:
    return data.hex(" ").upper() or "no reply"
