# src/hash_store.py
"""
In-memory user store for salted digests and iterative upgrades.
Store schema: username -> dict with keys: salt_hex, digest_hex, iterations, algo
"""

from typing import Dict
import hmac
from .hashlib_impl import gen_salt, iterative_hash, to_hex, from_hex

Store = Dict[str, Dict[str, object]]

_DUMMY_SALT = gen_salt(16)


def _dummy_work(store: Store, password: str) -> None:
    """Hash anyway for unknown users so response time doesn't reveal which usernames exist."""
    iterations = max((int(e.get("iterations", 1)) for e in store.values()), default=1)
    iterative_hash(password, _DUMMY_SALT, iterations=iterations)

def create_user(store: Store, username: str, password: str, iterations: int = 1, algo: str = "sha256", salt_len: int = 16) -> None:
    salt = gen_salt(salt_len)
    digest = iterative_hash(password, salt, iterations=iterations, algo=algo)
    store[username] = {
        "salt_hex": to_hex(salt),
        "digest_hex": to_hex(digest),
        "iterations": int(iterations),
        "algo": algo
    }

def verify_login(store: Store, username: str, password: str) -> bool:
    entry = store.get(username)
    if entry is None:
        _dummy_work(store, password)
        return False
    salt = from_hex(entry["salt_hex"])
    stored = from_hex(entry["digest_hex"])
    iterations = int(entry.get("iterations", 1))
    algo = entry.get("algo", "sha256")
    computed = iterative_hash(password, salt, iterations=iterations, algo=algo)
    return hmac.compare_digest(computed, stored)

def rehash_on_use(store: Store, username: str, password: str, new_iterations: int, rotate_salt: bool = False, salt_len: int = 16) -> bool:
    if new_iterations < 1:
        raise ValueError("new_iterations must be >= 1")
    if not verify_login(store, username, password):
        return False
    # verified, now upgrade
    entry = store[username]
    salt = from_hex(entry["salt_hex"])
    algo = entry.get("algo", "sha256")
    if rotate_salt:
        salt = gen_salt(salt_len)
    new_digest = iterative_hash(password, salt, iterations=new_iterations, algo=algo)
    entry.update({
        "salt_hex": to_hex(salt),
        "digest_hex": to_hex(new_digest),
        "iterations": int(new_iterations),
        "algo": algo
    })
    return True