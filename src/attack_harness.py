# src/attack_harness.py

import csv
import os
import time
from typing import Callable, Tuple
from .measurement import measure, write_json
from .hash_store import create_user, verify_login
from . import core

IMPLEMENTATIONS: Tuple[str, ...] = ("hashlib", "core")


def build_target(impl: str, username: str, password: str, iterations: int, algo: str = "sha256") -> Callable[[], object]:
    """Return a zero-argument function that performs one hash/verify at the requested cost."""
    if impl == "hashlib":
        store = {}
        # Create the user at the target iteration count so each verify does that much work.
        create_user(store, username, password, iterations=iterations, algo=algo)
        return lambda: verify_login(store, username, password)
    if impl == "core":
        return lambda: core.iterative_hash(password, rounds=iterations)
    raise ValueError(f"unknown impl {impl!r}; expected one of {IMPLEMENTATIONS}")


def run_matrix(matrix_path: str, out_dir: str = "experiments/results"):
    os.makedirs(out_dir, exist_ok=True)
    with open(matrix_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            # expected columns: impl,iterations,runs,warmup,username,password,algo (all optional)
            impl = (row.get("impl") or "hashlib").strip()
            iterations = int(row.get("iterations") or 1)
            runs = int(row.get("runs") or 100)
            warmup = int(row.get("warmup") or 10)
            username = row.get("username") or f"user{i}"
            password = row.get("password") or "password"
            algo = (row.get("algo") or "sha256").strip()
            func = build_target(impl, username, password, iterations, algo)
            result = measure(func, warmup=warmup, runs=runs, sample_psutil=False)
            meta = {
                "matrix_row": row,
                "impl": impl,
                "iterations": iterations,
                "runs": runs,
                "warmup": warmup,
                "username": username,
                "algo": algo,
                "timestamp": time.time()
            }
            out = {"meta": meta, "result": result}
            out_path = os.path.join(out_dir, f"matrix_row_{i}_{impl}_it{iterations}.json")
            write_json(out_path, out)
            print("Wrote:", out_path)

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--matrix", default="experiments/matrix.csv")
    p.add_argument("--out", default="experiments/results")
    args = p.parse_args()
    run_matrix(args.matrix, args.out)
