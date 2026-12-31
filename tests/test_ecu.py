import pytest

from uds_lab.ecu import EXTENDED_SESSION, LOCKOUT_S, SESSION_TIMEOUT_S, VirtualEcu, key_from_seed

WRONG_KEY = bytes.fromhex("2702") + b"nope"


class FakeClock:
    """Time that moves only when a test says so."""

    now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def ecu(clock):
    return VirtualEcu(clock)


def send(ecu, text):
    return ecu.handle(bytes.fromhex(text)).hex(" ").upper()


def get_seed(ecu):
    return ecu.handle(bytes.fromhex("2701"))[2:]


def unlock(ecu):
    return ecu.handle(bytes.fromhex("2702") + key_from_seed(get_seed(ecu)))


def lock_out(ecu):
    for _ in range(3):
        get_seed(ecu)
        response = ecu.handle(WRONG_KEY)
    return response


# --- Sessions ---

def test_starts_in_default_session_and_enters_extended(ecu):
    assert ecu.session == 0x01
    assert send(ecu, "10 03") == "50 03 00 32 01 F4"
    assert ecu.session == EXTENDED_SESSION


@pytest.mark.parametrize("request_text, response", [
    ("10 05", "7F 10 12"),     # unknown session
    ("10", "7F 10 13"),        # too short
    ("10 03 00", "7F 10 13"),  # too long
    ("99", "7F 99 11"),        # unknown service
    ("27 01", "7F 27 7F"),     # security access in the default session
])
def test_refuses_bad_requests(ecu, request_text, response):
    assert send(ecu, request_text) == response


def test_session_times_out_and_locks(ecu, clock):
    send(ecu, "10 03")
    unlock(ecu)
    clock.now += SESSION_TIMEOUT_S
    assert send(ecu, "27 01") == "7F 27 7F"
    assert not ecu.unlocked


def test_requests_keep_the_session_alive(ecu, clock):
    send(ecu, "10 03")
    for _ in range(3):
        clock.now += SESSION_TIMEOUT_S - 1
        assert len(get_seed(ecu)) == 4


# --- Security access ---

def test_right_key_unlocks(ecu):
    send(ecu, "10 03")
    assert unlock(ecu) == bytes.fromhex("6702")
    assert ecu.unlocked
    assert send(ecu, "27 01") == "67 01 00 00 00 00"  # already unlocked


def test_key_without_seed_is_refused(ecu):
    send(ecu, "10 03")
    assert send(ecu, "27 02 11 22 33 44") == "7F 27 24"


def test_wrong_key_is_refused(ecu):
    send(ecu, "10 03")
    get_seed(ecu)
    assert ecu.handle(WRONG_KEY).hex() == "7f2735"
    assert not ecu.unlocked


def test_seed_is_new_each_time_and_works_once(ecu):
    send(ecu, "10 03")
    first = get_seed(ecu)
    assert get_seed(ecu) != first
    old_key = bytes.fromhex("2702") + key_from_seed(first)
    assert ecu.handle(old_key).hex() == "7f2735"
    assert ecu.handle(old_key).hex() == "7f2724"


def test_three_wrong_keys_start_the_lockout(ecu, clock):
    send(ecu, "10 03")
    assert lock_out(ecu).hex() == "7f2736"
    assert send(ecu, "27 01") == "7F 27 37"
    clock.now += LOCKOUT_S
    send(ecu, "10 03")  # the session timed out while waiting
    assert unlock(ecu) == bytes.fromhex("6702")


def test_changing_session_locks_but_does_not_clear_the_lockout(ecu):
    send(ecu, "10 03")
    unlock(ecu)
    send(ecu, "10 03")
    assert not ecu.unlocked
    lock_out(ecu)
    send(ecu, "10 01")
    send(ecu, "10 03")
    assert send(ecu, "27 01") == "7F 27 37"


def test_changing_session_cancels_the_seed(ecu):
    send(ecu, "10 03")
    seed = get_seed(ecu)
    send(ecu, "10 03")
    assert ecu.handle(bytes.fromhex("2702") + key_from_seed(seed)).hex() == "7f2724"


# --- Tester present ---

@pytest.mark.parametrize("request_text, response", [
    ("3E 00", "7E 00"),
    ("3E 05", "7F 3E 12"),
    ("3E", "7F 3E 13"),
])
def test_tester_present(ecu, request_text, response):
    assert send(ecu, request_text) == response


# --- Reading and writing data ---
# DID 01 01 is the speed limit. 5A is 90 km/h, 50 is 80 km/h.

@pytest.mark.parametrize("request_text, response", [
    ("22 01 01", "62 01 01 5A"),
    ("22 12 34", "7F 22 31"),        # unknown DID
    ("22 01", "7F 22 13"),           # too short
    ("2E 01 01 50", "7F 2E 7F"),     # writing in the default session
])
def test_data_in_default_session(ecu, request_text, response):
    assert send(ecu, request_text) == response


def test_reads_vin(ecu):
    assert ecu.handle(bytes.fromhex("22F190"))[3:] == b"TESTVIN0000000001"


def test_write_needs_unlock(ecu):
    send(ecu, "10 03")
    assert send(ecu, "2E 01 01 50") == "7F 2E 33"
    assert send(ecu, "22 01 01") == "62 01 01 5A"  # unchanged
    unlock(ecu)
    assert send(ecu, "2E 01 01 50") == "6E 01 01"
    assert send(ecu, "22 01 01") == "62 01 01 50"


@pytest.mark.parametrize("request_text, response", [
    ("2E 01 01", "7F 2E 13"),        # no value
    ("2E 01 01 50 50", "7F 2E 13"),  # too long
    ("2E 01 01 1D", "7F 2E 31"),     # 29 km/h, below the minimum
    ("2E 01 01 79", "7F 2E 31"),     # 121 km/h, above the maximum
    ("2E F1 90 41", "7F 2E 31"),     # the VIN is read only
])
def test_refuses_bad_writes(ecu, request_text, response):
    send(ecu, "10 03")
    unlock(ecu)
    assert send(ecu, request_text) == response


def test_write_is_locked_again_after_session_change(ecu):
    send(ecu, "10 03")
    unlock(ecu)
    send(ecu, "10 03")
    assert send(ecu, "2E 01 01 50") == "7F 2E 33"
