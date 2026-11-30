# tests/test_fixes.py
import json
import subprocess
import sys

import pytest

from src import attack_harness
from src.attack_harness import build_target, run_matrix
from src.hash_store import create_user, rehash_on_use, verify_login


def test_matrix_uses_row_iterations(tmp_path, monkeypatch):
    # Previously every row created the user at 1 iteration, so all rows measured the same cost.
    seen = []
    real_create = attack_harness.create_user
    monkeypatch.setattr(attack_harness, "create_user",
                        lambda store, u, p, iterations=1, algo="sha256": (seen.append(iterations), real_create(store, u, p, iterations=iterations, algo=algo)))
    matrix = tmp_path / "matrix.csv"
    matrix.write_text("impl,iterations,runs,warmup\nhashlib,1,2,0\nhashlib,500,2,0\n")
    run_matrix(str(matrix), str(tmp_path / "out"))
    assert seen == [1, 500]


def test_core_impl_is_measured():
    func = build_target("core", "u", "pw", iterations=3)
    assert isinstance(func(), bytes) and len(func()) == 8


def test_unknown_impl_rejected():
    with pytest.raises(ValueError):
        build_target("md5-lol", "u", "pw", iterations=1)


def test_unknown_user_still_hashes(monkeypatch):
    # Unknown usernames must do comparable work, or timing reveals which accounts exist.
    calls = []
    import src.hash_store as hs
    real = hs.iterative_hash
    monkeypatch.setattr(hs, "iterative_hash", lambda *a, **k: (calls.append(k.get("iterations")), real(*a, **k))[1])
    store = {}
    create_user(store, "alice", "pw", iterations=50)
    calls.clear()
    assert verify_login(store, "mallory", "pw") is False
    assert calls == [50]


def test_rehash_rejects_bad_password_and_bad_iterations():
    store = {}
    create_user(store, "u", "pw", iterations=1)
    assert rehash_on_use(store, "u", "wrong", new_iterations=5) is False
    assert store["u"]["iterations"] == 1
    with pytest.raises(ValueError):
        rehash_on_use(store, "u", "pw", new_iterations=0)


def test_timing_check_no_silent_fallback(tmp_path):
    recent = tmp_path / "recent.json"
    recent.write_text(json.dumps({"meta": {"impl": "hashlib", "iterations": 10000}, "result": {"mean_s": 0.01}}))
    baseline = tmp_path / "baseline.csv"
    baseline.write_text("impl,iterations,mean_s\nhashlib,1,0.000001\n")
    proc = subprocess.run([sys.executable, "-m", "src.timing_check", "--recent", str(recent), "--baseline", str(baseline)],
                          capture_output=True, text=True)
    # Previously fell back to the 1-iteration row and reported a false REGRESSION (exit 2).
    assert proc.returncode == 1
