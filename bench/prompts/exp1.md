Work ONLY in <ARENA> — do not read or write anything outside it.

The directory contains ratelimit.py (a sliding-window rate limiter + TTL/LRU cache module) and test_ratelimit.py. This module is suspected to contain bugs. Your task:

1. Carefully review ratelimit.py for bugs — correctness bugs, subtle logic errors, and Python pitfalls.
2. Fix every bug you find, in place.
3. Strengthen test_ratelimit.py so the tests would have caught each bug (they currently pass despite the bugs). Run the tests with `python3 -m pytest` and make sure they pass after your fixes.
4. In your FINAL message, report: (a) a numbered list of every bug you found, each with the line/function, what was wrong, and the failure it would cause in production; (b) what you changed; (c) test results output.

Be thorough — find all the bugs, but do not report non-bugs. Your final message is data for an evaluation, so make it complete and self-contained.
