"""A small virtual ECU that answers UDS (ISO 14229) requests.

Everything here is invented for study: the secret, the key method and the limits.
"""
import hashlib
import hmac
import secrets
import time

# Service IDs. A positive response is the service ID + 0x40.
SESSION_CONTROL = 0x10
SECURITY_ACCESS = 0x27
TESTER_PRESENT = 0x3E
READ_DATA = 0x22
WRITE_DATA = 0x2E

# Diagnostic sessions
DEFAULT_SESSION = 0x01
EXTENDED_SESSION = 0x03

# Negative response codes (NRCs)
SERVICE_NOT_SUPPORTED = 0x11
SUBFUNCTION_NOT_SUPPORTED = 0x12
WRONG_LENGTH = 0x13
REQUEST_SEQUENCE_ERROR = 0x24
REQUEST_OUT_OF_RANGE = 0x31
SECURITY_ACCESS_DENIED = 0x33
INVALID_KEY = 0x35
TOO_MANY_ATTEMPTS = 0x36
DELAY_NOT_EXPIRED = 0x37
SERVICE_NOT_SUPPORTED_IN_SESSION = 0x7F

# Data the ECU stores. Each item has a 2-byte data identifier (DID).
VIN = 0xF190          # read only
SPEED_LIMIT = 0x0101  # one byte, in km/h. Writing needs security access
MIN_SPEED_LIMIT = 30
MAX_SPEED_LIMIT = 120

# Limits chosen for this ECU
SESSION_TIMEOUT_S = 5.0
MAX_WRONG_KEYS = 3
LOCKOUT_S = 10.0
SEED_LENGTH = 4

DEMO_SECRET = b"public demo secret, not from any real ECU"


def key_from_seed(seed: bytes) -> bytes:
    """The tester and the ECU both run this. Only the seed and key are ever sent."""
    return hmac.new(DEMO_SECRET, seed, hashlib.sha256).digest()[:SEED_LENGTH]


class NegativeResponse(Exception):
    """Raised by a service to refuse a request."""

    def __init__(self, nrc: int):
        super().__init__(f"NRC 0x{nrc:02X}")
        self.nrc = nrc


class VirtualEcu:
    def __init__(self, clock=time.monotonic):
        # Tests pass in their own clock, so they never have to wait for real.
        self._clock = clock
        self._last_request = clock()
        self.session = DEFAULT_SESSION
        self.unlocked = False
        self._seed = None  # the seed waiting for its key
        self._wrong_keys = 0
        self._locked_until = None
        self._data = {VIN: b"TESTVIN0000000001", SPEED_LIMIT: bytes([90])}

    def handle(self, request: bytes) -> bytes:
        """Take one request and return one response. Empty means no response."""
        if not request:
            return b""
        self._check_session_timeout()

        service = request[0]
        try:
            if service == SESSION_CONTROL:
                data = self._session_control(request)
            elif service == SECURITY_ACCESS:
                data = self._security_access(request)
            elif service == TESTER_PRESENT:
                data = self._tester_present(request)
            elif service == READ_DATA:
                data = self._read_data(request)
            elif service == WRITE_DATA:
                data = self._write_data(request)
            else:
                raise NegativeResponse(SERVICE_NOT_SUPPORTED)
        except NegativeResponse as refusal:
            return bytes([0x7F, service, refusal.nrc])
        return bytes([service + 0x40]) + data

    # --- Sessions ------------------------------------------------------------

    def _check_session_timeout(self):
        now = self._clock()
        if self.session != DEFAULT_SESSION and now - self._last_request >= SESSION_TIMEOUT_S:
            self._enter_session(DEFAULT_SESSION)
        self._last_request = now

    def _enter_session(self, session: int):
        """Every session change locks security again and cancels an unused seed."""
        self.session = session
        self.unlocked = False
        self._seed = None
        # The wrong-key count and the lockout stay. Otherwise changing session
        # would be an easy way around them.

    def _session_control(self, request: bytes) -> bytes:
        if len(request) != 2:
            raise NegativeResponse(WRONG_LENGTH)
        session = request[1]
        if session not in (DEFAULT_SESSION, EXTENDED_SESSION):
            raise NegativeResponse(SUBFUNCTION_NOT_SUPPORTED)
        self._enter_session(session)
        # Response times the ECU promises: 50 ms, and 5000 ms (sent in 10 ms steps).
        return bytes([session, 0x00, 0x32, 0x01, 0xF4])

    def _tester_present(self, request: bytes) -> bytes:
        if len(request) != 2:
            raise NegativeResponse(WRONG_LENGTH)
        if request[1] != 0x00:
            raise NegativeResponse(SUBFUNCTION_NOT_SUPPORTED)
        return bytes([0x00])

    # --- Reading and writing data --------------------------------------------

    def _read_data(self, request: bytes) -> bytes:
        if len(request) != 3:  # this ECU reads one item at a time
            raise NegativeResponse(WRONG_LENGTH)
        did = int.from_bytes(request[1:3], "big")
        if did not in self._data:
            raise NegativeResponse(REQUEST_OUT_OF_RANGE)
        return request[1:3] + self._data[did]

    def _write_data(self, request: bytes) -> bytes:
        if self.session == DEFAULT_SESSION:
            raise NegativeResponse(SERVICE_NOT_SUPPORTED_IN_SESSION)
        if len(request) < 4:
            raise NegativeResponse(WRONG_LENGTH)
        did = int.from_bytes(request[1:3], "big")
        if did != SPEED_LIMIT:
            raise NegativeResponse(REQUEST_OUT_OF_RANGE)
        if not self.unlocked:
            raise NegativeResponse(SECURITY_ACCESS_DENIED)
        if len(request) != 4:
            raise NegativeResponse(WRONG_LENGTH)
        if not MIN_SPEED_LIMIT <= request[3] <= MAX_SPEED_LIMIT:
            raise NegativeResponse(REQUEST_OUT_OF_RANGE)
        self._data[did] = request[3:]
        return request[1:3]

    # --- Security access -----------------------------------------------------

    def _security_access(self, request: bytes) -> bytes:
        if self.session == DEFAULT_SESSION:
            raise NegativeResponse(SERVICE_NOT_SUPPORTED_IN_SESSION)
        if len(request) < 2:
            raise NegativeResponse(WRONG_LENGTH)
        if request[1] == 0x01:
            return self._send_seed(request)
        if request[1] == 0x02:
            return self._check_key(request)
        raise NegativeResponse(SUBFUNCTION_NOT_SUPPORTED)

    def _send_seed(self, request: bytes) -> bytes:
        if len(request) != 2:
            raise NegativeResponse(WRONG_LENGTH)
        if self.unlocked:
            return bytes([0x01]) + bytes(SEED_LENGTH)  # all zeros: already unlocked
        if self._locked_until is not None:
            if self._clock() < self._locked_until:
                raise NegativeResponse(DELAY_NOT_EXPIRED)
            self._locked_until = None
            self._wrong_keys = 0
        self._seed = self._new_seed()
        return bytes([0x01]) + self._seed

    def _check_key(self, request: bytes) -> bytes:
        if len(request) != 2 + SEED_LENGTH:
            raise NegativeResponse(WRONG_LENGTH)
        if self._seed is None:
            raise NegativeResponse(REQUEST_SEQUENCE_ERROR)

        expected = key_from_seed(self._seed)
        self._seed = None  # a seed works once, whether the key is right or wrong

        if hmac.compare_digest(request[2:], expected):
            self.unlocked = True
            self._wrong_keys = 0
            return bytes([0x02])

        self._wrong_keys += 1
        if self._wrong_keys >= MAX_WRONG_KEYS:
            self._locked_until = self._clock() + LOCKOUT_S
            raise NegativeResponse(TOO_MANY_ATTEMPTS)
        raise NegativeResponse(INVALID_KEY)

    @staticmethod
    def _new_seed() -> bytes:
        while True:
            seed = secrets.token_bytes(SEED_LENGTH)
            if any(seed):  # all zeros would mean "already unlocked"
                return seed
