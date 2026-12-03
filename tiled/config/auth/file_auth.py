# Created with Claude Opus 5.5 on 2026-12-03

"""File-based Tiled authenticator using only the Python standard library.

Users file format, one per line:
    username:scrypt$N$r$p$<salt_b64>$<hash_b64>

Add a user (prints a line to append to the users file):
    python3 file_auth.py alice
"""
import asyncio
import base64
import getpass
import hashlib
import hmac
import os
import secrets
import sys

try:
    from tiled.server.protocols import InternalAuthenticator, UserSessionState
except ImportError:  # allow running the CLI on a host without tiled installed
    InternalAuthenticator, UserSessionState = object, None

N, R, P = 2**14, 8, 1  # ~16 MiB memory per hash


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, dklen=32)
    b64 = lambda b: base64.b64encode(b).decode()
    return f"scrypt${N}${R}${P}${b64(salt)}${b64(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, dk = stored.split("$")
        if algo != "scrypt":
            return False
        expected = base64.b64decode(dk)
        candidate = hashlib.scrypt(
            password.encode(),
            salt=base64.b64decode(salt),
            n=int(n), r=int(r), p=int(p),
            dklen=len(expected),
            maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(candidate, expected)
    except (ValueError, TypeError):
        return False


class ScryptFileAuthenticator(InternalAuthenticator):
    """Re-reads the users file when it changes; no restart needed."""

    def __init__(self, path: str, confirmation_message: str = ""):
        self.path = path
        self.confirmation_message = confirmation_message
        self._mtime = None
        self._users = {}

    def _load(self):
        mtime = os.path.getmtime(self.path)
        if mtime != self._mtime:
            users = {}
            with open(self.path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and ":" in line:
                        name, stored = line.split(":", 1)
                        users[name] = stored
            self._users, self._mtime = users, mtime
        return self._users

    async def authenticate(self, username: str, password: str):
        stored = self._load().get(username)
        if stored is None:
            return None
        # scrypt is CPU/memory heavy; keep the event loop responsive
        ok = await asyncio.to_thread(verify_password, password, stored)
        return UserSessionState(username, {}) if ok else None


if __name__ == "__main__":
    user = sys.argv[1]
    pw = getpass.getpass(f"Password for {user}: ")
    if pw != getpass.getpass("Repeat: "):
        sys.exit("Passwords do not match")
    print(f"{user}:{hash_password(pw)}")
