"""One household password. Phones stay signed in through a signed cookie."""
import hashlib
import hmac
import secrets
import time

from . import db

COOKIE, PERSON = "planthub", "planthub_person"
YEAR = 365 * 24 * 3600
_failed: dict[str, list[float]] = {}


def _hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def set_password(con, password):
    salt = secrets.token_hex(16)
    db.put(con, "password", f"{salt}${_hash(password, salt)}")


def verify(con, password):
    salt, _, want = db.get(con, "password").partition("$")
    return bool(want) and hmac.compare_digest(_hash(password, salt), want)


def _sign(con, stamp):
    # The password hash is part of the key, so changing the password signs out every phone.
    key = (db.get(con, "secret") + db.get(con, "password")).encode()
    return hmac.new(key, stamp.encode(), hashlib.sha256).hexdigest()


def make_token(con):
    stamp = str(int(time.time()))
    return f"{stamp}.{_sign(con, stamp)}"


def valid(con, token):
    stamp, _, sig = (token or "").partition(".")
    return stamp.isdigit() and time.time() - int(stamp) < YEAR and \
        hmac.compare_digest(sig.encode(), _sign(con, stamp).encode())


def blocked(address):
    recent = [t for t in _failed.get(address, []) if time.time() - t < 300]
    _failed[address] = recent
    return len(recent) >= 8


def failed(address):
    _failed.setdefault(address, []).append(time.time())


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["reset"]:
        raise SystemExit("Usage: python -m app.auth reset")
    with db.session() as connection:
        db.put(connection, "password", "")
    print("Password removed. Open PlantHub now and choose a new one.")
