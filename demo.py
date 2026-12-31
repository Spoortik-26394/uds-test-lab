"""Shows the main security access steps. Run: python demo.py"""
from uds_lab.ecu import VirtualEcu, key_from_seed

ecu = VirtualEcu()


def send(note: str, request: bytes) -> bytes:
    response = ecu.handle(request)
    print(f"\n{note}\n  Tester -> {request.hex(' ').upper()}\n  ECU    <- {response.hex(' ').upper()}")
    return response


send("1. Ask for a seed too early: refused, wrong session (7F)", bytes.fromhex("2701"))
send("2. Enter the extended session", bytes.fromhex("1003"))
send("3. Send a key without a seed: refused, wrong order (24)", bytes.fromhex("270211223344"))
seed = send("4. Ask for a seed", bytes.fromhex("2701"))[2:]
key = key_from_seed(seed)
send("5. Send the right key: unlocked", bytes.fromhex("2702") + key)
send("6. Go back to the default session", bytes.fromhex("1001"))
print(f"\nUnlocked now? {ecu.unlocked}")
