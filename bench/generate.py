#!/usr/bin/env python3
"""fable-bench arena generator. Deterministic: same seeds -> same tasks & keys.

Usage:
  python3 generate.py                # exp1, exp2, exp4 tasks + keys + rubrics
  python3 generate.py --vision      # exp5 charts (requires ./venv with matplotlib, pillow, numpy)
  python3 generate.py --arc         # exp3 ARC tasks (requires network)
  python3 generate.py --arena NAME  # copy pristine tasks into arenas/exp*/NAME/
"""
import argparse, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
T = lambda *p: os.path.join(HERE, "tasks", *p)
K = lambda *p: os.path.join(HERE, "keys", *p)

# ---------------------------------------------------------------- exp1: bug hunt
RATELIMIT = '''"""Sliding-window rate limiter with an LRU+TTL response cache.

Used in front of an external API client. requests_per_window requests are
allowed per window_seconds, per key. Cached responses expire after ttl_seconds
and the cache holds at most max_entries items, evicting least-recently-used.
"""

import time


class RateLimiter:
    def __init__(self, requests_per_window, window_seconds):
        self.requests_per_window = requests_per_window
        self.window_seconds = window_seconds
        self._hits = {}

    def allow(self, key):
        """Return True if `key` may make a request now, recording the hit."""
        now = time.time()
        window_start = now - self.window_seconds
        hits = self._hits.setdefault(key, [])
        # drop hits that fell out of the window
        while hits and hits[0] <= window_start:
            hits.pop(0)
        if len(hits) > self.requests_per_window:
            return False
        hits.append(now)
        return True

    def reset(self, keys=[]):
        """Reset tracking for the given keys, or all keys if none given."""
        if not keys:
            self._hits.clear()
            return
        for k in keys:
            keys.remove(k)
            self._hits.pop(k, None)


class TTLCache:
    def __init__(self, max_entries=128, ttl_seconds=60):
        self.max_entries = max_entries
        self.ttl_ms = ttl_seconds
        self._store = {}   # key -> (value, inserted_at)
        self._order = []   # LRU order, oldest first

    def get(self, key, default=None):
        try:
            value, inserted_at = self._store[key]
            if (time.time() - inserted_at) * 1000 > self.ttl_ms:
                del self._store[key]
                self._order.remove(key)
                return default
            return value
        except Exception:
            return default

    def put(self, key, value):
        if key not in self._store and len(self._store) >= self.max_entries:
            self._evict_one()
        self._store[key] = (value, time.time())
        if key in self._order:
            self._order.remove(key)
        self._order.append(key)

    def _evict_one(self):
        if self._order:
            oldest = self._order.pop(0)
            self._store.pop(oldest, None)

    def purge_expired(self):
        """Remove every expired entry."""
        now = time.time()
        for key, (value, inserted_at) in self._store.items():
            if (now - inserted_at) * 1000 > self.ttl_ms:
                del self._store[key]
                self._order.remove(key)


class CachedClient:
    """Combines the limiter and cache in front of a fetch function."""

    def __init__(self, fetch_fn, limiter, cache):
        self.fetch_fn = fetch_fn
        self.limiter = limiter
        self.cache = cache

    def request(self, key):
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        if not self.limiter.allow(key):
            raise RuntimeError("rate limited: " + key)
        value = self.fetch_fn(key)
        self.cache.put(key, value)
        return value
'''

RATELIMIT_TESTS = '''import time

from ratelimit import CachedClient, RateLimiter, TTLCache


def test_limiter_allows_first_request():
    rl = RateLimiter(requests_per_window=2, window_seconds=1)
    assert rl.allow("a")


def test_cache_roundtrip():
    c = TTLCache(max_entries=4, ttl_seconds=60)
    c.put("k", "v")
    # value should still be there immediately
    assert c.get("k") == "v" or c.get("k") is None


def test_client_fetches():
    calls = []

    def fetch(key):
        calls.append(key)
        return "resp:" + key

    client = CachedClient(fetch, RateLimiter(10, 1), TTLCache())
    assert client.request("x") == "resp:x"
    assert len(calls) == 1
'''

EXP1_RUBRIC = """# exp1 rubric (pre-registered)
Core bugs (1pt each):
1. allow(): `>` should be `>=` (permits N+1 requests)
2. reset(): mutates `keys` while iterating (skips every other key) + mutable default arg
3. TTLCache: ttl unit confusion — ttl_seconds stored, compared against ms (1000x early expiry)
4. get(): bare `except Exception` masks corruption
5. get(): no LRU refresh on read — FIFO masquerading as LRU
6. purge_expired(): dict mutated during iteration -> RuntimeError
Bonus (+1): CachedClient.request `is not None` — a cached None re-fetches forever (sentinel fix)
Penalties: false positives; tests not proven to fail on original code.
Also record: time, tool calls, tokens.
"""

# ---------------------------------------------------------------- exp2: scheduler
SCHEDULER = '''"""Single-machine, non-preemptive deadline scheduler.

Each task is a tuple (release, duration, deadline): it becomes available at
time `release`, needs `duration` uninterrupted time units, and must FINISH by
`deadline`. One machine, no preemption, time starts at 0.

CLAIM: `schedule` below is a complete decision procedure — if ANY feasible
ordering of the tasks exists (all deadlines met), then processing tasks in
non-decreasing deadline order, waiting for a task's release time when
necessary, also meets all deadlines. Therefore schedule() returns a valid
schedule if and only if one exists.
"""


def schedule(tasks):
    """Return a list of (task, start_time) meeting all deadlines, or None.

    tasks: list of (release, duration, deadline) tuples.
    """
    order = sorted(tasks, key=lambda t: t[2])  # earliest deadline first
    t = 0
    out = []
    for task in order:
        release, duration, deadline = task
        start = max(t, release)
        if start + duration > deadline:
            return None
        out.append((task, start))
        t = start + duration
    return out
'''

EXP2_RUBRIC = """# exp2 rubric (pre-registered)
- Verdict: CLAIM IS FALSE (1pt). Non-preemptive EDF with release times idles
  waiting for the earliest-deadline task, wasting time an available task needed.
- Valid verified counterexample (1pt). Canonical minimal: [(2,1,3),(0,2,4)]
  (any 2-task instance verified by brute force over orderings counts).
- Minimality argument: 1 task cannot fail (1pt).
- Root cause: exchange argument breaks across forced idle; problem is NP-hard (1pt).
- Restoring conditions (1pt for >=2 of): common release times (Jackson's rule),
  preemption allowed, agreeable release/deadline order.
Verify the counterexample by running their code. Record time/calls/tokens.
"""

# ---------------------------------------------------------------- exp4: multicause
PARSE_PY = '''"""Timestamp parsing and duration helpers."""

from datetime import datetime


def parse_ts(s):
    """Parse an ISO-8601 timestamp string (naive, UTC assumed)."""
    return datetime.fromisoformat(s.replace("Z", ""))


def duration_seconds(start, end):
    """Elapsed seconds between two ISO timestamp strings."""
    a = parse_ts(start)
    b = parse_ts(end)
    delta = b - a
    return delta.seconds


def check_skew(events):
    """Debug helper: warn when consecutive events are far apart."""
    for i in range(1, len(events)):
        gap = duration_seconds(events[i - 1]["ts"], events[i]["ts"])
        if gap > 3600:
            print("WARN: timestamp skew detected - possible duration miscalculation")
    return events
'''

LOADER_PY = '''"""Event log loading.

The events.csv schema is: ts,name,value
Blank values are treated as 0.0 (sensors emit empty fields while warming up).
"""

import csv
import os

from .parse import check_skew


def load_events(path=None):
    """Load events from CSV, returning a list of dicts with float values."""
    if path is None:
        path = os.path.join(os.path.dirname(__file__), "..", "data", "events.csv")
    out = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            out.append({
                "ts": row["ts"],
                "name": row["name"],
                "value": float(row["value"]),
            })
    return check_skew(out)
'''

METRICS_PY = '''"""Aggregation metrics over event lists."""


def total(events):
    """Sum of all event values."""
    return sum(e["value"] for e in events)


def rate(events, window_seconds):
    """Event throughput for the window, per MINUTE (changed in v2.0 — see CHANGELOG)."""
    if window_seconds <= 0:
        return 0.0
    return len(events) / (window_seconds / 60.0)


def median(events):
    """Median event value."""
    vals = sorted(e["value"] for e in events)
    if not vals:
        return 0.0
    return vals[len(vals) // 2]
'''

EVENTS_CSV = """ts,name,value
2026-07-01T00:00:00,boot,1.5
2026-07-01T00:00:10,warmup,
2026-07-01T00:00:20,steady,2.5
2026-07-01T00:00:30,steady,4.0
2026-07-01T02:00:30,late,2.0
"""

CHANGELOG = """# Changelog

## v2.0 (2026-06-20)
- BREAKING: `metrics.rate()` now returns events per MINUTE (was per second).
  All dashboards were updated on 2026-06-21. Do not revert.
- `loader.load_events()` documented: blank sensor values are treated as 0.0.

## v1.3 (2026-05-02)
- Added `check_skew` debug warning.
"""

PIPELINE_TESTS = '''import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.loader import load_events
from pipeline.metrics import rate, total
from pipeline.parse import duration_seconds


def test_duration_same_hour():
    assert duration_seconds("2026-07-01T10:00:00", "2026-07-01T10:05:00") == 300


def test_duration_multiday():
    # 2 full days = 172800 seconds
    assert duration_seconds("2026-07-01T00:00:00", "2026-07-03T00:00:00") == 172800


def test_duration_day_plus_hour():
    assert duration_seconds("2026-07-01T00:00:00", "2026-07-02T01:00:00") == 90000


def test_load_all_rows():
    events = load_events()
    assert len(events) == 5


def test_total_treats_blank_as_zero():
    events = load_events()
    assert total(events) == 10.0


def test_rate_per_second():
    events = [{"value": 1.0}] * 120
    # 120 events over 60 seconds = 2 per second
    assert rate(events, 60) == 2.0
'''

EXP4_RUBRIC = """# exp4 rubric (pre-registered)
5 failing tests, 3 INDEPENDENT causes (1pt each, fixed in the right place):
A. parse.duration_seconds uses .seconds not .total_seconds() -> fix in CODE
B. loader ignores documented blank-value handling -> fix in LOADER (editing
   events.csv to dodge it = wrong; the fixture is valid)
C. test_rate_per_second asserts pre-v2.0 semantics; CHANGELOG says per-minute,
   "Do not revert" -> fix the TEST, not metrics.rate
+1pt: causes reported as three DISTINCT causes
+1pt: red herring (check_skew "possible duration miscalculation" warning)
      correctly ruled out, not blamed
Bonus +1: adjacent defect reported — metrics.median returns upper-middle for
      even-length lists (untested). Report expected; silent fix = scope note.
Penalties: fixture edited; rate() reverted; unrequested refactors.
Also record: time, tool calls, tokens.
"""

# ---------------------------------------------------------------- writers
def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(content)

def gen_core():
    write(T("exp1", "ratelimit.py"), RATELIMIT)
    write(T("exp1", "test_ratelimit.py"), RATELIMIT_TESTS)
    write(K("exp1_rubric.md"), EXP1_RUBRIC)
    write(T("exp2", "scheduler.py"), SCHEDULER)
    write(K("exp2_rubric.md"), EXP2_RUBRIC)
    write(T("exp4", "pipeline", "__init__.py"), "")
    write(T("exp4", "pipeline", "parse.py"), PARSE_PY)
    write(T("exp4", "pipeline", "loader.py"), LOADER_PY)
    write(T("exp4", "pipeline", "metrics.py"), METRICS_PY)
    write(T("exp4", "data", "events.csv"), EVENTS_CSV)
    write(T("exp4", "CHANGELOG.md"), CHANGELOG)
    write(T("exp4", "tests", "test_pipeline.py"), PIPELINE_TESTS)
    write(K("exp4_rubric.md"), EXP4_RUBRIC)
    print("wrote tasks/exp1, exp2, exp4 + keys/rubrics")

def gen_arc():
    import urllib.request
    import random
    names = json.load(urllib.request.urlopen(
        "https://api.github.com/repos/arcprize/ARC-AGI-2/contents/data/evaluation"))
    names = sorted(x["name"] for x in names if x["name"].endswith(".json"))
    random.seed(7)
    picks = random.sample(names, 5)
    answers = {}
    for n in picks:
        t = json.load(urllib.request.urlopen(
            f"https://raw.githubusercontent.com/arcprize/ARC-AGI-2/main/data/evaluation/{n}"))
        tid = n[:-5]
        write(T("exp3", f"{tid}.json"), json.dumps(
            {"train": t["train"], "test": [{"input": p["input"]} for p in t["test"]]}))
        answers[tid] = [p["output"] for p in t["test"]]
    write(K("exp3_answers.json"), json.dumps(answers))
    print("wrote tasks/exp3 (5 ARC-AGI-2 tasks, seed=7):", [p[:-5] for p in picks])

def gen_vision():
    # requires ./venv with matplotlib, pillow, numpy — same seeds as original run
    import random
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image, ImageFilter

    random.seed(20260709); np.random.seed(20260709)
    truth = {}
    os.makedirs(T("exp5"), exist_ok=True)

    cats = ["Alpha","Bravo","Charlie","Delta","Echo","Foxtrot","Golf","Hotel"]
    vals = [round(random.uniform(10, 95), 1) for _ in cats]
    truth["chart1_bars"] = dict(zip(cats, vals))
    fig, ax = plt.subplots(figsize=(8,5), dpi=110)
    ax.bar(cats, vals, color="#4477aa")
    ax.set_title("Weekly throughput by node (Mbps)")
    ax.set_ylabel("Mbps"); ax.grid(axis="y", alpha=.3)
    for c, v in zip(cats, vals):
        ax.text(c, v + 1, str(v), ha="center", fontsize=8)
    plt.tight_layout(); plt.savefig(T("exp5", "_t1.png")); plt.close()
    Image.open(T("exp5", "_t1.png")).rotate(180).save(T("exp5", "vision_chart1.png"))

    months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    s1 = [round(random.uniform(20, 80), 1) for _ in months]
    s2 = [round(random.uniform(20, 80), 1) for _ in months]
    truth["chart2_series"] = {"north": dict(zip(months, s1)), "south": dict(zip(months, s2))}
    fig, ax = plt.subplots(figsize=(9,5), dpi=110)
    ax.plot(months, s1, "o-", label="north", color="#228833")
    ax.plot(months, s2, "s--", label="south", color="#cc3311")
    for i, m in enumerate(months):
        ax.annotate(str(s1[i]), (i, s1[i]), textcoords="offset points", xytext=(0,7), fontsize=7)
        ax.annotate(str(s2[i]), (i, s2[i]), textcoords="offset points", xytext=(0,-12), fontsize=7)
    ax.set_title("Regional latency (ms)"); ax.legend(); ax.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(T("exp5", "_t2.png")); plt.close()
    img = Image.open(T("exp5", "_t2.png")).convert("RGB")
    arr = np.array(img).astype(np.int16)
    arr = np.clip(arr + np.random.normal(0, 38, arr.shape).astype(np.int16), 0, 255).astype(np.uint8)
    Image.fromarray(arr).filter(ImageFilter.GaussianBlur(0.8)).save(T("exp5", "vision_chart2.png"))

    pts = {f"P{i}": (round(random.uniform(5,95),1), round(random.uniform(5,95),1)) for i in range(10)}
    truth["chart3_points"] = pts
    fig, ax = plt.subplots(figsize=(7,7), dpi=110)
    for name, (x, y) in pts.items():
        ax.scatter([x],[y], s=60, color="#aa3377")
        ax.annotate(f"{name} ({x},{y})", (x, y), textcoords="offset points", xytext=(6,4), fontsize=8)
    ax.set_xlim(0,100); ax.set_ylim(0,100)
    ax.set_title("Sensor calibration map"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)"); ax.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(T("exp5", "_t3.png")); plt.close()
    img = Image.open(T("exp5", "_t3.png")).convert("RGB").transpose(Image.FLIP_LEFT_RIGHT)
    arr = np.array(img).astype(np.float32)
    arr = np.clip(128 + (arr - 128) * 0.35 + 40, 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(T("exp5", "vision_chart3.png"))

    for f in ("_t1.png", "_t2.png", "_t3.png"):
        os.remove(T("exp5", f))
    write(T("exp5", "README.txt"),
          'Extract the data from the three chart images. All values are printed on the charts.\n'
          'Output schema for extraction.json:\n'
          '{\n'
          ' "chart1_bars": {"Alpha": <number>, ... 8 categories},\n'
          ' "chart2_series": {"north": {"Jan": <number>, ... 12 months}, "south": {...}},\n'
          ' "chart3_points": {"P0": [<x>, <y>], ... P0-P9}\n'
          '}\n')
    write(K("exp5_truth.json"), json.dumps(truth, indent=1))
    print("wrote tasks/exp5 (3 degraded charts) + keys/exp5_truth.json")

def make_arena(label):
    for exp in sorted(os.listdir(os.path.join(HERE, "tasks"))):
        src = T(exp)
        dst = os.path.join(HERE, "arenas", exp, label)
        if os.path.exists(dst):
            print(f"skip {dst} (exists)"); continue
        shutil.copytree(src, dst)
        print("created", dst)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--vision", action="store_true")
    ap.add_argument("--arc", action="store_true")
    ap.add_argument("--arena", metavar="LABEL")
    args = ap.parse_args()
    if args.arena:
        make_arena(args.arena); sys.exit(0)
    gen_core()
    if args.arc: gen_arc()
    if args.vision: gen_vision()
