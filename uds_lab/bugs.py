"""Ten copies of the virtual ECU, each with ONE bug planted on purpose.

Each class changes one behavior of the correct ECU and inherits the rest.
"""
from uds_lab.ecu import DEFAULT_SESSION, VirtualEcu


class SameSeedEveryTime(VirtualEcu):
    """The seed never changes, so a recorded key works forever."""

    @staticmethod
    def _new_seed():
        return bytes.fromhex("11223344")


class SeedWorksTwice(VirtualEcu):
    """A used seed isn't thrown away."""

    def _check_key(self, request):
        seed = self._seed
        try:
            return super()._check_key(request)
        finally:
            self._seed = seed


class StaysUnlocked(VirtualEcu):
    """Changing session doesn't lock security again."""

    def _enter_session(self, session):
        unlocked = self.unlocked
        super()._enter_session(session)
        self.unlocked = unlocked


class SessionNeverEnds(VirtualEcu):
    """The session timeout is missing."""

    def _check_session_timeout(self):
        self._last_request = self._clock()


class SeedSurvivesSessionChange(VirtualEcu):
    """A seed from before the session change can still be used."""

    def _enter_session(self, session):
        seed = self._seed
        super()._enter_session(session)
        self._seed = seed


class CounterResetsOnNewSeed(VirtualEcu):
    """Asking for a seed clears the wrong-key count, so the lockout never comes."""

    def _send_seed(self, request):
        self._wrong_keys = 0
        return super()._send_seed(request)


class SessionChangeClearsLockout(VirtualEcu):
    """Changing session gets around the lockout."""

    def _enter_session(self, session):
        super()._enter_session(session)
        self._locked_until = None
        self._wrong_keys = 0


class SeedIsEnoughToWrite(VirtualEcu):
    """Writing works after asking for a seed, before any key is sent."""

    def _write_data(self, request):
        really_unlocked = self.unlocked
        self.unlocked = really_unlocked or self._seed is not None
        try:
            return super()._write_data(request)
        finally:
            self.unlocked = really_unlocked


class CounterSurvivesRightKey(VirtualEcu):
    """A right key doesn't clear the wrong-key count, so the lockout comes too early."""

    def _check_key(self, request):
        wrong_keys = self._wrong_keys
        response = super()._check_key(request)  # a wrong key raises and skips the next line
        self._wrong_keys = wrong_keys
        return response


class LimitOffByOne(VirtualEcu):
    """121 km/h is accepted, although the maximum is 120."""

    def _write_data(self, request):
        if request == bytes.fromhex("2E010179") and self.unlocked and self.session != DEFAULT_SESSION:
            return request[1:3]
        return super()._write_data(request)


ALL_BUGS = [
    SameSeedEveryTime, SeedWorksTwice, StaysUnlocked, SessionNeverEnds, SeedSurvivesSessionChange,
    CounterResetsOnNewSeed, SessionChangeClearsLockout, SeedIsEnoughToWrite, CounterSurvivesRightKey,
    LimitOffByOne,
]
